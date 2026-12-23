"""Live LLM adapter supporting BYOK providers with token metering and error mapping."""

import json
import os
from typing import Any
from urllib.parse import urlparse

import httpx

from scrum_agent.errors import AgentError
from scrum_agent.prompts import answer_schema, system_prompt

# Gemini and Ollama are called through their OpenAI-compatible endpoints, so every provider
# except Anthropic shares one request/response shape.
PROVIDER_URLS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    "ollama": "http://localhost:11434/v1/chat/completions",
}
PROVIDER_MODELS = {
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-6-luna",
    "anthropic": "claude-haiku-5-5",
    "gemini": "gemini-3.8-flash",
    "ollama": "llama3.2",
}
# A model on your own computer can need minutes; a hosted one should not.
PROVIDER_TIMEOUT_S = {"ollama": 240.0}
DEFAULT_TIMEOUT_S = 60.0
OPENAI_COMPATIBLE = {"groq", "openai", "gemini", "ollama"}


class LiveLLM:
    """BYOK adapter that calls supported LLM APIs without persisting keys."""

    def __init__(
        self,
        api_key: str,
        provider: str = "groq",
        base_url: str | None = None,
        timeout: float | None = None,
        model: str | None = None,
    ) -> None:
        self.api_key = api_key
        self.provider = provider.lower()
        self.base_url = base_url or PROVIDER_URLS.get(self.provider, PROVIDER_URLS["groq"])
        self.timeout = timeout or PROVIDER_TIMEOUT_S.get(self.provider, DEFAULT_TIMEOUT_S)
        # For example SCRUM_AGENT_MODEL_OLLAMA=qwen3.5:4b
        self.model = (
            model
            or os.environ.get(f"SCRUM_AGENT_MODEL_{self.provider.upper()}")
            or PROVIDER_MODELS.get(self.provider, "")
        )
        self.last_token_usage: dict[str, int] = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
        self.last_model_id: str = "unknown"

    def complete(self, role: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Send completion request to provider and return validated JSON dictionary."""
        if self.provider not in PROVIDER_URLS:
            raise AgentError("error.provider_unavailable", params={"provider": self.provider})
        if not self.api_key and self.provider != "ollama":
            raise AgentError("error.key_missing")

        if self.provider == "ollama" and urlparse(self.base_url).hostname not in {
            "localhost",
            "127.0.0.1",
        }:
            raise AgentError("error.ollama_local_only")

        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.provider in {"groq", "openai", "gemini"}:
            headers["Authorization"] = f"Bearer {self.api_key}"
        elif self.provider == "anthropic":
            headers["x-api-key"] = self.api_key
            headers["anthropic-version"] = "2023-06-01"

        instructions = system_prompt(role)
        user_prompt = json.dumps(payload)

        # No temperature: current models from several providers reject it.
        body: dict[str, Any]
        if self.provider in OPENAI_COMPATIBLE:
            body = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": user_prompt},
                ],
                "response_format": {"type": "json_object"},
            }
            if self.provider == "ollama":
                body["reasoning_effort"] = "none"  # thinking is very slow on a laptop
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": role, "schema": answer_schema(role, payload)},
                }
        else:
            body = {
                "model": self.model,
                "max_tokens": 16000,  # thinking counts towards this limit
                "system": instructions,
                "messages": [{"role": "user", "content": user_prompt}],
            }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(self.base_url, json=body, headers=headers)
        except httpx.TimeoutException:
            raise AgentError(
                "error.provider_timeout",
                params={"provider": self.provider, "seconds": int(self.timeout)},
            ) from None
        except httpx.RequestError:
            raise AgentError(
                "error.provider_unavailable",
                params={"provider": self.provider},
            ) from None

        if resp.status_code in {401, 403}:
            raise AgentError("error.key_invalid", params={"provider": self.provider})
        if resp.status_code == 429:
            raise AgentError("error.rate_limited", params={"provider": self.provider})
        if resp.status_code >= 500:
            raise AgentError("error.provider_unavailable", params={"provider": self.provider})
        if resp.status_code != 200:
            raise AgentError(
                "error.output_invalid", params={"reason": f"Provider HTTP {resp.status_code}"}
            )

        try:
            data = resp.json()
            content = self._read_answer(data)
            parsed = json.loads(_strip_fence(content))
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise AgentError(
                "error.output_invalid", params={"reason": "The model did not answer in valid JSON"}
            ) from None
        if not isinstance(parsed, dict):
            raise AgentError(
                "error.output_invalid", params={"reason": "The model did not return a JSON object"}
            )
        return parsed

    def _read_answer(self, data: dict[str, Any]) -> str:
        """Record the model and token use, and return the answer text."""
        self.last_model_id = data.get("model", self.provider)
        usage = data.get("usage") or {}
        if self.provider in OPENAI_COMPATIBLE:
            used_in, used_out = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
            content = data["choices"][0]["message"]["content"]
        else:
            used_in, used_out = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
            # The first block can be a thinking block, so select by type.
            content = "".join(b["text"] for b in data["content"] if b.get("type") == "text")
        self.last_token_usage = {
            "prompt_tokens": used_in,
            "completion_tokens": used_out,
            "total_tokens": used_in + used_out,
        }
        return str(content)


def _strip_fence(text: str) -> str:
    """Remove a Markdown code fence that some models add around JSON."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    return text
