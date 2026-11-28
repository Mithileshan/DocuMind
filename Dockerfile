FROM python:3.10-slim-bookworm@sha256:5be5aaecb962a41567bc8041f1e9e3432cb085b037fe057f9a562630b2e4b370

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 documind \
    && useradd --uid 10001 --gid 10001 --create-home documind \
    && install -d -o documind -g documind /app/state

COPY pyproject.toml requirements.lock ./
COPY src/ ./src/
RUN python -m pip install --no-cache-dir --constraint requirements.lock ".[app]" \
    && python -m pip check
COPY frontend/ ./frontend/

USER documind
EXPOSE 8000 8501
CMD ["python", "-m", "uvicorn", "documind.api:app", "--host", "0.0.0.0", "--port", "8000"]
