from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from documind.api import create_app
from documind.index import Index
from documind.service import DocuMindService, Settings


def embed(texts):
    return [[1.0, 0.0] if "vacation" in text else [0.0, 1.0] for text in texts]


@pytest.fixture()
def service(tmp_path: Path):
    settings = Settings(tmp_path, tmp_path / "models", "http://127.0.0.1:1/v1", "test", 128, 0.1)
    index = Index(tmp_path / "index", embed, "test")
    return DocuMindService(settings, index=index)


@pytest.fixture()
def client(service):
    return TestClient(create_app(service))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_index_errors_are_typed(client, service, monkeypatch):
    def unavailable():
        raise OSError("cannot open /private/example/path")

    monkeypatch.setattr(service, "health", unavailable)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["code"] == "index_unavailable"
    assert "/private" not in response.text


def test_ingest_then_query_with_citation(client, service, monkeypatch):
    monkeypatch.setattr(service, "_chat", lambda _: '{"source":1,"quote":"22 vacation days"}')
    upload = client.post("/documents", files={"file": ("leave.txt", b"Staff receive 22 vacation days.")})
    assert upload.status_code == 200
    assert upload.json()["chunk_count"] == 1
    response = client.post("/query", json={"question": "How much vacation?", "mode": "hybrid"})
    assert response.status_code == 200
    record = response.json()
    assert record["status"] == "answered"
    assert record["answer"] == "22 vacation days"
    assert record["citations"][0]["filename"] == "leave.txt"
    assert record["citations"][0]["line_start"] == 1
    assert "page" not in record["citations"][0]
    assert set(record["timings_ms"]) == {"retrieval", "generation", "end_to_end"}


@pytest.mark.parametrize("data", [
    {}, {"question": "  "}, {"question": "q", "top_k": 0},
    {"question": "q", "top_k": "5"}, {"question": "q", "top_k": True},
    {"question": "q" * 2001}, {"question": "q", "mode": "other"},
])
def test_invalid_query_uses_error_contract(client, data):
    response = client.post("/query", json=data)
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"


def test_malformed_query_json_uses_error_contract(client):
    response = client.post("/query", content="{", headers={"content-type": "application/json"})
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"


@pytest.mark.parametrize("filename, data, status, code", [
    ("oversized.txt", b"x" * 129, 413, "document_too_large"),
    ("large-envelope.txt", b"x" * 70_000, 413, "document_too_large"),
    ("wrong.zip", b"archive", 415, "unsupported_format"),
    ("empty.md", b"", 422, "invalid_document"),
    ("broken.pdf", b"not a pdf", 422, "invalid_document"),
])
def test_upload_rejects_bad_files(client, filename, data, status, code):
    response = client.post("/documents", files={"file": (filename, data)})
    assert response.status_code == status
    assert response.json()["code"] == code


def test_upload_requires_one_file(client):
    response = client.post("/documents", files={"unexpected": ("sample.txt", b"contents")})
    assert response.status_code == 422
    response = client.post("/documents", files=[
        ("file", ("first.txt", b"contents 1")), ("file", ("second.txt", b"contents 2")),
    ])
    assert response.status_code == 422


def test_provider_timeout_is_service_error(client, monkeypatch):
    def timeout(*_args, **_kwargs):
        raise TimeoutError("timeout with internal information")

    monkeypatch.setattr("documind.generation.urlopen", timeout)
    client.post("/documents", files={"file": ("leave.txt", b"22 vacation days")})
    response = client.post("/query", json={"question": "How much vacation?"})
    assert response.status_code == 503
    assert response.json()["code"] == "provider_unavailable"
    assert "internal information" not in response.text


def test_empty_index_abstains_without_model(client):
    response = client.post("/query", json={"question": "How much vacation?"})
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_evidence"
    assert response.json()["citations"] == []


def test_malformed_multipart_uses_request_error(client):
    response = client.post(
        "/documents", content=b"--incorrect\r\n",
        headers={"content-type": "multipart/form-data; boundary=expected"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
