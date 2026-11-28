# DocuMind backlog

Planning scope. Completion evidence and checkpoints are entered when verified. Work transitions through BACKLOG, READY, IN_PROGRESS, IN_REVIEW, TESTING and DONE. Use BLOCKED when an identified dependency prevents progress.

Project → Epic → Story → Task → Subtask. Each task implements one bounded piece and has a verification subtask with suffix `-V`.

## DM-01 — Core RAG pipeline

### DM-01.01 — Extraction, persistent indexing and grounded CLI

#### DM-01.01.01 — Extract and normalize supported documents

- Objective and description: Normalized segments with page or line locators.
- Priority and assigned agent: P0, A2.
- Dependencies: verified planning checkpoint.
- Expected input: PDF, TXT and Markdown fixtures.
- Expected output: Normalized segments with page or line locators.
- Affected files or modules: `src/documind/`.
- Implementation requirements: Use pypdf and UTF-8 readers with typed invalid-input errors.
- Acceptance criteria: Three formats retain source boundaries and empty content is rejected.
- Required tests (DM-01.01.01-V): Valid, malformed and empty fixture tests.
- Completion evidence: 8 ingestion tests passed, including all supported formats, locators and invalid input.
- GitHub checkpoint: Pending DM-01 verification.
- Current status: DONE.

#### DM-01.01.02 — Chunk and index documents

- Objective and description: Stable chunks and persistent ChromaDB collection.
- Priority and assigned agent: P0, A2.
- Dependencies: DM-01.01.01.
- Expected input: Normalized segments and embedding configuration.
- Expected output: Stable chunks and persistent ChromaDB collection.
- Affected files or modules: `src/documind/`.
- Implementation requirements: Use overlap, stable IDs, metadata and consistent embedding model.
- Acceptance criteria: Reopen the index and verify duplicate ingestion is idempotent.
- Required tests (DM-01.01.02-V): Chunk boundary and persistence integration tests.
- Completion evidence: Chunk boundary, stable ID, duplicate ingestion and persistence tests passed.
- GitHub checkpoint: Pending DM-01 verification.
- Current status: DONE.

#### DM-01.01.03 — Generate grounded CLI answers

- Objective and description: Answer and validated source citations.
- Priority and assigned agent: P0, A2.
- Dependencies: DM-01.01.02.
- Expected input: Question and persisted evidence.
- Expected output: Answer and validated source citations.
- Affected files or modules: `src/documind/`.
- Implementation requirements: Use dense search, local LLM prompt and CLI subcommands.
- Acceptance criteria: Known question returns the expected source locator with the actual provider.
- Required tests (DM-01.01.03-V): CLI smoke and invalid citation tests.
- Completion evidence: Local model returned a validated citation in the end-to-end CLI smoke.
- GitHub checkpoint: Pending DM-01 verification.
- Current status: DONE.

## DM-02 — Advanced retrieval

### DM-02.01 — Hybrid search and reranking

#### DM-02.01.01 — Build sparse and hybrid ranking

- Objective and description: Dense, BM25 and fused rankings.
- Priority and assigned agent: P1, A3.
- Dependencies: DM-01.
- Expected input: Stored chunks and query.
- Expected output: Dense, BM25 and fused rankings.
- Affected files or modules: `src/documind/retrieval.py`.
- Implementation requirements: Fuse candidate ordinal ranks and deduplicate IDs.
- Acceptance criteria: Exact-term and semantic cases retrieve expected evidence.
- Required tests (DM-02.01.01-V): Ranking and duplicate candidate tests.
- Completion evidence: Ranking and unique candidate tests passed. Exact VPN identifier led BM25 and fused results.
- GitHub checkpoint: Pending DM-02 verification.
- Current status: DONE.

#### DM-02.01.02 — Rerank and benchmark variants

- Objective and description: Measured retrieval comparison and abstention behavior.
- Priority and assigned agent: P1, A3.
- Dependencies: DM-02.01.01.
- Expected input: Rankings and labeled queries.
- Expected output: Measured retrieval comparison and abstention behavior.
- Affected files or modules: `src/documind/retrieval.py`.
- Implementation requirements: Rerank fused candidates, compare chunk settings and gate unsupported answers.
- Acceptance criteria: Same held-out cases compare retrieval methods and unsupported queries abstain.
- Required tests (DM-02.01.02-V): Labeled benchmark and unsupported-query integration tests.
- Completion evidence: 16 passing tests and measured retrieval/chunk comparison. See DM-02_REPORT.md.
- GitHub checkpoint: Pending DM-02 verification.
- Current status: DONE.

## DM-03 — Application integration

### DM-03.01 — Validated API and UI

#### DM-03.01.01 — Expose FastAPI upload and query

- Objective and description: Validation errors, indexed documents and answers.
- Priority and assigned agent: P1, A4.
- Dependencies: DM-02.
- Expected input: Document files and JSON questions.
- Expected output: Validation errors, indexed documents and answers.
- Affected files or modules: `src/documind/api.py; frontend/`.
- Implementation requirements: Implement the documented API contracts and upload limits.
- Acceptance criteria: Success, validation and provider error responses match schemas.
- Required tests (DM-03.01.01-V): FastAPI integration tests.
- Completion evidence: API contract suite passed with typed success and validation responses, capped upload and provider timeout coverage.
- GitHub checkpoint: Pending DM-03 verification.
- Current status: DONE.

#### DM-03.01.02 — Integrate Streamlit

- Objective and description: Upload and query UI with citations.
- Priority and assigned agent: P1, A5.
- Dependencies: DM-03.01.01.
- Expected input: API URL and user inputs.
- Expected output: Upload and query UI with citations.
- Affected files or modules: `src/documind/api.py; frontend/`.
- Implementation requirements: Invoke API and show progress, successful responses and errors.
- Acceptance criteria: Complete the demo through the browser using the HTTP API.
- Required tests (DM-03.01.02-V): Manual scenario and API smoke test.
- Completion evidence: Real Chrome and Streamlit AppTest successfully uploaded a document and rendered a cited answer and abstention. See DM-03_REPORT.md.
- GitHub checkpoint: Pending DM-03 verification.
- Current status: DONE.

## DM-04 — Evaluation and reliability

### DM-04.01 — Reproducible quality and latency evaluation

#### DM-04.01.01 — Measure retrieval and generation

- Objective and description: Metrics and comparison report.
- Priority and assigned agent: P1, A6.
- Dependencies: DM-03.
- Expected input: Labeled corpus cases and model configuration.
- Expected output: Metrics and comparison report.
- Affected files or modules: `evaluation/; tests/`.
- Implementation requirements: Compute Recall@K, Precision@K, MRR and latency with a faithfulness and relevance rubric.
- Acceptance criteria: Re-run evaluation from a clean setup and obtain auditable metrics.
- Required tests (DM-04.01.01-V): Metric formula unit tests and baseline versus hybrid benchmark.
- Completion evidence: Recorded dense and reranked results on 8 labeled and 4 unsupported cases, including ranking, grounding, answer relevance, abstention and latency.
- GitHub checkpoint: Pending DM-04 verification.
- Current status: DONE.

#### DM-04.01.02 — Run regression suite

- Objective and description: Recorded unit and integration results.
- Priority and assigned agent: P1, A6.
- Dependencies: DM-04.01.01.
- Expected input: Working application and case fixtures.
- Expected output: Recorded unit and integration results.
- Affected files or modules: `evaluation/; tests/`.
- Implementation requirements: Cover retrieval, API, citations, abstention and provider failures.
- Acceptance criteria: Full suite passes and failures are visible in output.
- Required tests (DM-04.01.02-V): Regression and actual provider smoke.
- Completion evidence: 40 full regression tests passed. See DM-04_REPORT.md for the real local provider run.
- GitHub checkpoint: Pending DM-04 verification.
- Current status: DONE.

## DM-05 — Production readiness

### DM-05.01 — Reproducible deployment and demo

#### DM-05.01.01 — Package and verify deployment

- Objective and description: Docker, environment and passing CI.
- Priority and assigned agent: P2, A7.
- Dependencies: DM-04.
- Expected input: Verified DM-04 application.
- Expected output: Docker, environment and passing CI.
- Affected files or modules: `Dockerfile; compose.yaml; .github/workflows/; README.md`.
- Implementation requirements: Pin dependencies, persist index data and run tests in CI.
- Acceptance criteria: Build and start containers and exercise the documented demo.
- Required tests (DM-05.01.01-V): Clean build, CI and container smoke.
- Completion evidence: See [deployment verification](GEMINI_RELEASE.md) and the [successful hosted run](https://github.com/Mithileshan/DocuMind/actions/runs/46091172938).
- GitHub checkpoint: Deployment checkpoint d3526ea.
- Current status: DONE.

#### DM-05.01.02 — Document verified behavior

- Objective and description: Current README and interview notes.
- Priority and assigned agent: P2, A7.
- Dependencies: DM-05.01.01.
- Expected input: Deployment and test evidence.
- Expected output: Current README and interview notes.
- Affected files or modules: `Dockerfile; compose.yaml; .github/workflows/; README.md`.
- Implementation requirements: Record actual commands, algorithms, alternatives and failures.
- Acceptance criteria: A reviewer can reproduce the demo using documented steps.
- Required tests (DM-05.01.02-V): Documentation walkthrough and final remote verification.
- Completion evidence: See [deployment verification](GEMINI_RELEASE.md) and the [successful hosted run](https://github.com/Mithileshan/DocuMind/actions/runs/46091172938).
- GitHub checkpoint: Deployment checkpoint d3526ea.
- Current status: DONE.

## Development roles

Role ownership for planned work. These assignments describe responsibilities for future implementation and review.

| Role | Responsibilities and milestones |
|---|---|
| A0 Project Manager | Own dependencies, assign work, verify epic gates and maintain trackers. |
| A1 System Architect | Own contracts, ADRs, storage and component boundaries. |
| A2 Core Engineer | DM-01 extraction, chunking, storage, CLI and working vertical slice. |
| A3 AI/ML Engineer | DM-02 dense and sparse ranking, reranker and experiments. |
| A4 Backend Engineer | DM-03 FastAPI endpoints, provider wiring and typed errors. |
| A5 Frontend Engineer | DM-03 Streamlit upload, query and citation flows. |
| A6 QA Engineer | Epic smoke tests, DM-04 benchmark and regression tests. |
| A7 DevOps Engineer | DM-05 environment, Docker, CI and demonstration verification. |
| A8 Reviewer and Documentation Engineer | Independent checkpoint review, evidence and technical interview notes. |

A0 schedules one dependency-ready task at a time. A8 reviews the resulting changes and A6 reviews test evidence before an epic checkpoint.

## Milestone roadmap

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
