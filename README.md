# DocuMind — Enterprise RAG Knowledge Assistant

## Project status

**Under Development — Phase 0: Project Planning and Repository Initialization**

This repository contains the project plan. The architecture, features, and evaluation below describe future work.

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


## Phase 1 planning

See the [architecture](docs/ARCHITECTURE.md), [development backlog](docs/PROJECT_BACKLOG.md), [agent assignments](docs/AGENT_ASSIGNMENTS.md), [milestone gates](docs/ACCEPTANCE_CRITERIA.md) and [progress tracker](docs/PROGRESS_TRACKER.md).
