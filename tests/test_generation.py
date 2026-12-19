from documind.chunking import Chunk
from documind.generation import answer_question
from documind.index import Hit


def test_extracts_cited_answer():
    hit = Hit(Chunk("id", "document", "policy.txt", 0, "Staff get 20 days off.", line_start=2, line_end=2), 0.9, 1)
    result = answer_question("How much time off do staff get?", [hit], lambda _: '{"source":1,"quote":"20 days off"}')
    assert result == {
        "status": "answered",
        "answer": "20 days off",
        "citations": [{"chunk_id": "id", "filename": "policy.txt", "line_start": 2, "line_end": 2, "excerpt": "20 days off"}],
    }


def test_invalid_citations_and_quotes_abstain():
    hit = Hit(Chunk("id", "document", "policy.pdf", 0, "Staff get 20 days off.", page=1), 0.9, 1)
    for response in ['{"source":2,"quote":"20 days off"}', '{"source":1,"quote":"50 days"}', 'invalid']:
        result = answer_question("How many days?", [hit], lambda _: response)
        assert result["status"] == "insufficient_evidence"
        assert result["citations"] == []

def test_local_chat_protocols(monkeypatch):
    from io import BytesIO
    import json
    from documind import generation

    def serve(req, timeout):
        body = json.loads(req.data)
        message = {"message": {"content": "ok"}}
        if req.full_url.endswith("/api/chat"):
            assert body["think"] is False and body["format"] == "json" and not body["stream"]
            return BytesIO(json.dumps(message).encode())
        assert req.full_url.endswith("/v1/chat/completions") and "think" not in body
        return BytesIO(json.dumps({"choices": [message]}).encode())

    monkeypatch.setattr(generation, "urlopen", serve)
    for suffix in ("/api", "/v1"):
        assert generation.LocalChat("http://localhost" + suffix, "test")([]) == "ok"
