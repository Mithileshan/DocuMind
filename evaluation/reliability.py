"""Compare retrieval and grounded answer reliability on labeled synthetic documents."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import re
from statistics import mean, median

from documind.chunking import Chunk
from documind.index import LocalMiniLM
from documind.ingestion import normalize
from documind.retrieval import RetrievalMode, retrieve
from documind.service import DocuMindService, Settings

from .retrieval import build_index


MODES: tuple[RetrievalMode, ...] = ("dense", "hybrid", "reranked")
CATEGORIES = {
    "answerable", "paraphrased", "multi_document", "unsupported",
    "ambiguous_resolved", "ambiguous_unresolved",
}
NO_GOLD = {"unsupported", "ambiguous_unresolved"}


def contains_phrase(text: str, phrase: str) -> bool:
    return bool(re.search(
        r"(?<!\w)" + re.escape(normalize(phrase).casefold()) + r"(?!\w)",
        normalize(text).casefold(),
    ))


def validate_fixture(fixtures: dict) -> None:
    documents = {item["filename"]: item["text"] for item in fixtures["documents"]}
    if not documents or len(documents) != len(fixtures["documents"]):
        raise ValueError("Documents must have unique filenames.")
    ids = set()
    questions = set()
    for case in fixtures["queries"]:
        query_id = case["id"]
        question = normalize(case["question"]).casefold()
        category = case["category"]
        gold = case["gold"]
        if query_id in ids or question in questions or not question or category not in CATEGORIES:
            raise ValueError(f"Invalid or duplicate question: {query_id}.")
        if bool(gold) == (category in NO_GOLD):
            raise ValueError(f"Gold evidence inconsistent with category: {query_id}.")
        if category == "multi_document" and len({group["document"] for group in gold}) < 2:
            raise ValueError(f"Multiple documents required for {query_id}.")
        ids.add(query_id)
        questions.add(question)
        for group in gold:
            evidence = normalize(group["evidence"])
            if not evidence or evidence not in normalize(documents.get(group["document"], "")):
                raise ValueError(f"Missing labeled passage: {query_id}.")
            if (
                not group["accept"]
                or not all(normalize(phrase) for phrase in group["accept"])
                or not any(contains_phrase(evidence, phrase) for phrase in group["accept"])
            ):
                raise ValueError(f"Missing answer atoms: {query_id}.")


def supports(group: dict, chunk: Chunk) -> bool:
    return chunk.filename == group["document"] and normalize(group["evidence"]) in chunk.text


def grade_retrieval(ranking: list[str], groups: list[set[str]], k: int) -> dict:
    """Count coverage over required passages; overlapping copies are interchangeable."""
    ranks = [rank for rank, chunk_id in enumerate(ranking[:k], 1)
             if any(chunk_id in group for group in groups)]
    return {
        "recall_at_k": sum(bool(group.intersection(ranking[:k])) for group in groups) / len(groups),
        "precision_at_k": len(ranks) / k,
        "mrr_at_k": 1 / ranks[0] if ranks else 0.0,
    }


def grade_response(response: dict, case: dict, chunks: dict[str, Chunk]) -> dict:
    answered = response["status"] == "answered"
    gold = case["gold"]
    cites = response["citations"]
    abstained = response["status"] == "insufficient_evidence" and not cites
    clarified = response["status"] == "clarification_required" and len({cite["chunk_id"] for cite in cites}) >= 2
    if not gold:
        return {
            "answered": answered, "answer_correct": None, "citations_correct": None,
            "fully_supported": None, "correct_abstention": clarified if case.get("category") == "ambiguous_unresolved" else abstained,
        }

    verified = []
    for citation in cites:
        chunk = chunks.get(citation["chunk_id"])
        excerpt = normalize(citation["excerpt"])
        if (
            chunk is not None and citation["filename"] == chunk.filename
            and citation.get("page") == chunk.page
            and citation.get("line_start") == chunk.line_start
            and citation.get("line_end") == chunk.line_end
            and excerpt and excerpt in chunk.text
        ):
            verified.append((chunk, excerpt))

    answer_correct = answered and all(
        any(contains_phrase(response["answer"], phrase) for phrase in group["accept"])
        for group in gold
    )

    def supports_citation(group: dict, citation: tuple[Chunk, str]) -> bool:
        chunk, excerpt = citation
        return supports(group, chunk) and any(
            contains_phrase(excerpt, phrase) for phrase in group["accept"]
        )

    citations_correct = (
        answered and len(verified) == len(cites)
        and all(any(supports_citation(group, item) for item in verified) for group in gold)
        and all(any(supports_citation(group, item) for group in gold) for item in verified)
    )
    return {
        "answered": answered, "answer_correct": answer_correct,
        "citations_correct": citations_correct,
        "fully_supported": answer_correct and citations_correct, "correct_abstention": None,
    }


def summarize(rows: list[dict]) -> dict:
    supported = [row for row in rows if row["answer_correct"] is not None]
    unsupported = [row for row in rows if row["category"] == "unsupported"]
    ambiguous = [row for row in rows if row["category"] == "ambiguous_unresolved"]
    latency = {}
    for stage in ("retrieval", "generation", "end_to_end"):
        samples = sorted(row["timings_ms"][stage] for row in rows)
        latency[stage] = {
            "p50": round(median(samples), 2),
            "p95": samples[ceil(0.95 * len(samples)) - 1],
        }
    return {
        "retrieval": {
            key: round(mean(row["retrieval"][key] for row in supported), 4)
            for key in ("recall_at_k", "precision_at_k", "mrr_at_k")
        },
        "answerable_cases": len(supported),
        "correct_answers": sum(row["answer_correct"] for row in supported),
        "correct_citations": sum(row["citations_correct"] for row in supported),
        "fully_supported_answers": sum(row["fully_supported"] for row in supported),
        "unsupported_cases": len(unsupported),
        "unsupported_abstentions": sum(row["correct_abstention"] for row in unsupported),
        "unresolved_ambiguity_cases": len(ambiguous),
        "ambiguity_abstentions": sum(row["correct_abstention"] for row in ambiguous),
        "latency_ms": latency,
        "by_category": {
            category: {
                "count": sum(row["category"] == category for row in rows),
                "fully_supported_answers": sum(
                    row["fully_supported"] is True for row in rows if row["category"] == category
                ),
                "correct_abstentions": sum(
                    row["correct_abstention"] is True for row in rows if row["category"] == category
                ),
            }
            for category in sorted({row["category"] for row in rows})
        },
    }


def evaluate(fixtures: dict, settings: Settings, work_dir: Path, k: int, modes=MODES, progress: Path | None = None, resume: bool = False) -> dict:
    validate_fixture(fixtures)
    embed = LocalMiniLM(settings.model_cache)
    index, indexed_chunks = build_index(fixtures, embed, work_dir, size=100, overlap=20)
    chunks = {chunk.id: chunk for chunk in indexed_chunks}
    service = DocuMindService(settings, index=index)
    records = {mode: [] for mode in modes}
    if resume:
        if progress is None or len(modes) != 1:
            raise ValueError("Resume requires a progress file and exactly one mode.")
        mode = modes[0]
        saved = [json.loads(line) for line in progress.read_text(encoding="utf-8").splitlines()]
        expected = [case["id"] for case in fixtures["queries"][:len(saved)]]
        if [row["case"] for row in saved] != expected or any(row.pop("mode") != mode for row in saved):
            raise ValueError("Progress file does not match this fixture and mode.")
        records[mode] = saved
    completed = len(records[modes[0]])
    for offset, case in enumerate(fixtures["queries"][completed:], completed):
        groups = [
            {chunk.id for chunk in indexed_chunks if supports(label, chunk)}
            for label in case["gold"]
        ]
        if any(not group for group in groups):
            raise ValueError(f"Gold evidence is missing after chunking: {case['id']}.")
        start = offset % len(modes)
        for mode in modes[start:] + modes[:start]:
            ranking = retrieve(index, case["question"], k, mode, require_evidence=False) if groups else []
            response = service.query(case["question"], k, mode)
            record = {
                "case": case["id"],
                "category": case["category"],
                "response": response,
                "timings_ms": response["timings_ms"],
                **grade_response(response, case, chunks),
                "retrieval": grade_retrieval([hit.chunk.id for hit in ranking], groups, k)
                if groups else None,
            }
            records[mode].append(record)
            if progress:
                with progress.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"mode": mode, **record}) + "\n")
    return {
        "top_k": k,
        "model_alias": settings.llm_model,
        "indexed_chunks": len(indexed_chunks),
        "methods": {
            mode: {**summarize(rows), "cases": rows} for mode, rows in records.items()
        },
    }


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(__file__).with_name("reliability_heldout_cases.json"))
    parser.add_argument("--work-dir", type=Path, default=Path(".runtime/reliability-evaluation"))
    parser.add_argument("--top-k", type=int, default=3, choices=range(1, 21))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--progress", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--mode", choices=MODES, help="Evaluate one mode without repeating hosted queries.")
    args = parser.parse_args()
    args.work_dir.mkdir(parents=True, exist_ok=True)
    fixture = args.fixture.read_bytes()
    if args.progress and not args.resume:
        args.progress.write_text("", encoding="utf-8")
    result = evaluate(
        json.loads(fixture), Settings.from_environment(), args.work_dir, args.top_k,
        (args.mode,) if args.mode else MODES, args.progress, args.resume,
    )
    result["fixture"] = args.fixture.name
    result["fixture_sha256"] = sha256(fixture).hexdigest()
    output = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
