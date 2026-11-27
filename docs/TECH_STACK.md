# Technology stack

Verified through DM-03. Deployment dependency locking remains planned.

| Layer | Proposed choice | Trade-off |
|---|---|---|
| Runtime | Python 3.10+ in a repository-local virtual environment | Pin the tested interpreter in CI and containers. |
| PDF and text | pypdf, UTF-8 TXT and Markdown | Text PDFs are supported initially. Image-only documents need OCR outside the first milestone. |
| Embeddings | Chroma default all-MiniLM-L6-v2 embedding model | Model startup and inference consume local compute. Lock the model identity per collection. |
| Vector index | ChromaDB persistent client | Embedded storage simplifies the demo and favors one writer. |
| Orchestration | LangChain prompt and model adapters with explicit Python retrieval code | Keeps evidence and adapter boundaries visible in tests. |
| Generation | Local open-source instruct model through an OpenAI-compatible server such as llama.cpp | Qwen2.5-0.5B-Instruct GGUF is the first candidate. Verify citation fidelity and latency on the available CPU. |
| HTTP/UI | FastAPI and Streamlit | Allows independent API tests and a small user-facing demo. |

Use `DOCUMIND_DATA_DIR`, `DOCUMIND_MODEL_CACHE`, `DOCUMIND_LLM_MODEL`, `DOCUMIND_LLM_URL`, `DOCUMIND_API_URL`, `DOCUMIND_MAX_UPLOAD_BYTES` and `DOCUMIND_LLM_TIMEOUT_SECONDS`. See the example environment configuration. Keep actual secrets and generated files local.
