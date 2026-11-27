# Test strategy

The [DM-04 report](DM-04_REPORT.md) records the verified regression and held-out evaluation results. The following strategy tracks both implemented coverage and future validation.

- Unit tests cover file validation, text normalization, PDF locators, chunk overlap, stable IDs, prompt boundaries, citation resolution, sparse scoring and rank fusion.
- Persistence tests ingest known text into temporary ChromaDB storage, reopen the index and rerun retrieval. Duplicate ingestion must keep chunk counts stable.
- Contract tests inject controlled model and embedding substitutes to cover normal answers, unsupported evidence, timeouts and citation hallucinations. Keep fixtures local and synthetic.
- End-to-end smoke uses the actual embedding and generation backends, records model IDs and produces a citation to a known passage.
- Evaluation uses labeled relevance judgments by fixture question and an unsupported-query subset. Report corpus size, K, method, run configuration and timing units. Grade answer claims against references with an explicit rubric.
- Security regression covers filename traversal, oversized uploads and document-borne instructions that attempt to change the system prompt.
