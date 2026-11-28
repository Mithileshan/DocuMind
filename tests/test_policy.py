import json

import pytest

from documind.chunking import Chunk
from documind.generation import answer_with_gemini
from documind.index import Hit


def hit(number, text):
    return Hit(Chunk(str(number), str(number), f"policy-{number}.txt", 0, text, line_start=1, line_end=1), 0.9, number)


def query(question, passages, replies):
    hits = [hit(i, passage) for i, passage in enumerate(passages, 1)]
    return answer_with_gemini(question, hits, lambda _: json.dumps(replies))


def conflict(a, b):
    return {"quotes": [], "conflicts": [[{"source": 1, "quote": a}, {"source": 2, "quote": b}]]}


@pytest.mark.parametrize("question, number", [
    ("How long do apprentices retain notices as of June 12, 2025?", 2),
    ("What was the retention period on January 20, 2025?", 1),
    ("What was the retention period for version 1?", 1),
])
def test_selects_only_effective_version_in_same_explicit_policy_lineage(question, number):
    old = "Apprentices retain inspection notices for 23 days."
    new = "Apprentices retain inspection notices for 31 days."
    passages = [
        "Policy ID: A17. Version: 1. Effective: 2024-01-01. Applicability: apprentices. " + old,
        "Policy ID: A17. Version: 2. Effective: 2025-03-01. Applicability: apprentices. " + new,
    ]
    result = query(question, passages, conflict(old, new))
    assert result["status"] == "answered"
    assert result["citations"][0]["filename"] == f"policy-{number}.txt"
    assert result["answer"] == (old if number == 1 else new)


@pytest.mark.parametrize("headers", [
    ("", ""),
    ("Policy: M12. Version: 1. Effective: 2024-01-01. Applies to: night shift. ",
     "Policy: M12. Version: 2. Effective: 2025-01-01. Applies to: day shift. "),
    ("Policy ID: M12. Version: 1. Effective: 2024-01-01. Applicability: all buildings. ",
     "Policy ID: M12. Version: 2. Applicability: all buildings. "),
    ("Policy ID: M12. Version: 2. Effective: 2024-01-01. Applicability: all buildings. ",
     "Policy ID: M12. Version: 1. Effective: 2025-01-01. Applicability: all buildings. "),
])
def test_numeric_contradiction_does_not_pick_a_side_without_precedence(headers):
    a = "The door limit is 40 occupants."
    b = "The door limit is 54 occupants."
    result = query("What is the door limit?", [headers[0] + a, headers[1] + b], conflict(a, b))
    assert result["status"] == "clarification_required"
    assert result["answer"].endswith("?")
    assert [cite["excerpt"] for cite in result["citations"]] == [a, b]


def test_rejects_fabricated_conflict_citation():
    a = "Use a round label."
    b = "Use a square label."
    result = query("What label do we use?", [a, b], conflict(a, "Use a diamond label."))
    assert result["status"] == "insufficient_evidence"
    assert result["citations"] == []


def test_prose_applicability_resolves_only_explicit_scope():
    a = "A north laboratory badge is blue."
    b = "A south laboratory badge is green."
    passages = [
        a + " The notice applies to staff working in the north laboratory.",
        b + " The notice applies to staff working in the south laboratory.",
    ]
    assert query("Which colour is the badge for the north laboratory?", passages, conflict(a, b))["answer"] == a
    assert query("Which colour is the badge?", passages, conflict(a, b))["status"] == "clarification_required"


def test_api_serializes_clarification_with_both_sources():
    from fastapi.testclient import TestClient
    from documind.api import create_app

    a = "The dawn crew uses entrance B."
    b = "The dusk crew uses entrance F."

    class Service:
        def query(self, *_):
            result = query("Which entrance does the crew use?", [a, b], conflict(a, b))
            result["timings_ms"] = {"retrieval": 0, "generation": 0, "end_to_end": 0}
            return result

    response = TestClient(create_app(Service())).post("/query", json={"question": "Which entrance?"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "clarification_required"
    assert [item["filename"] for item in body["citations"]] == ["policy-1.txt", "policy-2.txt"]


def test_parallel_numeric_answers_trigger_clarification_even_without_model_conflict_label():
    a = "The red orchard hopper carries 62 baskets."
    b = "The blue orchard hopper carries 48 baskets."
    replies = {"quotes": [{"source": 1, "quote": a}, {"source": 2, "quote": b}], "conflicts": []}
    assert query("What is the orchard hopper capacity?", [a, b], replies)["status"] == "clarification_required"
    question = "How many baskets do the red and blue orchard hoppers carry?"
    assert query(question, [a, b], replies)["status"] == "answered"
