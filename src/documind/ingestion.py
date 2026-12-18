"""Read supported documents and retain citation locators."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import PurePath
import unicodedata


class DocumentError(ValueError):
    """A document cannot be ingested."""


class DocumentFormatError(DocumentError):
    """The filename extension is unsupported."""


class DocumentSizeError(DocumentError):
    """The upload exceeds the configured size limit."""


@dataclass(frozen=True)
class Segment:
    text: str
    page: int | None = None
    line: int | None = None


@dataclass(frozen=True)
class Document:
    id: str
    filename: str
    media_type: str
    byte_count: int
    segments: tuple[Segment, ...]


MEDIA_TYPES = {".txt": "text/plain", ".md": "text/markdown", ".pdf": "application/pdf"}


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def parse_document(data: bytes, filename: str, max_bytes: int) -> Document:
    if len(data) > max_bytes:
        raise DocumentSizeError("Document exceeds the configured size limit.")
    filename = PurePath(filename.replace("\\", "/")).name
    ext = PurePath(filename).suffix.lower()
    if ext not in MEDIA_TYPES:
        raise DocumentFormatError("Supported document formats are PDF, TXT, and Markdown.")
    errors = (UnicodeError, ValueError)
    if ext == ".pdf":
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
        errors += (PyPdfError,)
    try:
        if ext == ".pdf":
            reader = PdfReader(BytesIO(data))
            segments = (
                Segment(normalize(page.extract_text()), page=number)
                for number, page in enumerate(reader.pages, 1)
            )
        else:
            segments = (
                Segment(normalize(line), line=number)
                for number, line in enumerate(data.decode("utf-8-sig").splitlines(), 1)
            )
        nonempty = tuple(segment for segment in segments if segment.text)
    except errors as exc:
        raise DocumentError(f"Could not extract text from {filename}.") from exc
    if not nonempty:
        raise DocumentError("The document contains no extractable text.")
    digest = sha256(ext.encode("ascii") + b"\0" + data).hexdigest()
    return Document(digest, filename, MEDIA_TYPES[ext], len(data), nonempty)
