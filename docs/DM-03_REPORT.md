# DM-03 engineering report

## Verified behavior

DocuMind exposes a local FastAPI API with readiness, multipart document upload, and typed JSON query endpoints. Streamlit sends uploads and questions to the API, shows in-progress and error states, and renders evidence with source filenames and locators. The CLI and API share configuration, ingestion, retrieval, generation and citation validation.

## Verification

- The full suite passed 36 tests on Python 3.10 with FastAPI 0.162.5, Starlette 1.7.0, and Streamlit 1.65.0. API tests cover typed errors, upload caps, malformed JSON and multipart data, an empty index, a simulated model timeout, and a cited answer.
- The installed Chrome browser uploaded a synthetic text policy through the actual Streamlit form. The application indexed one passage through the running API, answered “Full-time employees receive 22 days of vacation per year.” using the local model, and displayed `dm03-policy.txt` line 1. The same browser displayed an insufficient-evidence response for an unrelated question.
- Streamlit's AppTest exercised the same supported and unsupported flows against live FastAPI, MiniLM and llama.cpp. These are smoke checks on a synthetic document, and the exhaustive evaluation belongs to DM-04.

## Design and failure behavior

The service lazily opens one persistent Chroma index and serializes writes within the API process. The browser sends file bytes via Streamlit, FastAPI validates the multipart shape and size, and a worker thread performs extraction and indexing. The bounded stream stops malformed or oversized uploads before indexing. The query endpoint separates insufficient evidence from provider errors and omits internal paths and exception details from service errors.

The readiness endpoint checks ChromaDB. Model inference is checked when a query has evidence to send. The implementation expects a trusted local user and a single API writer process. Public or multi-tenant deployment requires authentication, request quotas and user-scoped storage.

## Interview prompts

- Why share a service with the CLI instead of embedding retrieval logic in HTTP handlers?
- Why apply a cap to the multipart stream and to the decoded file?
- When should a query produce an abstention response or a service error?
- What architecture changes would support several simultaneous API writers?
