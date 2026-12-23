"""Unit tests for LiveLLM adapter with mocked HTTP calls."""

import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from scrum_agent.errors import AgentError
from scrum_agent.llm.live import LiveLLM


def test_missing_key_raises_error() -> None:
    adapter = LiveLLM(api_key="", provider="groq")
    with pytest.raises(AgentError) as exc:
        adapter.complete("analyst", {})
    assert exc.value.code == "error.key_missing"


def test_ollama_non_local_raises_error() -> None:
    adapter = LiveLLM(
        api_key="none", provider="ollama", base_url="http://remote.host:11434/api/generate"
    )
    with pytest.raises(AgentError) as exc:
        adapter.complete("analyst", {})
    assert exc.value.code == "error.ollama_local_only"


@patch("httpx.Client.post")
def test_key_invalid_maps_to_error(mock_post: MagicMock) -> None:
    mock_post.return_value = httpx.Response(401, json={"error": "Invalid API Key"})
    adapter = LiveLLM(api_key="bad-key", provider="openai")
    with pytest.raises(AgentError) as exc:
        adapter.complete("analyst", {})
    assert exc.value.code == "error.key_invalid"
    assert exc.value.params["provider"] == "openai"


@patch("httpx.Client.post")
def test_timeout_maps_to_error(mock_post: MagicMock) -> None:
    mock_post.side_effect = httpx.TimeoutException("Read timed out")
    adapter = LiveLLM(api_key="valid-key", provider="groq", timeout=10.0)
    with pytest.raises(AgentError) as exc:
        adapter.complete("analyst", {})
    assert exc.value.code == "error.provider_timeout"
    assert exc.value.params["provider"] == "groq"
    assert exc.value.params["seconds"] == 10


@patch("httpx.Client.post")
def test_provider_unavailable_maps_to_error(mock_post: MagicMock) -> None:
    mock_post.return_value = httpx.Response(503, json={"error": "Service Unavailable"})
    adapter = LiveLLM(api_key="valid-key", provider="groq")
    with pytest.raises(AgentError) as exc:
        adapter.complete("analyst", {})
    assert exc.value.code == "error.provider_unavailable"


@patch("httpx.Client.post")
def test_successful_openai_completion(mock_post: MagicMock) -> None:
    expected_payload = {"items": [{"title": "NX-107 blocked"}]}
    mock_post.return_value = httpx.Response(
        200,
        json={
            "model": "gpt-6-luna",
            "choices": [{"message": {"content": json.dumps(expected_payload)}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 45, "total_tokens": 165},
        },
    )
    adapter = LiveLLM(api_key="valid-key", provider="openai")
    result = adapter.complete("analyst", {"board": {}})
    assert result == expected_payload
    assert adapter.last_token_usage["total_tokens"] == 165
    assert adapter.last_model_id == "gpt-6-luna"


@patch("httpx.Client.post")
def test_successful_anthropic_completion(mock_post: MagicMock) -> None:
    expected_payload = {"items": [{"title": "NX-107 blocked"}]}
    mock_post.return_value = httpx.Response(
        200,
        json={
            "model": "claude-haiku-5-5",
            "content": [
                {"type": "thinking", "thinking": "", "signature": "s"},
                {"type": "text", "text": json.dumps(expected_payload)},
            ],
            "usage": {"input_tokens": 100, "output_tokens": 50},
        },
    )
    adapter = LiveLLM(api_key="valid-key", provider="anthropic")
    result = adapter.complete("analyst", {"board": {}})
    assert result == expected_payload
    assert adapter.last_token_usage["total_tokens"] == 150
    assert "temperature" not in mock_post.call_args.kwargs["json"]


@patch("httpx.Client.post")
def test_invalid_json_output_raises_error(mock_post: MagicMock) -> None:
    mock_post.return_value = httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": "Not JSON at all"}}],
            "usage": {},
        },
    )
    adapter = LiveLLM(api_key="valid-key", provider="groq")
    with pytest.raises(AgentError) as exc:
        adapter.complete("analyst", {})
    assert exc.value.code == "error.output_invalid"


@patch("httpx.Client.post")
def test_gemini_uses_openai_compatible_endpoint_with_bearer_key(mock_post: MagicMock) -> None:
    mock_post.return_value = httpx.Response(
        200, json={"model": "gemini-3.8-flash", "choices": [{"message": {"content": "{}"}}]}
    )
    LiveLLM(api_key="gem-key", provider="gemini").complete("analyst", {})
    url = mock_post.call_args.args[0]
    kwargs = mock_post.call_args.kwargs
    assert url.endswith("/v1beta/openai/chat/completions") and "gem-key" not in url
    assert kwargs["headers"]["Authorization"] == "Bearer gem-key"
    assert kwargs["json"]["model"] == "gemini-3.8-flash"


def test_ollama_lookalike_host_is_rejected() -> None:
    adapter = LiveLLM(api_key="", provider="ollama", base_url="http://localhost.evil.example/v1")
    with pytest.raises(AgentError) as exc:
        adapter.complete("analyst", {})
    assert exc.value.code == "error.ollama_local_only"


def test_unknown_provider_never_receives_the_key() -> None:
    with pytest.raises(AgentError) as exc:
        LiveLLM(api_key="k", provider="mystery").complete("analyst", {})
    assert exc.value.code == "error.provider_unavailable"


@pytest.mark.parametrize(
    "answer",
    [{"choices": []}, {"error": "odd"}, [], {"choices": [{"message": {"content": "[1, 2]"}}]}],
)
@patch("httpx.Client.post")
def test_unexpected_answers_become_a_clear_error(mock_post: MagicMock, answer: object) -> None:
    mock_post.return_value = httpx.Response(200, json=answer)
    with pytest.raises(AgentError) as exc:
        LiveLLM(api_key="k", provider="groq").complete("analyst", {})
    assert exc.value.code == "error.output_invalid"


@patch("httpx.Client.post")
def test_code_fence_is_accepted_and_model_can_be_chosen(
    mock_post: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SCRUM_AGENT_MODEL_OLLAMA", "qwen3.5:4b")
    mock_post.return_value = httpx.Response(
        200, json={"choices": [{"message": {"content": '```json\n{"items": []}\n```'}}]}
    )
    assert LiveLLM(api_key="", provider="ollama").complete("analyst", {}) == {"items": []}
    assert mock_post.call_args.kwargs["json"]["model"] == "qwen3.5:4b"
