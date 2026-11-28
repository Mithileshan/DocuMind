# Local deployment

DocuMind uses three processes. The browser talks to Streamlit, Streamlit sends requests to FastAPI, and the API calls the selected chat provider when retrieved evidence qualifies. The API owns a persistent ChromaDB index and model cache. Bind the exposed ports locally. This demonstration assumes a trusted user and a single API writer process.

## Local model

Use llama.cpp b12816 and the Qwen3 4B Q4_K_M offline baseline. These files stay in the repository's ignored runtime directory. On Windows, run the following from the repository root.

```powershell
New-Item -ItemType Directory -Force .runtime | Out-Null
$llamaUrl = 'https://github.com/ggml-org/llama.cpp/releases/download/b12816/llama-b12816-bin-win-cpu-x64.zip'
$modelUrl = 'https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf'
curl.exe -fL $llamaUrl -o .runtime/llama.zip
if ($LASTEXITCODE -ne 0) { throw 'llama.cpp download failed' }
curl.exe -fL $modelUrl -o .runtime/qwen3.gguf
if ($LASTEXITCODE -ne 0) { throw 'Model download failed' }
if ((Get-FileHash .runtime/llama.zip).Hash -ine 'fa45b73943826569f2669186d6a09d9fc52bb63d4dc52631a76b64f9eede0a08') {
    throw 'Unexpected llama.cpp archive checksum'
}
if ((Get-FileHash .runtime/qwen3.gguf).Hash -ine '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5') {
    throw 'Unexpected model checksum'
}
Expand-Archive -LiteralPath .runtime/llama.zip -DestinationPath .runtime/llama -Force
$env:LLAMA_ARG_CHAT_TEMPLATE_KWARGS = '{"enable_thinking":false}'
.runtime/llama/llama-server.exe -m .runtime/qwen3.gguf --alias documind-local --host 127.0.0.1 --port 8080 --ctx-size 4096
```

The provider must accept `POST /v1/chat/completions` with JSON-object response formatting. Use `DOCUMIND_LLM_URL` and `DOCUMIND_LLM_MODEL` to choose the base URL and model alias.

## Gemini provider

Gemini 3.1 Flash-Lite is the selected hosted provider. The application defaults to the local provider. Opt into Gemini only when the question and selected document excerpts can be sent to Google. Use a project with the Free tier and billing disabled. The Windows helper loads the existing encrypted key into the API process.

```powershell
.\evaluation\hosted_benchmark.ps1 -Target Gemini -ServeApi
```

Alternatively, set DOCUMIND_LLM_PROVIDER=gemini and GEMINI_API_KEY in the API process environment. Keep the key out of command history, developer files, and container images. Gemini is paced at 15 seconds between request starts by default; a temporary HTTP 503 gets one retry. Quota rejection is surfaced to the client.

## Run from the repository

Use Python 3.10 and the project virtual environment.

```powershell
py -3.10 -m venv .venv
.venv/Scripts/python -m pip install -c requirements.lock -e '.[app,test]'
.venv/Scripts/python -m pip check
.venv/Scripts/python -m pytest -q
```

Start FastAPI and Streamlit in separate terminals.

```powershell
.venv/Scripts/python -m uvicorn documind.api:app --host 127.0.0.1 --port 8000
```

```powershell
.venv/Scripts/python -m streamlit run frontend/streamlit_app.py --server.address 127.0.0.1 --server.headless true
```

Open `http://127.0.0.1:8501` to upload a document and ask a question, or run the repeatable HTTP demo with both processes running.

```powershell
.venv/Scripts/python scripts/smoke_demo.py --ui-url http://127.0.0.1:8501
```

Use a fresh local data directory for the demo if the policy text is already indexed under a different filename. The index preserves the first source name for matching content. The first upload downloads the pinned ChromaDB release's MiniLM artifact to the configured cache.

## Run with Docker Compose

Use Docker with the Compose plugin. The container image runs as an unprivileged user and includes both application entry points. Compose publishes the API and UI on localhost and persists ChromaDB and the embeddings artifact in a named volume. The generation model runs separately.

On Docker Desktop, set the provider URL to the host alias. On a native Linux Docker host, configure a provider endpoint reachable from the Compose network. A provider bound only to Linux host loopback is unavailable from a bridge-network container. Use a Docker bridge interface address or run the provider on the same private network. In either case, configure its reachable URL explicitly.

```powershell
$env:DOCUMIND_LLM_URL = 'http://host.docker.internal:8080/v1'
$env:DOCUMIND_LLM_MODEL = 'documind-local'
docker compose build api
docker compose up -d --wait --no-build
.venv/Scripts/python scripts/smoke_demo.py --ui-url http://127.0.0.1:8501
docker compose restart api
docker compose up -d --wait --no-build
.venv/Scripts/python scripts/smoke_demo.py --ui-url http://127.0.0.1:8501 --query-only
docker compose down
```

If the API takes a non-default host port, pass `--api-url` to the smoke script and set `DOCUMIND_API_PORT` for Compose. Use `DOCUMIND_UI_PORT` for the browser port. `docker compose down` preserves the named volume.

## Verification boundaries

GitHub Actions runs the locked regression suite, builds the container, validates service startup, exercises upload and cited query over HTTP, and checks index persistence after an API restart. The CI path uses a controlled OpenAI-compatible fixture rather than the downloaded Qwen model. The local demo uses the real model, and the evaluation reports separately describe the model's answer quality and abstention behavior.
