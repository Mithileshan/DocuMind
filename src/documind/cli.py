"""Local ingestion and query command-line entry point."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
from time import perf_counter

from .chunking import chunk_document
from .generation import LocalChat, ProviderError, answer_question
from .index import Index, LocalMiniLM
from .ingestion import parse_document
from .retrieval import MODES, retrieve


def main() -> None:
    parser = ArgumentParser(description="Index documents and ask questions with citations.")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="Index a PDF, TXT or Markdown file.")
    ingest.add_argument("path", type=Path)
    query = commands.add_parser("query", help="Find a grounded answer in the index.")
    query.add_argument("question")
    query.add_argument("--top-k", type=int, default=5)
    query.add_argument("--mode", choices=MODES, default="reranked")
    options = parser.parse_args()
    directory = Path(os.getenv("DOCUMIND_DATA_DIR", ".documind"))
    cache = Path(os.getenv("DOCUMIND_MODEL_CACHE", str(directory / "models")))
    try:
        if options.command == "ingest":
            maximum = int(os.getenv("DOCUMIND_MAX_UPLOAD_BYTES", "10485760"))
            if maximum < 1:
                raise ValueError("DOCUMIND_MAX_UPLOAD_BYTES must be positive.")
            with options.path.open("rb") as handle:
                document = parse_document(handle.read(maximum + 1), options.path.name, maximum)
            chunks = chunk_document(document)
            Index(directory / "index", LocalMiniLM(cache)).add(chunks)
            result = {
                "document_id": document.id, "filename": document.filename,
                "chunk_count": len(chunks),
            }
        else:
            question = options.question.strip()
            if not question or len(question) > 2000 or not 1 <= options.top_k <= 20:
                raise ValueError("Provide a question of 1–2000 characters and top-k from 1 to 20.")
            index = Index(directory / "index", LocalMiniLM(cache))
            started = perf_counter()
            hits = retrieve(index, question, options.top_k, options.mode)
            retrieved = perf_counter()
            chat = LocalChat(
                os.getenv("DOCUMIND_LLM_URL", "http://127.0.0.1:8080/v1"),
                os.getenv("DOCUMIND_LLM_MODEL", "documind-local"),
            )
            result = answer_question(question, hits, chat)
            completed = perf_counter()
            result["timings_ms"] = {
                "retrieval": round((retrieved - started) * 1000, 2),
                "generation": round((completed - retrieved) * 1000, 2),
                "end_to_end": round((completed - started) * 1000, 2),
            }
    except (OSError, ValueError, ProviderError) as exc:
        parser.exit(1, f"documind: {exc}\n")
    print(json.dumps(result))
