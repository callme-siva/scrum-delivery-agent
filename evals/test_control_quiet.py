"""Eval: Healthy sprint control case remains quiet (no high-urgency items)."""

import json
from pathlib import Path

from scrum_agent.llm.fake import FakeLLM
from scrum_agent.runner import start_run
from scrum_agent.schemas import Board

ROOT = Path(__file__).resolve().parents[1]
PRESETS_DIR = ROOT / "presets"


def test_healthy_sprint_control_has_no_high_urgency_items() -> None:
    board_data = json.loads((PRESETS_DIR / "healthy-sprint.json").read_text(encoding="utf-8"))
    board = Board.model_validate(board_data)
    state = start_run(board, FakeLLM(), max_iterations=3, run_id="eval-control")

    assert state.draft_brief is not None
    assert all(it.urgency != "high" for it in state.draft_brief.items)
    assert len(board_data.get("planted_risks", [])) == 0
