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
