# Acceptance criteria

Planned gates. Record commands, environment and actual outputs in the progress tracker.

| Epic | Evidence required before checkpoint |
|---|---|
| DM-01 | CLI ingests all three supported formats, reopens persisted data, and answers a known question using the configured local provider. Citation locators resolve to the expected source. Tests exercise duplicates and malformed files. |
| DM-02 | BM25, dense retrieval, rank fusion and reranking can be compared on the same labeled questions. An unsupported question returns insufficient evidence. Chunk-size experiments include their configuration and outcomes. |
| DM-03 | API uploads and queries work through the Streamlit UI. Integration checks cover malformed requests, oversize files, provider failure and citations. |
| DM-04 | Evaluation produces Recall@K, Precision@K, MRR, answer faithfulness and relevance, retrieval/generation/end-to-end latency and a reproducible dense-versus-advanced comparison. Unit and integration suites pass. |
| DM-05 | Clean environment setup and container build are reproducible. CI passes and the documented demonstration completes from ingestion to citations. |

The project completion gate requires all five checkpoints, an actual provider smoke run, passing regression tests and remote verification of the final commit.
