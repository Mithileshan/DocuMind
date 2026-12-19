"""Measure held-out retrieval, citation quality and latency using a live local model."""
from argparse import ArgumentParser
import json
from math import ceil
from pathlib import Path
from statistics import mean, median

from documind.chunking import Chunk
from documind.index import LocalMiniLM
from documind.ingestion import normalize
from documind.retrieval import RetrievalMode, retrieve
from documind.service import DocuMindService, Settings

from .retrieval import build_index, metrics


MODES: tuple[RetrievalMode, ...] = ("dense", "reranked")


def grade_answer(answer: dict, case: dict, chunks: dict[str, Chunk]) -> dict:
    """Score grounding independently of accuracy against the question's label."""
    answered = answer["status"] == "answered"
    supported = "document" in case
    faithful = None
    relevant = False
    if answered:
        verified = []
        for citation in answer["citations"]:
            chunk = chunks.get(citation["chunk_id"])
            excerpt = citation["excerpt"]
            if (
                chunk is not None
                and citation["filename"] == chunk.filename
                and citation.get("page") == chunk.page
                and citation.get("line_start") == chunk.line_start
                and citation.get("line_end") == chunk.line_end
                and excerpt
                and excerpt in chunk.text
            ):
                verified.append(citation)
        faithful = (
            len(verified) == len(answer["citations"])
            and any(citation["excerpt"] == answer["answer"] for citation in verified)
        )
        answer_text = normalize(answer["answer"]).casefold()
        relevant = supported and faithful and any(
            citation["filename"] == case["document"] and citation["excerpt"] == answer["answer"]
            for citation in verified
        ) and all(normalize(phrase).casefold() in answer_text for phrase in case["required"])
    return {
        "answered": answered,
        "faithful": faithful,
        "relevant": relevant if supported else None,
        "correct_abstention": not answered and not answer["citations"] if not supported else None,
    }


def summarize(records: list[dict]) -> dict:
    retrieval = [row["retrieval"] for row in records if row["retrieval"] is not None]
    answers = [row for row in records if row["relevant"] is not None]
    generated = [row for row in records if row["answered"]]
    unanswerable = [row for row in records if row["correct_abstention"] is not None]
    latency = {}
    for stage in ("retrieval", "generation", "end_to_end"):
        times = sorted(row["timings_ms"][stage] for row in records)
        latency[stage] = {
            "p50": round(median(times), 2),
            "p95": times[ceil(0.95 * len(times)) - 1],
        }
    return {
        "recall_at_k": mean(row["recall"] for row in retrieval),
        "precision_at_k": mean(row["precision"] for row in retrieval),
        "mrr_at_k": mean(row["reciprocal_rank"] for row in retrieval),
        "faithful_answers": sum(row["faithful"] for row in generated),
        "answered_queries": len(generated),
        "relevant_answers": sum(row["relevant"] for row in answers),
        "answerable_queries": len(answers),
        "correct_abstentions": sum(row["correct_abstention"] for row in unanswerable),
        "unanswerable_queries": len(unanswerable),
        "latency_ms": latency,
        "cases": records,
    }


def evaluate(fixtures: dict, settings: Settings, work_dir: Path, k: int) -> dict:
    embed = LocalMiniLM(settings.model_cache)
    index, indexed_chunks = build_index(fixtures, embed, work_dir, size=100, overlap=20)
    service = DocuMindService(settings, index=index)
    return evaluate_index(fixtures, settings, k, index, indexed_chunks, service.query)


def evaluate_index(fixtures, settings, k, index, indexed_chunks, query):
    """Apply the original rubric unchanged to either a legacy or a scoped index."""
    chunks = {chunk.id: chunk for chunk in indexed_chunks}
    records = {mode: [] for mode in MODES}
    for offset, case in enumerate(fixtures["queries"]):
        gold = {
            chunk.id for chunk in indexed_chunks
            if "document" in case and chunk.filename == case["document"] and case["evidence"] in chunk.text
        }
        if "document" in case and not gold:
            raise ValueError(f"Could not locate expected evidence for {case['id']}.")
        modes = MODES if offset % 2 == 0 else reversed(MODES)
        for mode in modes:
            answer = query(case["question"], k, mode)
            ranking = retrieve(index, case["question"], k, mode, require_evidence=False) if gold else []
            records[mode].append({
                "case": case["id"],
                "answer": answer["answer"],
                "citations": answer["citations"],
                "timings_ms": answer["timings_ms"],
                **grade_answer(answer, case, chunks),
                "retrieval": metrics([hit.chunk.id for hit in ranking], gold, k) if gold else None,
            })
    return {
        "top_k": k,
        "model_alias": settings.llm_model,
        "indexed_chunks": len(indexed_chunks),
        "methods": {mode: summarize(rows) for mode, rows in records.items()},
    }


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=Path(".documind/heldout"))
    parser.add_argument("--top-k", type=int, default=3, choices=range(1, 21))
    args = parser.parse_args()
    args.work_dir.mkdir(parents=True, exist_ok=True)
    fixtures = json.loads(Path(__file__).with_name("heldout_cases.json").read_text(encoding="utf-8"))
    result = evaluate(fixtures, Settings.from_environment(), args.work_dir, args.top_k)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
