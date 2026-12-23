# Models

The defaults are in one place: `PROVIDER_MODELS` in [`src/scrum_agent/llm/live.py`](../src/scrum_agent/llm/live.py).

| Provider | Default model | Tested live |
|---|---|---|
| Groq | `llama-3.3-70b-versatile` | No |
| OpenAI | `gpt-6-luna` | No |
| Anthropic | `claude-haiku-5-5` | No |
| Gemini | `gemini-3.8-flash` | No |
| Ollama, on your own computer | `llama3.2` | Not this default. `qwen3.5:4b` was tested |

Model names change often. To use another one, set it before you start the server:

```bash
SCRUM_AGENT_MODEL_OLLAMA=qwen3.5:4b uv run uvicorn scrum_agent.api:create_app --factory --port 8000
```

The same works for `SCRUM_AGENT_MODEL_GROQ`, `_OPENAI`, `_ANTHROPIC` and `_GEMINI`. Then run the live evaluation in [EVALUATION.md](EVALUATION.md).
