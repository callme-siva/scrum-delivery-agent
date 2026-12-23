# Scrum Delivery Agent

An AI assistant that prepares a Scrum Master's morning: what is at risk today, how do we know, and what should we ask the team?

[![CI](https://github.com/callme-siva/scrum-delivery-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/callme-siva/scrum-delivery-agent/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/Licence-MIT-blue.svg)](LICENSE)

![The page shows the sprint status, the steps the agent took, and a draft brief to approve, edit or reject](docs/images/ops-room.png)

## The problem

Before stand-up, a Scrum Master looks for the few things that need attention. A dashboard shows everything. A chatbot sounds sure of itself, but can invent numbers, forget a risk or blame a person.

This agent splits the work:

| Who | Does what |
|---|---|
| **Code** | Finds the risks: old, blocked and dependent items, work in progress, sprint pace, stand-up signals, changes since yesterday |
| **AI model** | Writes the brief and suggests one open question per risk |
| **Code again** | Refuses a draft that breaks a rule, and shows any risk the model left out |
| **You** | Approve, edit or reject each item. Nothing is final before that |

The agent only reads. It has no connection to Jira, Slack or GitHub.

## Try it

You need [Node.js 22 or newer](https://nodejs.org) and [pnpm 10](https://pnpm.io/installation).

```bash
git clone https://github.com/callme-siva/scrum-delivery-agent.git
cd scrum-delivery-agent/web
pnpm install
pnpm dev
```

Open http://localhost:3000. This is the **offline demo**: it replays recorded runs made with fixed rules, without AI, a key or a server.

1. Keep **Nexus Bank** and select **Run Analysis**.
2. Select an evidence label to see the calculated result behind an item.
3. Choose **Edit** and type "This is definitely the root cause". The edit is refused.
4. Switch to **Healthy sprint** and run again. A good sprint gives an empty brief.

## Use a live AI model

You also need [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python for you. Use two terminals.

Terminal 1, in the main folder:

```bash
uv sync
uv run uvicorn scrum_agent.api:create_app --factory --port 8000
```

Terminal 2, in the `web` folder:

```bash
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 pnpm dev
```

Select the key button at the top and choose a provider: Groq, OpenAI, Anthropic, Gemini, or [Ollama](https://ollama.com) on your own computer without a key. Your provider may charge you. To choose another model, see [docs/MODELS.md](docs/MODELS.md).

## How it works

```mermaid
flowchart LR
    B[Sprint board<br/>and stand-up notes] --> P[Planner<br/>AI]
    P --> T[Six checks<br/>code]
    T --> A[Analyst<br/>AI]
    A --> C{Critic<br/>code}
    C -->|refused: one retry| A
    C -->|accepted| H[You decide]
    H --> F[Final brief<br/>and record]
```

The critic refuses a draft that names an unknown ticket, has no evidence, uses a number no check calculated, raises an alarm the checks don't support, or uses blaming words. More in [docs/AGENT_DESIGN.md](docs/AGENT_DESIGN.md).

## What was tested

- **Rule-based runs:** every planted risk in the sample sprints is found, and the healthy sprint stays quiet. This tests the code around the AI, not an AI model.
- **One live model:** a small local one (`qwen3.5:4b`) on the four sample sprints. All four briefs passed the critic, some after one retry. Its writing was often vague. See [docs/EVALUATION.md](docs/EVALUATION.md).
- **Not tested:** the hosted providers, and real team data.

Run the tests yourself:

```bash
uv run --all-extras pytest tests evals
```

```bash
cd web && pnpm test && pnpm exec playwright install chromium && pnpm test:e2e
```

## Limits

- It works with four made-up sprints. There is no import from Jira or Azure DevOps yet.
- The rules catch digits, known words and common tricks. They can miss numbers written as words, or a new kind of trick. Read the brief before you use it.
- The server has no login. Keep it on your own computer.

The full list is in [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## More

[Agent design](docs/AGENT_DESIGN.md) · [Evaluation](docs/EVALUATION.md) · [AI risks and OWASP mapping](docs/AI-RISKS.md) · [Models](docs/MODELS.md) · [Deployment](docs/DEPLOYMENT.md) · [Decisions](docs/adr) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

## Licence

[MIT](LICENSE) © 2026 Sivakumar Periasamy. All companies, people and tickets in the samples are fictional.
