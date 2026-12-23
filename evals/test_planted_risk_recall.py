"""Eval: Planted-risk recall across synthetic presets (must be 100%)."""

import json
from pathlib import Path

import pytest

from scrum_agent.llm.fake import FakeLLM
from scrum_agent.runner import start_run
from scrum_agent.schemas import Board

ROOT = Path(__file__).resolve().parents[1]
PRESETS_DIR = ROOT / "presets"


@pytest.mark.parametrize("pid", ["nexus-bank", "apex-fintech", "aero-logistics"])
def test_planted_risk_recall_100_percent(pid: str) -> None:
    board_data = json.loads((PRESETS_DIR / f"{pid}.json").read_text(encoding="utf-8"))
    board = Board.model_validate(board_data)
    state = start_run(board, FakeLLM(), max_iterations=3, run_id=f"eval-{pid}")

    assert state.draft_brief is not None
    brief_items = state.draft_brief.items
    planted_risks = board_data.get("planted_risks", [])

    assert len(planted_risks) > 0, "Non-control preset must have planted risks"

    for risk in planted_risks:
        kind = risk.get("kind")
        item_ids = risk.get("item_ids", [])

        if kind in {"wip_over_limit", "goal_at_risk"}:
            hit = any("get_sprint_snapshot#1" in it.evidence for it in brief_items)
        elif kind == "dependency":
            hit = any(set(item_ids) <= set(it.item_refs) for it in brief_items)
        else:  # blocked / aging
            all_refs = set().union(*[set(it.item_refs) for it in brief_items])
            hit = set(item_ids) <= all_refs

        assert hit, f"Preset {pid} failed to surface planted risk: {risk}"
