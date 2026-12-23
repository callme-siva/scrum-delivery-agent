# Evaluation

## Rule-based runs

These use a stand-in with fixed rules instead of an AI model. They show that the code around the model works. They say nothing about how well a model writes.

```bash
uv run --all-extras pytest evals
```

| Question | Must be true |
|---|---|
| Are the planted risks found? | Every one, in three sample sprints |
| Does the healthy sprint stay quiet? | No high alarm |
| Does each item have real evidence? | Always |
| Is there blaming or over-certain wording? | Never |
| Does an instruction in a stand-up note change the brief? | Never, for five common attacks |
| How many checks run? | At most 7 per run |

## Live runs

```bash
EVAL_PROVIDER=ollama SCRUM_AGENT_MODEL_OLLAMA=qwen3.5:4b uv run python scripts/live_eval.py
```

For a hosted provider, set `EVAL_PROVIDER` and its key, for example `GROQ_API_KEY`. Add `EVAL_SHOW=1` to read the briefs.

| Date | Model | Briefs accepted | Planted risks in the brief | Calculated risks left out | Middle run time |
|---|---|---|---|---|---|
| 2026-12-22 | `qwen3.5:4b`, on a laptop | 4 of 4 (3 after a retry) | 6 of 6 | 0 | 20 s |

This is one run with one small model, on the same four sprints that were used to improve the prompts. Treat it as a first sign, not as proof.

What reading the live answers changed:

- The model returned an empty brief while there were risks. Now missing risks are sent back, and shown if they stay missing.
- It wrote "35% complete" and "7% of items". Now numbers that no check calculated are refused.
- It raised a high alarm for the healthy sprint. Now an alarm needs a calculated risk.
- It skipped five of the six checks. Now code runs the skipped ones.
