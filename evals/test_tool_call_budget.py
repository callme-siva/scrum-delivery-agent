"""Eval: Tool call budget per run (must be <= 7)."""

import json
from pathlib import Path

from scrum_agent.llm.fake import FakeLLM
from scrum_agent.runner import start_run
from scrum_agent.schemas import Board

ROOT = Path(__file__).resolve().parents[1]
PRESETS_DIR = ROOT / "presets"
PRESETS = ["nexus-bank", "apex-fintech", "aero-logistics", "healthy-sprint"]


def test_average_tool_calls_within_budget() -> None:
    counts: list[int] = []
    for pid in PRESETS:
        board_data = json.loads((PRESETS_DIR / f"{pid}.json").read_text(encoding="utf-8"))
        board = Board.model_validate(board_data)
        state = start_run(board, FakeLLM(), max_iterations=3, run_id=f"eval-budget-{pid}")
        tool_count = len(state.tool_outputs)
        assert 1 <= tool_count <= 7, f"Preset {pid} used {tool_count} tool calls (max 7)"
        counts.append(tool_count)

    avg_calls = sum(counts) / len(counts)
    assert avg_calls <= 7.0
    print(
        f"\n[MEASURED EVAL] Average tool calls per run: {avg_calls:.2f} across {len(PRESETS)} presets"
    )
