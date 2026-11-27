"""Shared ingestion and retrieval operations for the CLI and HTTP API."""
from dataclasses import dataclass
import os
from pathlib import Path
from threading import Lock
from time import perf_counter

from .chunking import chunk_document
from .generation import LocalChat, answer_question
from .index import Index, LocalMiniLM
from .ingestion import parse_document
from .retrieval import RetrievalMode, retrieve


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    model_cache: Path
    llm_url: str
    llm_model: str
    max_upload_bytes: int = 10_485_760
    llm_timeout_seconds: float = 60

    @classmethod
    def from_environment(cls) -> "Settings":
        directory = Path(os.getenv("DOCUMIND_DATA_DIR", ".documind"))
        maximum = int(os.getenv("DOCUMIND_MAX_UPLOAD_BYTES", "10485760"))
        timeout = float(os.getenv("DOCUMIND_LLM_TIMEOUT_SECONDS", "60"))
        if maximum < 1 or not 0 < timeout < float("inf"):
            raise ValueError("Upload size and model timeout must be positive and finite.")
        return cls(
            data_dir=directory,
            model_cache=Path(os.getenv("DOCUMIND_MODEL_CACHE", str(directory / "models"))),
            llm_url=os.getenv("DOCUMIND_LLM_URL", "http://127.0.0.1:8080/v1"),
            llm_model=os.getenv("DOCUMIND_LLM_MODEL", "documind-local"),
            max_upload_bytes=maximum,
            llm_timeout_seconds=timeout,
        )


class DocuMindService:
    def __init__(self, settings: Settings, *, index: Index | None = None, chat=None):
        self.settings = settings
        self._index = index
        self._writer = Lock()
        self._index_lock = Lock()
        self._chat = chat if chat is not None else LocalChat(
            settings.llm_url, settings.llm_model, settings.llm_timeout_seconds,
        )

    @property
    def index(self) -> Index:
        with self._index_lock:
            if self._index is None:
                settings = self.settings
                self._index = Index(settings.data_dir / "index", LocalMiniLM(settings.model_cache))
            return self._index

    def health(self) -> None:
        self.index.collection.count()

    def ingest(self, data: bytes, filename: str) -> dict:
        document = parse_document(data, filename, self.settings.max_upload_bytes)
        chunks = chunk_document(document)
        with self._writer:
            self.index.add(chunks)
        return {
            "document_id": document.id,
            "filename": document.filename,
            "chunk_count": len(chunks),
        }

    def query(self, question: str, top_k: int = 5, mode: RetrievalMode = "reranked") -> dict:
        question = question.strip()
        if not question or len(question) > 2000 or not 1 <= top_k <= 20:
            raise ValueError("Provide a question of 1–2000 characters and top-k from 1 to 20.")
        index = self.index
        started = perf_counter()
        hits = retrieve(index, question, top_k, mode)
        retrieved = perf_counter()
        result = answer_question(question, hits, self._chat)
        completed = perf_counter()
        result["timings_ms"] = {
            "retrieval": round((retrieved - started) * 1000, 2),
            "generation": round((completed - retrieved) * 1000, 2),
            "end_to_end": round((completed - started) * 1000, 2),
        }
        return result
