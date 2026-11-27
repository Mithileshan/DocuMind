from documind.chunking import chunk_document
from documind.index import Index
from documind.ingestion import parse_document


def embed(texts):
    return [[float("vacation" in text) + 0.1, float("security" in text) + 0.1] for text in texts]


def test_chunk_overlap_and_line_locator():
    document = parse_document(b"one two\n\nthree four\nfive six", "source.txt", 100)
    chunks = chunk_document(document, size=4, overlap=2)
    assert [(chunk.text, chunk.line_start, chunk.line_end) for chunk in chunks] == [
        ("one two three four", 1, 3), ("three four five six", 3, 4),
    ]
    assert [chunk.id for chunk in chunks] == [chunk.id for chunk in chunk_document(document, 4, 2)]
    assert chunks[0].id != chunk_document(document, 3, 2)[0].id


def test_index_persists_and_ignores_duplicate_uploads(tmp_path):
    first = parse_document(b"vacation is 20 days", "policy.txt", 100)
    duplicate = parse_document(b"vacation is 20 days", "alias.txt", 100)
    second = parse_document(b"security requires MFA", "security.md", 100)
    directory = tmp_path / "index"
    writer = Index(directory, embed, "test-v1")
    for document in [first, duplicate, second]:
        writer.add(chunk_document(document))
    reader = Index(directory, embed, "test-v1")
    assert reader.collection.count() == 2
    assert reader.search("vacation", top_k=5)[0].chunk.filename == "policy.txt"
