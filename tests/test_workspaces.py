from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from documind.workspaces import routes


class Backend:
    settings = SimpleNamespace(max_upload_bytes=64)

    def __init__(self):
        self.data = {}

    def index_revision(self, data, filename, revision):
        if not data:
            raise ValueError()
        self.data[revision] = data.decode()
        return 1

    def query(self, question, top_k, mode, *, revisions):
        return [self.data[key] for key in revisions]


@pytest.fixture
def client(tmp_path):
    app = FastAPI()
    app.include_router(routes(tmp_path, "test", Backend()))
    with TestClient(app) as http:
        yield http


def create(client):
    response = client.post("/workspaces?name=HR", headers={"Authorization": "Bearer test"}).json()
    return "/workspaces/" + response["workspace"], {"Authorization": "Bearer " + response["token"]}


def upload(client, path, headers, data, **extra):
    return client.post(path + "/documents", headers=headers, content=data, params={
        "filename": "guide.txt", "department": "HR", "document_type": "policy", **extra})


def test_isolation_and_versions(client):
    a, first = create(client)
    b, second = create(client)
    assert client.post("/workspaces?name=X").status_code == 403
    assert client.get(a + "/documents", headers=second).status_code == 403
    doc = upload(client, a, first, b"old").json()["document_id"]
    assert upload(client, b, second, b"old").status_code == 200
    assert upload(client, b, second, b"new", document_id=doc).status_code == 404

    def search(path=a, headers=first, **filters):
        return client.post(path + "/query", headers=headers,
                           json={"question": "policy?", **filters}).json()

    assert upload(client, a, first, b"", document_id=doc).status_code == 422
    assert search() == ["old"]
    assert upload(client, a, first, b"new", document_id=doc).json()["version"] == 3
    assert search(version=1) == search(department="Sales") == search(document_type="memo") == []
    assert search(version=3) == ["new"]
    assert client.delete(a + "/documents/" + doc, headers=first).status_code == 200
    assert search() == []
    assert search(b, second) == ["old"]
    rows = client.get(a + "/documents", headers=first).json()
    assert [row["status"] for row in rows] == ["deleted", "failed", "superseded"]


def test_duplicate_race(client):
    path, headers = create(client)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: upload(client, path, headers, b"same").status_code, range(2)))
    assert sorted(results) == [200, 409]
    assert upload(client, path, headers, b"x"*65).status_code == 413


def test_secure_mode(tmp_path, monkeypatch):
    from documind.api import create_app
    from documind.service import DocuMindService, Settings

    monkeypatch.setenv("DOCUMIND_ADMIN_TOKEN", "a" * 32)
    monkeypatch.setenv("DOCUMIND_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(DocuMindService, "health", lambda self: None)
    with TestClient(create_app(DocuMindService(Settings.from_environment()))) as http:
        assert http.get("/health").status_code == 200
        for path in ("/documents", "/query"):
            assert http.post(path).status_code == 404
        assert http.post("/workspaces?name=Finance", headers={
            "Authorization": "Bearer " + "a" * 32}).status_code == 200
