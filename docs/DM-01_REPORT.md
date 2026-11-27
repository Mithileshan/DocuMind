# DM-01 engineering report

## Verified behavior

DocuMind now ingests PDF, TXT and Markdown via CLI, embeds normalized chunks with Chroma's all-MiniLM-L6-v2 ONNX model, persists them in ChromaDB, and queries an OpenAI-compatible local model. The answer is an exact excerpt selected by the LLM. The service resolves its passage number to the stored chunk and includes the original filename and one-based page or line range. A missing passage, malformed model output or a quote absent from the selected chunk produces an insufficient-evidence response.

## Verification

- Python 3.10, ChromaDB 1.5.9, LangChain Core 1.7.7, and pypdf 6.21.4 ran the suite. `python -m pytest -q` passed 12 tests. `python -m pip check` reported no broken requirements.
- Separate CLI invocations ingested three synthetic documents, one per supported format, and each yielded one indexed chunk. Tests additionally verified blank and malformed document rejection, one-based locators, stable chunk IDs, duplicate ingestion and citations.
- A separate CLI process queried a persisted index using llama.cpp b12816 and Qwen2.5-0.5B-Instruct GGUF, checkpoint revision `9217f5db79a29953eb74d5343926648285ec7e67`. It answered “Full-time employees receive 22 days of vacation per year.” and cited `smoke-policy.txt` line 1. This single smoke measured 255.25 ms retrieval and 652.13 ms generation. Those values are diagnostic observations for that run.
- Reproduce with the README commands. The query’s `timings_ms` starts after index initialization and excludes Python process startup.

## Design and trade-offs

The ingestion path preserves location before normalizing whitespace. Windows of 100 words with 20 words of overlap preserve context without losing the chunk's page or line span. Chunk IDs hash the document identity, window settings and ordinal. Embeddings use one model for ingest and query and Chroma ranks with cosine distance. Explicit IDs keep retries idempotent for a single writer and preserve the first source display name for duplicate content. A versioned collection rejects unexpected embedding settings.

Extractive output keeps citation validation deterministic and limits answers to one evidence passage. Free-form summaries could answer multi-source questions more naturally and would need claim-level validation. Dense-only search can miss exact identifiers or rank a loosely related passage first. The advanced retrieval milestone will test BM25, fusion and reranking on a labeled corpus. Image-only PDFs require OCR outside the implemented scope.

## Debugging and interview prompts

Review the document locator and chunk ID first when a citation looks wrong. Check retrieval output and the active index version before debugging model behavior. A provider error is reported separately from a valid abstention response.

- Why does a chunk ID depend on both document identity and window settings?
- Why validate the evidence quote after generation even when the prompt requests citations?
- Where could cosine similarity fail, and how would BM25 help?
- How would you deploy a persistent index that needs concurrent writers?
