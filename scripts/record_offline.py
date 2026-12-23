"""Script to record offline execution traces from FakeLLM into fixtures/recorded/ and web/public/recorded/."""

import json
from pathlib import Path

from scrum_agent.llm.fake import FakeLLM
from scrum_agent.runner import start_run
from scrum_agent.schemas import Board

ROOT = Path(__file__).resolve().parents[1]
PRESETS_DIR = ROOT / "presets"
RECORDED_DIR = ROOT / "fixtures" / "recorded"
WEB_RECORDED_DIR = ROOT / "web" / "public" / "recorded"

PRESETS = ["nexus-bank", "apex-fintech", "aero-logistics", "healthy-sprint"]


def record_all() -> None:
    RECORDED_DIR.mkdir(parents=True, exist_ok=True)
    WEB_RECORDED_DIR.mkdir(parents=True, exist_ok=True)
    fake_llm = FakeLLM()

    for pid in PRESETS:
        board_path = PRESETS_DIR / f"{pid}.json"
        board_data = json.loads(board_path.read_text(encoding="utf-8"))
        board = Board.model_validate(board_data)

        # Run with FakeLLM and capture the exact planner and analyst outputs
        state = start_run(board, fake_llm, max_iterations=3, run_id=f"rec-{pid}")

        planner_resp = fake_llm.complete(
            "planner", {"board": board_data, "tool_outputs": {}, "iteration": 1}
        )
        analyst_resp = fake_llm.complete(
            "analyst", {"tool_outputs": state.tool_outputs, "board": board_data}
        )

        rec = state.model_dump(mode="json")
        rec["scenario_id"] = pid
        rec["provenance"] = "synthetic-rule-based"
        rec["planner"] = [planner_resp]
        rec["analyst"] = [analyst_resp]

        out_file = RECORDED_DIR / f"{pid}.json"
        out_file.write_text(json.dumps(rec, indent=2), encoding="utf-8")

        web_file = WEB_RECORDED_DIR / f"{pid}.json"
        web_file.write_text(json.dumps(rec, indent=2), encoding="utf-8")


if __name__ == "__main__":
    record_all()
