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
