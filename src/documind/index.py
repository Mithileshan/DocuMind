"""Persistent Chroma vector index with explicit embedding lifecycle."""
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .chunking import Chunk


MODEL = "all-MiniLM-L6-v2"
INDEX_VERSION = 1
Embedder = Callable[[list[str]], list[list[float]]]


def LocalMiniLM(cache_dir: Path):
    """Place the Chroma model cache with this project's local state."""

    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

    class CachedModel(ONNXMiniLM_L6_V2):
        DOWNLOAD_PATH = cache_dir / ONNXMiniLM_L6_V2.MODEL_NAME

    return CachedModel()


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float
    rank: int


class IndexConfigurationError(ValueError):
    """The selected collection has conflicting configuration."""


class ChunkLimitError(ValueError):
    """The document yields more chunks than a single write can accept."""


class Index:
    revisions: list[str] | None = None

    def scoped(self, revisions: list[str]):
        from copy import copy
        view = copy(self)
        view.revisions = list(revisions)
        return view

    def _filters(self):
        return {"where": {"document_id": {"$in": self.revisions}}} if self.revisions else {}

    def __init__(self, directory: Path, embed: Embedder, model_id: str = MODEL):
        import chromadb
        from chromadb.config import Settings

        self.embed = embed
        self.client = chromadb.PersistentClient(
            path=str(directory), settings=Settings(anonymized_telemetry=False),
        )
        metadata = {"embedding_model": model_id, "index_version": INDEX_VERSION}
        self.collection = self.client.get_or_create_collection(
            name=f"documind-v{INDEX_VERSION}",
            metadata=metadata,
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
        )
        if self.collection.metadata != metadata:
            raise IndexConfigurationError("The index uses a different embedding model or configuration.")

    def add(self, chunks: list[Chunk]) -> None:
        if not chunks:
            return
        ids = [chunk.id for chunk in chunks]
        if len(chunks) > self.client.get_max_batch_size():
            raise ChunkLimitError("Document yields too many chunks for a single index write.")
        existing = set(self.collection.get(ids=ids, include=[])["ids"])
        pending = [chunk for chunk in chunks if chunk.id not in existing]
        if not pending:
            return
        texts = [chunk.text for chunk in pending]
        self.collection.upsert(
            ids=[chunk.id for chunk in pending],
            documents=texts,
            embeddings=self.embed(texts),
            metadatas=[chunk.metadata() for chunk in pending],
        )

    def search(self, question: str, top_k: int) -> list[Hit]:
        if self.revisions == []:
            return []
        limit = min(top_k, self.collection.count())
        if not limit:
            return []
        result = self.collection.query(query_embeddings=self.embed([question]), n_results=limit,
                                       **self._filters())
        return [
            Hit(Chunk(id=chunk_id, text=text, **meta), 1 - distance, rank)
            for rank, (chunk_id, text, meta, distance) in enumerate(zip(
                result["ids"][0], result["documents"][0],
                result["metadatas"][0], result["distances"][0],
                strict=True,
            ), start=1)
        ]

    def all_chunks(self) -> list[Chunk]:
        if self.revisions == []:
            return []
        result = self.collection.get(include=["documents", "metadatas"], **self._filters())
        return [
            Chunk(id=chunk_id, text=text, **meta)
            for chunk_id, text, meta in zip(
                result["ids"], result["documents"], result["metadatas"], strict=True,
            )
        ]
