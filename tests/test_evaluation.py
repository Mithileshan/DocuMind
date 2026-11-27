from documind.chunking import Chunk
from evaluation.end_to_end import grade_answer, summarize
from evaluation.retrieval import metrics


def test_metrics_use_rank_relevance_and_fixed_k():
    assert metrics(["miss", "hit", "other"], {"hit", "missing"}, 3) == {
        "recall": 0.5, "precision": 1 / 3, "reciprocal_rank": 0.5,
    }
    assert metrics(["hit", "miss"], {"hit"}, 1) == {
        "recall": 1.0, "precision": 1.0, "reciprocal_rank": 1.0,
    }


def test_faithfulness_and_relevance_are_independent():
    chunk = Chunk("id", "doc", "test.txt", 0, "Open from 9 am.", line_start=1, line_end=1)
    citation = {"chunk_id": "id", "filename": "test.txt", "line_start": 1, "line_end": 1, "excerpt": "9 am"}
    answer = {"status": "answered", "answer": "9 am", "citations": [citation]}
    case = {"document": "test.txt", "required": ["9 AM"]}
    chunks = {"id": chunk}
    assert grade_answer(answer, case, chunks) == {
        "answered": True, "faithful": True, "relevant": True, "correct_abstention": None,
    }
    wrong_answer = grade_answer(answer, {**case, "required": ["10 am"]}, chunks)
    assert wrong_answer["faithful"] and not wrong_answer["relevant"]
    malformed_locator = {**citation, "line_start": 2}
    assert not grade_answer({**answer, "citations": [malformed_locator]}, case, chunks)["faithful"]


def test_unsupported_case_is_scored_as_abstention():
    answer = {"status": "insufficient_evidence", "citations": []}
    assert grade_answer(answer, {}, {}) == {
        "answered": False, "faithful": None, "relevant": None, "correct_abstention": True,
    }


def test_summary_keeps_abstention_and_retrieval_denominators_separate():
    timing = {"retrieval": 10, "generation": 10, "end_to_end": 10}
    result = summarize([
        {
            "retrieval": metrics(["found"], {"found"}, 1), "faithful": True,
            "relevant": True, "correct_abstention": None, "answered": True,
            "timings_ms": timing,
        },
        {
            "retrieval": None, "faithful": None, "relevant": None,
            "correct_abstention": True, "answered": False, "timings_ms": timing,
        },
    ])
    assert result["recall_at_k"] == 1
    assert result["relevant_answers"] == result["answerable_queries"] == 1
    assert result["faithful_answers"] == result["answered_queries"] == 1
    assert result["correct_abstentions"] == result["unanswerable_queries"] == 1
    assert result["latency_ms"]["retrieval"] == {"p50": 10.0, "p95": 10}
