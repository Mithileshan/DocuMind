import json
from pathlib import Path

import pytest

from documind.chunking import Chunk
from evaluation.reliability import grade_response, grade_retrieval, validate_fixture


FIXTURES = Path(__file__).resolve().parents[1] / "evaluation"


def test_reliability_fixture_splits_have_distinct_corpora_and_questions():
    heldout, dev = [
        json.loads((FIXTURES / f"reliability_{split}_cases.json").read_text(encoding="utf-8"))
        for split in ("heldout", "dev")
    ]
    for fixture in (heldout, dev):
        validate_fixture(fixture)
    assert len(heldout["queries"]) >= 50
    assert sum(row["category"] == "unsupported" for row in heldout["queries"]) >= 20
    assert {
        "answerable", "unsupported", "paraphrased", "multi_document",
        "ambiguous_resolved", "ambiguous_unresolved",
    } == {row["category"] for row in heldout["queries"]}
    for collection, field in (("documents", "filename"), ("queries", "question")):
        assert {row[field] for row in heldout[collection]}.isdisjoint(
            row[field] for row in dev[collection]
        )


def test_multidocument_retrieval_counts_requirements_not_overlapping_copies():
    gold = [{"a", "a-overlap"}, {"b"}]
    assert grade_retrieval(["distractor", "a", "a-overlap"], gold, 3) == {
        "recall_at_k": 0.5,
        "precision_at_k": 2 / 3,
        "mrr_at_k": 0.5,
    }
    assert grade_retrieval(["b", "a-overlap"], gold, 2)["recall_at_k"] == 1


def test_multidocument_answer_requires_both_grounded_citations():
    chunks = {
        "a": Chunk("a", "doc-a", "a.txt", 0, "The first permit is green.", line_start=1, line_end=1),
        "b": Chunk("b", "doc-b", "b.txt", 0, "The second permit is gold.", line_start=1, line_end=1),
    }
    gold = [
        {"document": chunk.filename, "evidence": chunk.text, "accept": [color]}
        for chunk, color in zip(chunks.values(), ("green", "gold"), strict=True)
    ]
    citations = [
        {
            "chunk_id": chunk.id, "filename": chunk.filename,
            "line_start": 1, "line_end": 1, "excerpt": chunk.text,
        }
        for chunk in chunks.values()
    ]
    response = {
        "status": "answered", "answer": "First permit green, second permit gold.",
        "citations": citations,
    }
    assert grade_response(response, {"gold": gold}, chunks)["fully_supported"]
    partial = grade_response({**response, "citations": citations[:1]}, {"gold": gold}, chunks)
    assert partial["answer_correct"] and not partial["citations_correct"]
    fabricated = {**citations[1], "line_start": 2}
    assert not grade_response({**response, "citations": [citations[0], fabricated]}, {"gold": gold}, chunks)[
        "fully_supported"
    ]


@pytest.mark.parametrize(
    ("status", "citations", "expected"),
    [("insufficient_evidence", [], True), ("answered", [], False), ("insufficient_evidence", [{}], False)],
)
def test_abstention_requires_no_answer_and_no_citations(status, citations, expected):
    result = grade_response({"status": status, "citations": citations}, {"gold": []}, {})
    assert result["correct_abstention"] is expected
