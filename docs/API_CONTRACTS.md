# API contracts

Planned HTTP interface for DM-03. Errors use JSON with a machine-readable `code` and human-readable `detail`.

| Method and path | Request | Success | Errors |
|---|---|---|---|
| GET `/health` | None | 200 with `status` | 503 for unavailable index |
| POST `/documents` | multipart `file` | 200 with `document_id`, `filename`, `chunk_count` | 413 size limit, 415 unsupported format, 422 invalid or empty text |
| POST `/query` | JSON `question` nonblank and `top_k` integer from 1 to 20, default 5 | 200 with answer status, answer, citations and timings | 422 invalid request, 503 unavailable generation provider |

An unsupported question returns a successful query with `insufficient_evidence` and an empty citation list. Responses contain source display names and locators. Internal paths stay server-side. The initial demonstration assumes a trusted local user and no public upload surface.
