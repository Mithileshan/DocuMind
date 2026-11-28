import io
import json
from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from documind.generation import GeminiChat, ProviderError
from documind.service import DocuMindService, Settings


MESSAGES = [
    {"role": "system", "content": "Find an exact quote."},
    {"role": "user", "content": "Synthetic evidence."},
]
PAYLOAD = {"candidates": [{"content": {"parts": [
    {"text": "reasoning", "thought": True}, {"text": '{"source":0,"quote":""}'},
]}}]}


def make_chat():
    return GeminiChat("mock-key", "gemini-3.1-flash-lite", 3)


def test_gemini_uses_fixed_endpoint_and_omits_thought_from_returned_content():
    response = io.BytesIO(json.dumps(PAYLOAD).encode())
    with patch("documind.generation.urlopen", return_value=response) as send:
        assert make_chat()(MESSAGES) == '{"source":0,"quote":""}'
    request = send.call_args.args[0]
    assert request.full_url == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent"
    assert request.get_header("X-goog-api-key") == "mock-key"
    assert "mock-key" not in request.data.decode()
    payload = json.loads(request.data)
    assert payload["contents"][0]["parts"][0]["text"] == "Synthetic evidence."
    assert payload["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "MINIMAL"}


@pytest.mark.parametrize("status,attempts", [(503, 2), (429, 1)])
def test_gemini_retries_only_temporary_unavailability(status, attempts):
    failure = HTTPError("https://example.invalid", status, "error", {}, None)
    with patch("documind.generation.urlopen", side_effect=failure) as send:
        with patch("documind.generation.sleep"):
            with pytest.raises(ProviderError, match=f"HTTP {status}"):
                make_chat()(MESSAGES)
    assert send.call_count == attempts


def test_gemini_requires_key_and_is_opt_in(monkeypatch):
    monkeypatch.delenv("DOCUMIND_LLM_PROVIDER", raising=False)
    monkeypatch.delenv("DOCUMIND_LLM_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert Settings.from_environment().llm_provider == "local"
    monkeypatch.setenv("DOCUMIND_LLM_PROVIDER", "gemini")
    settings = Settings.from_environment()
    assert settings.llm_model == "gemini-3.1-flash-lite"
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        DocuMindService(settings)


def test_hosted_selection_accepts_paraphrased_multi_source_evidence():
    from documind.chunking import Chunk
    from documind.generation import answer_with_gemini
    from documind.index import Hit

    hits = [
        Hit(Chunk("one", "a", "calendar.txt", 0, "The room opens at 08:30.", line_start=1, line_end=1), 0.7, 1),
        Hit(Chunk("two", "b", "access.pdf", 0, "Staff collect badges from the registrar.", page=2), 0.6, 2),
    ]
    response = {"quotes": [
        {"source": 1, "quote": "The room opens at 08:30."},
        {"source": 2, "quote": "Staff collect badges from the registrar."},
    ]}
    result = answer_with_gemini("When can I enter and who issues employee badges?", hits, lambda _: json.dumps(response))
    assert result["status"] == "answered"
    assert result["citations"][0]["line_start"] == 1
    assert result["citations"][1]["page"] == 2


@pytest.mark.parametrize("selection", [
    [],
    [{"source": 1, "quote": "The room closes at 20:00."}],
    [{"source": 7, "quote": "The room opens at 08:30."}],
])
def test_hosted_selection_abstains_on_missing_or_unverified_quotes(selection):
    from documind.chunking import Chunk
    from documind.generation import answer_with_gemini
    from documind.index import Hit

    hits = [Hit(Chunk("one", "a", "calendar.txt", 0, "The room opens at 08:30.", line_start=1, line_end=1), 0.7, 1)]
    result = answer_with_gemini("When does the room close?", hits, lambda _: json.dumps({"quotes": selection}))
    assert result["status"] == "insufficient_evidence"
    assert result["citations"] == []
