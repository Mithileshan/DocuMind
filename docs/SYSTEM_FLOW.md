# System flow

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
