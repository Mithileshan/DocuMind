"""Dense, sparse and hybrid retrieval for a single local index."""
from collections import Counter
from collections.abc import Iterable
from math import log1p
import re
from typing import Literal

from .chunking import Chunk
from .index import Hit, Index


RetrievalMode = Literal["dense", "bm25", "hybrid", "reranked"]
MODES = ("dense", "bm25", "hybrid", "reranked")
RRF_CONSTANT = 60
MIN_COSINE = 0.5
STOP_WORDS = frozenset("""
a an and are as at be by can could did do does for from had has have how i in is it
many may me much of on or our per please should that the their this to was were
what when where which who why will with would you your
""".split())


def terms(text: str) -> list[str]:
    """Retain identifiers such as VPN-042 as well as their hyphenated parts."""
    result = []
    for word in re.findall(r"[^\W_]+(?:[-_][^\W_]+)*", text.casefold()):
        if word not in STOP_WORDS:
            result.append(word)
            if "-" in word or "_" in word:
                result.extend(part for part in re.split(r"[-_]", word) if part not in STOP_WORDS)
    return result


def sorted_hits(scores: Iterable[tuple[Chunk, float]], limit: int) -> list[Hit]:
    return [
        Hit(chunk, score, rank)
        for rank, (chunk, score) in enumerate(
            sorted(scores, key=lambda item: (-item[1], item[0].id))[:limit], 1,
        )
    ]


def bm25(question: str, chunks: list[Chunk], limit: int) -> list[Hit]:
    query = set(terms(question))
    if not query or not chunks:
        return []
    token_counts = [(chunk, Counter(terms(chunk.text))) for chunk in chunks]
    document_lengths = [counts.total() for _, counts in token_counts]
    average_length = sum(document_lengths) / len(chunks)
    if not average_length:
        return []
    frequencies = Counter(term for _, counts in token_counts for term in query & counts.keys())
    idf = {
        term: log1p((len(chunks) - count + 0.5) / (count + 0.5))
        for term, count in frequencies.items()
    }
    scores = []
    k1, b = 1.2, 0.75
    for (chunk, counts), length in zip(token_counts, document_lengths, strict=True):
        length_factor = k1 * (1 - b + b * length / average_length)
        score = sum(
            idf[term] * counts[term] * (k1 + 1) / (counts[term] + length_factor)
            for term in sorted(query & counts.keys())
        )
        if score:
            scores.append((chunk, score))
    return sorted_hits(scores, limit)


def fuse(rankings: list[list[Hit]], limit: int) -> list[Hit]:
    scores: dict[str, float] = {}
    chunks: dict[str, Chunk] = {}
    for ranking in rankings:
        for hit in ranking:
            chunk_id = hit.chunk.id
            chunks[chunk_id] = hit.chunk
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (RRF_CONSTANT + hit.rank)
    return sorted_hits(((chunks[chunk_id], score) for chunk_id, score in scores.items()), limit)


def lexical_match(query: set[str], chunk: Chunk) -> float:
    return len(query & set(terms(chunk.text))) / max(len(query), 1)


def rerank(question: str, fused: list[Hit], dense_scores: dict[str, float], limit: int) -> list[Hit]:
    query_order = terms(question)
    query = set(query_order)
    query_pairs = set(zip(query_order, query_order[1:]))
    scores = []
    for hit in fused:
        chunk_terms = terms(hit.chunk.text)
        coverage = len(query & set(chunk_terms)) / max(len(query), 1)
        proximity = len(query_pairs & set(zip(chunk_terms, chunk_terms[1:]))) / max(len(query_pairs), 1)
        similarity = max(0.0, dense_scores.get(hit.chunk.id, 0.0))
        agreement = hit.score * (RRF_CONSTANT + 1) / 2
        score = 0.45 * similarity + 0.35 * coverage + 0.10 * proximity + 0.10 * agreement
        scores.append((hit.chunk, score))
    return sorted_hits(scores, limit)


def retrieve(
    index: Index, question: str, top_k: int, mode: RetrievalMode = "reranked",
    *, require_evidence: bool = True,
) -> list[Hit]:
    if mode not in MODES:
        raise ValueError(f"Unknown retrieval mode: {mode}")
    limit = max(20, top_k * 3)
    dense = index.search(question, limit) if mode != "bm25" else []
    sparse = bm25(question, index.all_chunks(), limit) if mode != "dense" else []
    dense_scores = {hit.chunk.id: hit.score for hit in dense}
    if mode == "dense":
        ranked = dense
    elif mode == "bm25":
        ranked = sparse
    else:
        ranked = fuse([dense, sparse], limit)
        if mode == "reranked":
            ranked = rerank(question, ranked, dense_scores, limit)
    if require_evidence:
        query = set(terms(question))
        ranked = [
            hit for hit in ranked
            if dense_scores.get(hit.chunk.id, 0.0) >= MIN_COSINE
            or lexical_match(query, hit.chunk) >= 0.5
        ]
    return [Hit(hit.chunk, hit.score, rank) for rank, hit in enumerate(ranked[:top_k], 1)]
