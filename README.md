# DocuMind — Enterprise RAG Knowledge Assistant

## Project status

**Phase 1 complete — Gemini integration, policy conflict handling, and deployment verified.**

The [working CLI](#working-cli) implements the core retrieval pipeline. The original project scope, expected results, and planned evaluation appear below.

## Project overview

DocuMind will let users ask natural-language questions over enterprise documents, internal policies, wikis, and PDFs.

## Problem statement

Employees often need to search across scattered documents, and useful answers need citations that let readers verify the source.

## Project objectives

Support document uploads and natural-language queries, retrieve relevant passages, and generate answers grounded in those passages.

## Proposed architecture

```mermaid
flowchart TD
  A[Enterprise documents] --> B[Parse, chunk, and embed]
  B --> C[ChromaDB index]
  D[Streamlit UI] --> E[FastAPI query endpoint]
  E --> F[Embed query and retrieve passages]
  C --> F
  F --> G[Rerank passages]
  G --> H[Open-source LLM]
  H --> I[Answer with source citations]
```

## Technology stack

Python, LangChain, ChromaDB, an open-source LLM, FastAPI, and Streamlit.

## Planned features

- Ingest and preprocess documents, then chunk the text and retain source metadata.
- Generate embeddings, index chunks in ChromaDB, and retrieve candidates using semantic similarity.
- Rerank candidates and generate context-grounded answers with source citations.
- Expose upload and query flows through a FastAPI backend and Streamlit UI.
- Evaluate retrieval and answer generation.

## Expected results

- Users can upload documents and query them from the UI or through API endpoints.
- The system retrieves relevant chunks and cites sources in its answers.
- Reranking improves retrieval relevance over similarity search alone, and grounding reduces unsupported answers. Both are hypotheses to test.

## Planned evaluation metrics

- Recall@K, Precision@K, and Mean Reciprocal Rank (MRR) on queries with labeled relevant passages.
- Answer faithfulness to retrieved evidence and relevance to the question.
- Retrieval latency and end-to-end response latency.

## Development roadmap

1. Define supported document formats and assemble a labeled evaluation set.
2. Build ingestion, chunking, indexing, and baseline retrieval.
3. Add reranking, answer generation with citations, and the API and UI.
4. Compare retrieval variants and evaluate answer quality and latency.


## Project documentation

See the [architecture](docs/ARCHITECTURE.md), [development backlog](docs/PROJECT_BACKLOG.md), [milestone gates](docs/ACCEPTANCE_CRITERIA.md) and [progress tracker](docs/PROGRESS_TRACKER.md).

## Working CLI

The core milestone supports local PDF, TXT and Markdown ingestion, persistent dense or hybrid retrieval, and extractive answers with validated source citations. Deployment preparation remains on the roadmap.

Use Python 3.10 and create a virtual environment in this repository. The first ingest downloads the MiniLM embeddings model to the configured local model cache. Start a local OpenAI-compatible chat server, such as llama.cpp with Qwen3 4B GGUF, before querying. Required server route is `POST /v1/chat/completions` with JSON-object response formatting.

```powershell
py -3.10 -m venv .venv
.venv/Scripts/python -m pip install -c requirements.lock -e '.[app,test]'
$env:DOCUMIND_LLM_URL = 'http://127.0.0.1:8080/v1'
$env:DOCUMIND_LLM_MODEL = 'documind-local'
New-Item -ItemType Directory -Force .documind | Out-Null
'Full-time employees receive 22 days of vacation per year.' | Set-Content -Encoding UTF8 .documind/sample-policy.txt
.venv/Scripts/python -m documind ingest .documind/sample-policy.txt
.venv/Scripts/python -m documind query 'How many days of vacation do full-time employees receive per year?'
.venv/Scripts/python -m pytest -q
```

The example configuration lists environment variables to export before running the CLI. Index data and embeddings are stored under `.documind/` by default. See the [DM-01 engineering report](docs/DM-01_REPORT.md) for verification details and limitations.


Use `--mode` on a query to choose `dense`, `bm25`, `hybrid`, or `reranked` (default). See the [DM-02 engineering report](docs/DM-02_REPORT.md) to reproduce the retrieval comparison.


## Model selection

Gemini 3.1 Flash-Lite passed the standalone benchmark with 19/20 correct answers, 19/20 correct citations and 10/10 unsupported abstentions. The application supports Gemini as an explicit opt-in and Qwen3 4B for offline use. The [deployment guide](docs/DEPLOYMENT.md) includes both setup paths. See the [standalone benchmark](evaluation/MODEL_BENCHMARK.md) and [RAG release evidence](docs/GEMINI_RELEASE.md) for the separate quality gates.

## FastAPI and Streamlit

Start the local model server as in the CLI example. Install the web dependencies with `python -m pip install -e '.[app,test]'` in the project virtual environment.

Start the API in one terminal and open its interactive documentation at `http://127.0.0.1:8000/docs`.

```powershell
.venv/Scripts/python -m uvicorn documind.api:app --host 127.0.0.1 --port 8000
```

Start Streamlit in another terminal and open `http://127.0.0.1:8501`.

```powershell
$env:DOCUMIND_API_URL = 'http://127.0.0.1:8000'
.venv/Scripts/python -m streamlit run frontend/streamlit_app.py --server.address 127.0.0.1
```

Upload a document, select **Index document**, then enter a question. The interface displays source names and page or line locators below a grounded answer. See the [API contracts](docs/API_CONTRACTS.md) and [DM-03 engineering report](docs/DM-03_REPORT.md) for the endpoint schemas and verification.


## Evaluation

Run `python -m evaluation.end_to_end` with the local chat server running to compare dense and reranked hybrid modes on the held-out synthetic fixture. Both modes had Recall@3 of 1.0000, Precision@3 of 0.3333, MRR@3 of 1.0000, and relevant answers on 8/8 answerable questions. Each mode correctly abstained on 2/4 unsupported questions. The [DM-04 report](docs/DM-04_REPORT.md) documents the rubric, actual local timings and failure cases.


## Deployment and smoke demo

See the [deployment guide](docs/DEPLOYMENT.md) for a pinned local model, dependency constraints, Docker Compose and the repeatable smoke demo. The container and local demos use the same API and Streamlit entry points. The [hosted verification](https://github.com/Mithileshan/DocuMind/actions/runs/46091172938) passed the test suite, container build, runtime smoke and index persistence after restart. The final quality regression retained 27/28 correct answers and citations and 22/22 correct unsupported abstentions. For an unresolved policy conflict, the UI shows the competing passages and asks which scope, date, or version applies. See the [release report](docs/GEMINI_RELEASE.md) for measured conflict coverage and limits.

## Results

DocuMind answered a question about a synthetic vacation policy and cited the exact line in the source document.

![DocuMind Streamlit answering a vacation policy question and citing the source line](docs/images/documind-cited-answer.png)

## Workspace mode

Set DOCUMIND_ADMIN_TOKEN to a random secret of at least 32 characters before starting the API. Keep it server-side. This enables the following routes and disables the legacy /documents and /query endpoints. Without the variable, the single-user demo remains available. Use TLS beyond localhost.

1. POST /workspaces?name=Finance with an administrator Bearer token. Save the returned workspace ID and one-time token securely.
2. Enter those credentials in the Streamlit sidebar, or use the workspace Bearer token for all remaining calls.
3. POST raw document bytes to /workspaces/{id}/documents?filename=guide.txt&department=Finance&document_type=policy. Add document_id to publish a replacement. Duplicate active content returns HTTP 409.
4. GET /workspaces/{id}/documents returns revision history. DELETE /workspaces/{id}/documents/{document_id} removes the active version from future searches.
5. POST /workspaces/{id}/query with {"question":"What is the policy?","department":"Finance","version":2}. Filters are optional and only match active revisions.

SQLite tracks active revision IDs and hashes. Dense and lexical retrieval use the same allowlist in a separate workspace-mode Chroma index. Deletion is logical. Historical vectors remain on disk. Writes serialize during indexing. Workspace tokens grant full read and write access within one workspace. The original single-user index is separate and is not migrated automatically.

## Workspace verification on Windows

The isolated Python 3.10 install passed `pip check` and the automated test suite (78 tests collected at the time of the workspace verification; rerun `python -m pytest -q` in a fully installed environment to reconfirm). HTTP checks covered workspace isolation (403), duplicate uploads (409), replacement, exclusion of old revisions and deletion. Chromium verified an authenticated upload and a cited answer.

![Authenticated query with masked credentials and source excerpt](docs/images/workspace.png)

Run `python -m evaluation.workspace_benchmark` with the MiniLM cache and local inference service configured. Compare the baseline and workspace reports under the data directory. On the 12 held-out queries with Qwen3 4B Q4_K_M, both paths and both retrieval modes had recall@3 of 1.0, six relevant answers out of eight and four correct abstentions out of four. All six answers were faithful. The model abstained on `service-form` and `guest-access` despite retrieved evidence. This small comparison is separate from the release regression.

## Local verification scope

For native Ollama set DOCUMIND_LLM_URL to http://127.0.0.1:11434/api and DOCUMIND_LLM_MODEL to an installed model that supports think=false. This reserves the output budget for JSON. The /v1 path retains OpenAI-compatible requests. Run python -m evaluation.workspace_benchmark on the twelve local cases. With DOCUMIND_ADMIN_TOKEN configured, /documents and /query are absent, as verified by test_secure_mode. Keep the unscoped demo on loopback.

The historical Gemini release scored 27/28 cited answers on answerable synthetic cases and 22/22 unsupported abstentions. This is a separate provider and dataset from the current local benchmark. See docs/GEMINI_RELEASE.md for conflict handling and revision history.

## Current local representative evaluation (separate from historical Gemini results)

A current local evaluation was run on 2026-12-19 against the held-out synthetic fixture (`evaluation/heldout_cases.json`, SHA-256 `266232900b34ad4d27bbd082747dd27069384ac99b6a40ea149baec08ae3313c`), using a 4-query subset (`loan-display`, `rail-approval`, `train-ticket-count`, `ev-battery`; subset SHA-256 `e367a7d8be507b86360075473d65999e4acd60d6c2994074845c36cd04ee2758`) because the local machine only had a small quantized model.

- Commit: `4920b1bb8933f9f045c884e28bc9c1ec08c94903`
- Environment: Windows 10, Python 3.10.11, native Ollama `/api/chat` at `http://127.0.0.1:11434/api`, model `qwen3.5:9b-unsloth-iq2-m` (model identity from the local Ollama API model list and configured alias).
- Context: 8 indexed synthetic chunks, top_k = 3, elapsed 35.09 s.
- Results (both `dense` and `reranked` retrieval modes): Recall@3 1.0, Precision@3 0.3333, MRR@3 1.0; relevant answers 2/2 on the answerable subset; correct abstentions 2/2 on the unsupported subset; faithful answers 2/2. End-to-end latency p50 2117.51 ms, p95 14153.74 ms (generation p50 2045.01 ms; retrieval p50 47.06 ms).

This is a small local subset run with a different quantized model and is **not** a fresh Gemini evaluation, not the full 12-case fixture, and not a production accuracy claim. Full provenance is stored in `docs/local_current_eval.json`. The historical Gemini release figures (27/28 cited answers on answerable synthetic cases, 22/22 unsupported abstentions) remain historical and are kept separate in `docs/GEMINI_RELEASE.md`.

