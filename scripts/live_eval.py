"""Live evaluation: run the agent against one real provider on every preset.

Reads EVAL_PROVIDER (anthropic | openai | gemini | groq | ollama) and the matching *_API_KEY.
Ollama needs no key. Choose another model with SCRUM_AGENT_MODEL_<PROVIDER>.
For each preset it reports whether the critic accepted the draft, how many planted risks the
brief cites, and latency. Exits non-zero if any run fails, so a bad run never looks green.
Keys are never printed.
"""

import json
import os
import statistics
import sys
import time
from pathlib import Path

from scrum_agent.errors import AgentError
from scrum_agent.llm.live import LiveLLM
from scrum_agent.runner import start_run
from scrum_agent.schemas import Board

ROOT = Path(__file__).resolve().parents[1]
KEY_ENV = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
}
PRESETS = ["nexus-bank", "apex-fintech", "aero-logistics", "healthy-sprint"]


def main() -> int:
    provider = os.environ.get("EVAL_PROVIDER", "anthropic").lower()
    if provider not in {*KEY_ENV, "ollama"}:
        print(f"Unknown EVAL_PROVIDER: {provider}")
        return 2
    api_key = "" if provider == "ollama" else os.environ.get(KEY_ENV[provider], "")
    if not api_key and provider != "ollama":
        print(f"Not run: {KEY_ENV[provider]} is not set.")
        return 2

    passed, latencies = 0, []
    for pid in PRESETS:
        data = json.loads((ROOT / "presets" / f"{pid}.json").read_text(encoding="utf-8"))
        board = Board.model_validate(data)
        llm = LiveLLM(api_key=api_key, provider=provider)
        t0 = time.perf_counter()
        try:
            state = start_run(board, llm, max_iterations=3, run_id=f"live-eval-{pid}")
            ok = state.status == "awaiting_approval"
            refs = {
                r
                for it in (state.draft_brief.items if state.draft_brief else [])
                for r in it.item_refs
            }
            planted = data.get("planted_risks", [])
            cited = sum(1 for r in planted if set(r.get("item_ids", [])) <= refs)
            items = state.draft_brief.items if state.draft_brief else []
            high = sum(1 for it in items if it.urgency == "high")
            retried = sum(1 for t in state.trace if t.node == "critic") > 1
            detail = (
                f"status={state.status} planted_risks_cited={cited}/{len(planted)} "
                f"items={len(items)} high={high} retried={retried} not_covered={len(state.missing_findings)}"
            )
            if os.environ.get("EVAL_SHOW"):
                print(json.dumps(state.model_dump(include={"trace", "draft_brief"}), indent=1))
        except AgentError as err:
            ok, detail = False, f"error={err.code} {err.params}"
        latencies.append(time.perf_counter() - t0)
        passed += ok
        print(f"{pid:<15} {'PASS' if ok else 'FAIL'} {detail} model={llm.last_model_id}")

    print(f"Provider: {provider} | runs passed: {passed}/{len(PRESETS)}")
    print(f"Median latency: {statistics.median(latencies):.2f} s")
    return 0 if passed == len(PRESETS) else 1


if __name__ == "__main__":
    sys.exit(main())
