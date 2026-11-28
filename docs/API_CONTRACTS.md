# API contracts

Implemented and verified in DM-03. FastAPI publishes its OpenAPI schema at `/openapi.json` and interactive documentation at `/docs`. Errors use JSON with a machine-readable `code` and human-readable `detail`.

| Method and path | Request | Success | Errors |
|---|---|---|---|
| GET `/health` | None | 200 with `status: "ok"` | 503 for unavailable index |
| POST `/documents` | One multipart `file` field | 200 with `document_id`, `filename`, `chunk_count` | 413 size limit, 415 unsupported format, 422 invalid multipart or document, 503 unavailable index |
| POST `/query` | JSON `question` of 1 to 2,000 characters, optional integer `top_k` from 1 to 20, optional `mode` | 200 with answer status, answer, citations and timings | 422 invalid request, 503 unavailable index or generation provider |

Query defaults to `top_k: 5` and `mode: "reranked"`. Other modes are `dense`, `bm25`, and `hybrid`. The default file size cap is 10 MiB and `DOCUMIND_MAX_UPLOAD_BYTES` configures it. The multipart envelope permits up to 64 KiB in addition to this file cap.

An unsupported question returns `insufficient_evidence` and an empty citation list. Citations contain a source display name, an excerpt, and one-based page or line locators. They omit internal paths. The readiness endpoint checks index access. Model timeouts and connection failures return `provider_unavailable` when a query requires generation.

The Gemini query provider can also return clarification_required. The response includes a question asking the user to identify the governing policy and two or more verified passages showing the alternatives. Keep citations visible for this status. Missing evidence retains insufficient_evidence with no citations.
