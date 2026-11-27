from io import BytesIO

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from documind.ingestion import DocumentError, parse_document


def text_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=600, height=800)
    page = writer.add_blank_page(width=600, height=800)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
    })
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 30 Td (Vacation policy) Tj ET")
    page[NameObject("/Contents")] = stream
    result = BytesIO()
    writer.write(result)
    return result.getvalue()


@pytest.mark.parametrize("extension", ["txt", "md"])
def test_text_preserves_physical_line_numbers(extension):
    document = parse_document(b"  Policy  \n\n30   days  ", f"../sample.{extension}", 100)
    assert document.filename == f"sample.{extension}"
    assert [(item.text, item.line) for item in document.segments] == [
        ("Policy", 1), ("30 days", 3),
    ]


def test_pdf_retains_page_number_after_blank_page():
    document = parse_document(text_pdf(), "sample.pdf", 4096)
    assert [(item.text, item.page) for item in document.segments] == [("Vacation policy", 2)]


@pytest.mark.parametrize("data, name", [
    (b"", "blank.txt"), (b"invalid", "bad.pdf"), (b"\xff", "bad.md"),
    (b"secret", "bad.zip"),
])
def test_invalid_documents_are_rejected(data, name):
    with pytest.raises(DocumentError):
        parse_document(data, name, 128)


def test_size_limit():
    with pytest.raises(DocumentError, match="size limit"):
        parse_document(b"123", "big.txt", 2)
