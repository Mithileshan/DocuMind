"""Compare retrieval methods on a fixed synthetic corpus without an LLM."""
from argparse import ArgumentParser
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean
from tempfile import mkdtemp

from documind.chunking import Chunk, chunk_document
from documind.index import Index, LocalMiniLM
from documind.ingestion import parse_document
from documind.retrieval import MODES, retrieve


def metrics(ranked_ids: list[str], relevant_ids: set[str], k: int) -> dict[str, float]:
    ranks = [rank for rank, chunk_id in enumerate(ranked_ids[:k], 1) if chunk_id in relevant_ids]
    return {
        "recall": len(ranks) / len(relevant_ids) if relevant_ids else 0.0,
        "precision": len(ranks) / k,
        "reciprocal_rank": 1 / ranks[0] if ranks else 0.0,
    }


def build_index(fixtures: dict, embed, work_dir: Path, size: int, overlap: int) -> tuple[Index, list[Chunk]]:
    index = Index(Path(mkdtemp(prefix=f"chunks-{size}-{overlap}-", dir=work_dir)), embed)
    chunks = []
    for source in fixtures["documents"]:
        data = source["text"].encode()
        document = parse_document(data, source["filename"], len(data))
        chunks.extend(chunk_document(document, size, overlap))
    index.add(chunks)
    return index, chunks


def compare(fixtures: dict, embed, work_dir: Path, k: int, size: int, overlap: int) -> dict:
    index, chunks = build_index(fixtures, embed, work_dir, size, overlap)
    methods = defaultdict(list)
    without_evidence = []
    for case in fixtures["queries"]:
        relevant = {
            chunk.id for chunk in chunks
            if chunk.filename == case["document"] and case["evidence"] in chunk.text
        }
        if not relevant:
            without_evidence.append(case["id"])
        for mode in MODES:
            hits = retrieve(index, case["question"], k, mode, require_evidence=False)
            ranked = [hit.chunk.id for hit in hits]
            methods[mode].append({"case": case["id"], **metrics(ranked, relevant, k)})
    return {
        "chunk_size_words": size,
        "overlap_words": overlap,
        "indexed_chunks": len(chunks),
        "cases_lacking_complete_evidence": without_evidence,
        "methods": {
            mode: {
                "recall_at_k": round(mean(row["recall"] for row in rows), 4),
                "precision_at_k": round(mean(row["precision"] for row in rows), 4),
                "mrr": round(mean(row["reciprocal_rank"] for row in rows), 4),
                "cases": rows,
            } for mode, rows in methods.items()
        },
    }


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=Path(".documind/evaluation"))
    parser.add_argument("--cache", type=Path, default=Path(".documind/models"))
    parser.add_argument("--top-k", type=int, default=3, choices=range(1, 21))
    args = parser.parse_args()
    args.work_dir.mkdir(parents=True, exist_ok=True)
    fixtures = json.loads(Path(__file__).with_name("retrieval_cases.json").read_text(encoding="utf-8"))
    embed = LocalMiniLM(args.cache)
    print(json.dumps({
        "top_k": args.top_k,
        "documents": len(fixtures["documents"]),
        "questions": len(fixtures["queries"]),
        "experiments": [
            compare(fixtures, embed, args.work_dir, args.top_k, size, overlap)
            for size, overlap in [(100, 20), (25, 8)]
        ],
    }, indent=2))


if __name__ == "__main__":
    main()
