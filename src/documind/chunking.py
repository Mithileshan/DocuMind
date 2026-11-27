"""Split normalized documents into overlapping source-addressable chunks."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import groupby

from .ingestion import Document


@dataclass(frozen=True)
class Chunk:
    id: str
    document_id: str
    filename: str
    ordinal: int
    text: str
    page: int | None = None
    line_start: int | None = None
    line_end: int | None = None

    def metadata(self) -> dict[str, str | int]:
        values = {
            "document_id": self.document_id,
            "filename": self.filename,
            "ordinal": self.ordinal,
            "page": self.page,
            "line_start": self.line_start,
            "line_end": self.line_end,
        }
        return {key: value for key, value in values.items() if value is not None}


def chunk_document(document: Document, size: int = 100, overlap: int = 20) -> list[Chunk]:
    if not 0 <= overlap < size:
        raise ValueError("Chunk size must be greater than overlap.")
    chunks: list[Chunk] = []
    for page, segments in groupby(document.segments, key=lambda segment: segment.page):
        words = [(word, segment.line) for segment in segments for word in segment.text.split()]
        for start in range(0, len(words), size - overlap):
            window = words[start:start + size]
            ordinal = len(chunks)
            chunk_id = sha256(f"{document.id}:{size}:{overlap}:{ordinal}".encode()).hexdigest()
            chunks.append(Chunk(
                chunk_id, document.id, document.filename, ordinal,
                " ".join(word for word, _ in window), page, window[0][1], window[-1][1],
            ))
            if start + size >= len(words):
                break
    return chunks
