# DM-02 engineering report

## Verified functionality

DocuMind now supports dense retrieval, BM25, hybrid retrieval with reciprocal rank fusion, and a reranked hybrid mode. The CLI defaults to reranked hybrid and accepts `--mode dense`, `--mode bm25`, `--mode hybrid` or `--mode reranked`. The evidence gate can abstain before generation. Returned answers retain validated PDF page or text line citations.

## Design and trade-offs

BM25 scores term frequency, inverse document frequency and chunk length. The tokenizer preserves identifiers such as `VPN-042` alongside their components. Reciprocal rank fusion adds `1 / (60 + rank)` per ranking and merges duplicate chunk IDs. The deterministic reranker combines cosine similarity, informative-term coverage, adjacent query-term matches, and fusion agreement. It requires no second model or download.

Before generating, a candidate must meet either cosine similarity of 0.5 or one-half informative-term overlap. These are provisional heuristics. Similar questions without an answer can pass the gate, and valid paraphrases with sparse overlap can fail. The generator still checks that its quoted answer exists in the selected chunk.

BM25 currently scans all stored chunks at request time. This favors a small single-process deployment. For a larger corpus, use a maintained sparse index and benchmark its update cost, memory and latency. A cross-encoder could improve query-passage scoring with additional compute and a separate validation corpus.

## Relevance comparison and chunk experiment

Run `python -m evaluation.retrieval` from the repository root. It creates isolated local indexes and reports per-case metrics. The benchmark uses Chroma MiniLM, six synthetic documents and six labeled questions. A chunk is relevant if it contains the complete expected quotation from the labeled document. Retrieval ranks are measured before abstention. Precision uses the fixed denominator K, and MRR truncates at K.

| Chunk size / overlap | Chunks | Method | Recall@3 | Precision@3 | MRR@3 |
|---|---:|---|---:|---:|---:|
| 100 / 20 words | 6 | Dense | 1.0000 | 0.3333 | 0.9167 |
| 100 / 20 words | 6 | BM25 | 1.0000 | 0.3333 | 1.0000 |
| 100 / 20 words | 6 | Hybrid | 1.0000 | 0.3333 | 1.0000 |
| 100 / 20 words | 6 | Reranked | 1.0000 | 0.3333 | 1.0000 |
| 25 / 8 words | 18 | Dense | 1.0000 | 0.3333 | 1.0000 |
| 25 / 8 words | 18 | BM25 | 1.0000 | 0.3333 | 0.7500 |
| 25 / 8 words | 18 | Hybrid | 1.0000 | 0.3333 | 1.0000 |
| 25 / 8 words | 18 | Reranked | 1.0000 | 0.3333 | 1.0000 |

With 100-word chunks, dense search ranked the correct `VPN-042` evidence second and hybrid moved it to first. With shorter chunks, dense, hybrid, and reranked modes tied, while BM25 moved three correct passages from first to second. Each case retained a complete evidence quotation at each chunk size. This synthetic comparison supports keeping both retrieval signals and does not establish generalization or an independent reranking gain.

## Verification and debugging

All 16 tests passed. The suite covers exact identifiers, candidate deduplication, reranking and abstention. The real reranked CLI preserved the expected 22-day answer and citation to `smoke-policy.txt` line 1. A question about the nearest supernova returned insufficient evidence and zero citations while the configured generation port was intentionally unavailable.

Compare modes with the same index and query when diagnosing ranking. Inspect source chunk boundaries when a short-window experiment drops a relevant passage. If a query abstains unexpectedly, inspect the lexical overlap and dense score before changing thresholds.

- Why does fusion use ranks across BM25 and dense retrieval?
- When does a sparse match help where dense retrieval struggles?
- What does a higher MRR with unchanged Recall@3 say about user experience?
- What work would an incremental sparse index move from query time to ingest time?
