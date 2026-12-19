# Progress tracker

| Field | Status |
|---|---|
| Project status | Phase 1 complete for portfolio use |
| Delivery | PDF, TXT and Markdown ingestion; persistent ChromaDB; hybrid retrieval and reranking; CLI, FastAPI and Streamlit; opt-in Gemini and offline Qwen |
| Primary quality | 27/28 correct answers, 27/28 correct citations, 22/22 unsupported abstentions on the live quality regression |
| Conflict handling | 8/8 independently authored focused examples and 3/3 live cited clarifications on the original unresolved cases. Deterministic replay preserved the primary scores. |
| Regression suite | 74 tests passed |
| Deployment | Locked dependencies, Docker runtime and index restart persistence verified in [GitHub Actions run 46091172938](https://github.com/Mithileshan/DocuMind/actions/runs/46091172938) |
| Known limitations | Authority must be established by available scope, metadata or retrieved text. Complex conflicts and policies absent from retrieval can still require human review. |
| Next project | TicketTriage. Start with TT-01.01 source audit and pinning. |

See the [release report](GEMINI_RELEASE.md), [evaluation](../evaluation/RELIABILITY.md), and [deployment guide](DEPLOYMENT.md).
Workspace checkpoint: 48 tests passed with the local Python 3.10 installation. Excluded test_ingestion.py, test_api.py and index_persists. Workspace HTTP tests use a substitute index. Independent review flagged soft deletion and serialized writes. Live Chroma, UI and Docker validation remain pending.

### Workspace benchmark follow-up

Independent review found no blocking issue in the shared evaluation rubric. A clean Python 3.10 environment passed all 77 tests and pip check. The local cached MiniLM model enabled Chroma ingestion, HTTP revision lifecycle checks, and a Chromium upload and query with a citation. Qwen3 4B returned six relevant answers out of eight and four correct unsupported abstentions in each baseline and authenticated retrieval mode. See the [workspace results](../README.md#workspace-verification-on-windows) for the two missed questions.
