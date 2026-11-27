"""Local ingestion and query command-line entry point."""
from argparse import ArgumentParser
import json
from pathlib import Path

from .generation import ProviderError
from .retrieval import MODES
from .service import DocuMindService, Settings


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
    try:
        settings = Settings.from_environment()
        service = DocuMindService(settings)
        if options.command == "ingest":
            with options.path.open("rb") as handle:
                result = service.ingest(handle.read(settings.max_upload_bytes + 1), options.path.name)
        else:
            result = service.query(options.question, options.top_k, options.mode)
    except (OSError, ValueError, ProviderError) as exc:
        parser.exit(1, f"documind: {exc}\n")
    print(json.dumps(result))
