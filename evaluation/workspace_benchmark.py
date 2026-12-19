"""Run the held-out rubric through authenticated ingestion and query routes."""
from dataclasses import replace
import json
from pathlib import Path
import secrets
from tempfile import mkdtemp

from fastapi import FastAPI
from fastapi.testclient import TestClient

from documind.service import DocuMindService, Settings
from documind.workspaces import routes
from .end_to_end import evaluate, evaluate_index


def scoped_benchmark(fixtures, settings, root):
    service = DocuMindService(replace(settings, data_dir=root))
    app = FastAPI()
    admin = secrets.token_urlsafe(32)
    app.include_router(routes(root, admin, service))
    with TestClient(app) as client:
        auth = {"Authorization": "Bearer " + admin}
        space = client.post("/workspaces?name=benchmark", headers=auth).raise_for_status().json()
        url = "/workspaces/" + space["workspace"]
        client.headers.update({"Authorization": "Bearer " + space["token"]})
        for doc in fixtures["documents"]:
            client.post(url + "/documents", content=doc["text"].encode(),
                        params={"filename": doc["filename"], "department": "test",
                                "document_type": "policy"}).raise_for_status()
        rows = client.get(url + "/documents").raise_for_status().json()
        revisions = [row["revision"] for row in rows if row["status"] == "active"]
        if len(revisions) != len(fixtures["documents"]):
            raise RuntimeError("Incomplete benchmark ingestion")
        index = service.index.scoped(revisions)

        def query(question, top_k, mode):
            return client.post(url + "/query", json={
                "question": question, "top_k": top_k, "mode": mode,
            }).raise_for_status().json()

        return evaluate_index(fixtures, settings, 3, index, index.all_chunks(), query)


if __name__ == "__main__":
    settings = Settings.from_environment()
    fixtures = json.loads(Path(__file__).with_name("heldout_cases.json").read_text(encoding="utf-8"))
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    directory = Path(mkdtemp(prefix="comparison-", dir=settings.data_dir))
    for name, run in (("baseline", lambda: evaluate(fixtures, settings, directory, 3)),
                      ("workspace", lambda: scoped_benchmark(fixtures, settings, directory / "scoped"))):
        result = run()
        path = directory / (name + ".json")
        path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(path, flush=True)
