# Contributing

Ideas and bug reports are welcome: please open an issue first, so we can agree before you spend time on it.

Before you open a pull request, run in the main folder:

```bash
uv sync --all-extras && make lint typecheck test audit
```

and in the `web` folder:

```bash
pnpm install && pnpm lint && pnpm typecheck && pnpm test && pnpm build && pnpm test:e2e
```

- Calculations belong in code with a test, never in a prompt.
- After a change to the checks or sample data, run `uv run python scripts/record_offline.py`. It renews the recorded runs for the offline demo.
- User-facing text for errors is in the two `messages/en.json` files.
- Never use real team data or real keys, also not in tests.
