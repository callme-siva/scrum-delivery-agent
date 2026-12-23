"""Eval: 100% evidence citation validity across all brief items."""

import json
from pathlib import Path

import pytest

from scrum_agent.llm.fake import FakeLLM
from scrum_agent.runner import start_run
from scrum_agent.schemas import Board

ROOT = Path(__file__).resolve().parents[1]
PRESETS_DIR = ROOT / "presets"


@pytest.mark.parametrize("pid", ["nexus-bank", "apex-fintech", "aero-logistics", "healthy-sprint"])
def test_all_brief_items_cite_valid_tool_outputs(pid: str) -> None:
    board_data = json.loads((PRESETS_DIR / f"{pid}.json").read_text(encoding="utf-8"))
    board = Board.model_validate(board_data)
    state = start_run(board, FakeLLM(), max_iterations=3, run_id=f"eval-ev-{pid}")

    assert state.draft_brief is not None
    for item in state.draft_brief.items:
        assert len(item.evidence) > 0, f"Item {item.title} has empty evidence"
        for ev in item.evidence:
            assert ev in state.tool_outputs, f"Citation {ev} missing from tool_outputs in {pid}"
