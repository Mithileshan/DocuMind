# DocuMind architecture

## Status

Phase 1 design. Application behavior remains planned until demonstrated by the acceptance tests.

## Boundaries

| Component | Responsibility |
|---|---|
| Ingestion | Read PDF, TXT and Markdown, normalize whitespace, record page or line boundaries and reject empty inputs. |
| Chunking | Split normalized text into overlapping windows and derive predictable chunk IDs and citation locators. |
| Index | Embed chunks and queries with the same model and store text, vectors and metadata in a persistent ChromaDB collection. |
| Retrieval | Retrieve dense candidates. Add BM25, reciprocal rank fusion and cross-encoder reranking in DM-02. |
| Generation | Build a bounded evidence prompt, call a local open-source LLM and validate citations. |
| Interface | CLI first. FastAPI owns HTTP validation and Streamlit calls the API. |
| Evaluation | Run labeled retrieval cases and inspect answer claims against cited passages. |

```mermaid
flowchart LR
  Docs[PDF, TXT, Markdown] --> Ingest[Extract and normalize]
  Ingest --> Chunk[Chunk text and assign source IDs]
  Chunk --> Embed[Sentence embeddings]
  Embed --> Index[(Persistent ChromaDB)]
  UI[Streamlit or CLI] --> Service[Query service]
  Service --> Retrieval[Dense or hybrid retrieval]
  Index --> Retrieval
  Retrieval --> Prompt[Evidence prompt]
  Prompt --> LLM[Local LLM]
  LLM --> Validate[Validate citations]
  Validate --> UI
```

Deploy API, Streamlit and model inference as separate processes. Mount the ChromaDB data directory as a persistent volume, keep the model endpoint on a private interface, and use one writer process in the demonstration deployment. Local and containerized deployments use the same configuration variables.

## Conflicting policy evidence

The Gemini query path compares the same retrieved passages in one request. It returns verbatim candidate quotes grouped by conflicting fact. The application validates every source and excerpt before deciding whether to answer or request clarification. It resolves a same-scope policy lineage only when both policy identity and applicability match and explicit versions and effective dates agree on order. A request can name a historical date or version. It can also specify a scope that is uniquely identified in an explicit applicability statement. Otherwise the API returns clarification_required with conflicting source excerpts and asks which policy applies.

This check uses metadata visible in retrieved text, including Policy ID or Policy, Version, Effective date, and Applicability or Applies to. It does not infer policy authority from upload time or a filename. Scans without extracted text, missing metadata, conflicts outside the retrieved candidates and unverified organizational rules remain limitations. The offline provider uses its existing behavior.

A local check also recognizes strongly parallel passages that return incompatible numbers or coded identifiers as ordinary quotes. It only triggers on tightly matching statement structure and does not override an explicitly named qualifier. This check reuses the same citations and does not make an additional model request.

## Design decisions

All decisions are proposed until supported by verification.

| Decision | Rationale | Alternative and revisit condition |
|---|---|---|
| DM-ADR-01 local persistent ChromaDB | Run the core through a single process without an external database. | Consider separate database service when deployment needs multiple writers. |
| DM-ADR-02 source IDs generated during ingestion | Keep citations traceable through retrieval, prompting and response validation. | Position-independent text hashes can collapse repeated passages and lose locators. |
| DM-ADR-03 local open-source LLM adapter | Keep document context on the demo machine and make provider behavior injectable. | Hosted models simplify hardware needs and require explicit external data handling. |
| DM-ADR-04 reciprocal rank fusion for hybrid retrieval | Dense and sparse raw scores use different scales. Fuse ordinal ranks before reranking. | Calibrated linear mixing requires a labeled tuning set. |
| DM-ADR-05 evaluation thresholds chosen from validation data | Quantify retrieval quality and unsupported answers without tuning on final cases. | Revisit corpus size, model checkpoint, and model-assisted grading agreement during DM-04. |

DM-01 verified MiniLM embeddings and Qwen2.5-0.5B-Instruct through llama.cpp. DM-02 verified deterministic reranking without a second model. Its provisional evidence gate uses cosine similarity or lexical coverage. Threshold validation on representative cases remains open. See the [DM-02 report](DM-02_REPORT.md) for measured results and trade-offs.

## System flow

Planned. Consult the progress tracker for verified behavior.

```mermaid
sequenceDiagram
  actor User
  participant App as CLI or Streamlit
  participant API as RAG service
  participant Store as ChromaDB
  participant Model as Local LLM
  User->>App: Submit document
  App->>API: Upload bytes and filename
  API->>API: Extract, normalize, chunk, and embed
  API->>Store: Upsert chunks by stable IDs
  API-->>App: Document ID and chunk count
  User->>App: Ask a question
  App->>API: Send question and retrieval limit
  API->>Store: Retrieve matching chunks
  Store-->>API: Return evidence and metadata
  alt Adequate evidence
    API->>Model: Generate answer from numbered evidence
    Model-->>API: Answer and citation IDs
    API->>API: Resolve cited IDs against retrieved chunks
  else No usable evidence
    API->>API: Return insufficient evidence
  end
  API-->>App: Answer status and validated citations
```

```mermaid
flowchart TD
  A[Bytes and safe display name] --> B[Validate format and request size]
  B --> C[Extract text with page or line locators]
  C --> D[Normalize and chunk]
  D --> E[Attach source and chunk IDs]
  E --> F[Upsert metadata, text and embeddings]
```

Repeat ingestion of the same document is idempotent. PDF extraction failures and documents without extractable text return a validation error. Model timeouts return a service error with a retryable indication. Log operation IDs and timings while omitting document bodies, user questions and credentials.

## Technology stack

Verified through DM-03. Deployment dependency locking remains planned.

| Layer | Proposed choice | Trade-off |
|---|---|---|
| Runtime | Python 3.10+ in a repository-local virtual environment | Pin the tested interpreter in CI and containers. |
| PDF and text | pypdf, UTF-8 TXT and Markdown | Text PDFs are supported initially. Image-only documents need OCR outside the first milestone. |
| Embeddings | Chroma default all-MiniLM-L6-v2 embedding model | Model startup and inference consume local compute. Lock the model identity per collection. |
| Vector index | ChromaDB persistent client | Embedded storage simplifies the demo and favors one writer. |
| Orchestration | LangChain prompt and model adapters with explicit Python retrieval code | Keeps evidence and adapter boundaries visible in tests. |
| Generation | Local open-source instruct model through an OpenAI-compatible server such as llama.cpp | Qwen2.5-0.5B-Instruct GGUF is the first candidate. Verify citation fidelity and latency on the available CPU. |
| HTTP/UI | FastAPI and Streamlit | Allows independent API tests and a small user-facing demo. |

Use `DOCUMIND_DATA_DIR`, `DOCUMIND_MODEL_CACHE`, `DOCUMIND_LLM_MODEL`, `DOCUMIND_LLM_URL`, `DOCUMIND_API_URL`, `DOCUMIND_MAX_UPLOAD_BYTES` and `DOCUMIND_LLM_TIMEOUT_SECONDS`. See the example environment configuration. Keep actual secrets and generated files local.
