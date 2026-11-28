"""Verify health, document upload, cited answers and abstention over HTTP."""
from argparse import ArgumentParser
import json
from urllib.request import Request, urlopen
from uuid import uuid4


FILENAME = "demo-leave-policy.txt"
POLICY = "Full-time employees receive 22 days of vacation per year."
QUESTION = "How many days of vacation do full-time employees receive per year?"


def request(url: str, data: bytes | None = None, content_type: str = "application/json") -> bytes:
    headers = {"Content-Type": content_type} if data is not None else {}
    with urlopen(Request(url, data=data, headers=headers), timeout=120) as response:
        return response.read()


def upload(api_url: str) -> dict:
    boundary = uuid4().hex
    payload = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{FILENAME}"\r\n'
        f"Content-Type: text/plain\r\n\r\n{POLICY}\r\n--{boundary}--\r\n"
    ).encode()
    return json.loads(request(api_url + "/documents", payload, f"multipart/form-data; boundary={boundary}"))


def query(api_url: str, question: str) -> dict:
    return json.loads(request(api_url + "/query", json.dumps({"question": question}).encode()))


def require(condition: bool, description: str) -> None:
    if not condition:
        raise SystemExit(f"Smoke test failed. {description}")


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--ui-url", help="Streamlit origin to health-check.")
    parser.add_argument("--query-only", action="store_true", help="Verify a previous upload after a restart.")
    settings = parser.parse_args()

    api_url = settings.api_url.rstrip("/")
    require(json.loads(request(api_url + "/health"))["status"] == "ok", "API is not ready.")
    if settings.ui_url:
        health = request(settings.ui_url.rstrip("/") + "/_stcore/health")
        require(health.strip() == b"ok", "Streamlit is not ready.")
    if not settings.query_only:
        document = upload(api_url)
        require(document["filename"] == FILENAME and document["chunk_count"] == 1, "Unexpected upload response.")
        print(f"Indexed {FILENAME}.")

    answer = query(api_url, QUESTION)
    require(answer["status"] == "answered" and "22 days" in answer["answer"], "Expected the 22-day answer.")
    require(any(
        citation["filename"] == FILENAME and citation.get("line_start") == 1
        for citation in answer["citations"]
    ), "Expected a citation to line 1 of the uploaded policy.")
    print(f"Answer: {answer['answer']} ({FILENAME}, line 1)")
    unsupported = query(api_url, "Where is the nearest supernova?")
    require(
        unsupported["status"] == "insufficient_evidence" and not unsupported["citations"],
        "Expected an evidence abstention.",
    )
    print("Unsupported question correctly abstained.")


if __name__ == "__main__":
    main()
