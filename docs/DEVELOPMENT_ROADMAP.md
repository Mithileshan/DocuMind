# Development roadmap

All implementation milestones are planned.

| Order | Epic | Dependency | Cumulative scope estimate |
|---|---|---|---|
| 1 | DM-01 Core RAG | Verified planning checkpoint | 60% |
| 2 | DM-02 Advanced retrieval | DM-01 | 75% |
| 3 | DM-03 FastAPI and Streamlit | DM-02 | 85% |
| 4 | DM-04 Evaluation and reliability | DM-03 | 95% |
| 5 | DM-05 Production readiness | DM-04 | 100% |

Progress is measured by accepted tasks. Proposed repository layout follows.

```text
DocuMind/
  src/documind/     ingestion, retrieval, generation, service, CLI, API
  frontend/         Streamlit entry point
  tests/            unit, integration and fixtures
  evaluation/       labeled questions and benchmark entry point
  docs/             design, backlog and verification
  .github/workflows/
  .env.example
  pyproject.toml
  Dockerfile
  compose.yaml
  AGENTS.md
  README.md
```
