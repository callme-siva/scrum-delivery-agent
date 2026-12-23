"""Recorded LLM that replays recorded traces for offline determinism."""

import json
from pathlib import Path
from typing import Any


class RecordedLLM:
    """Replays pre-recorded planner and analyst steps from JSON fixtures."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self._planner_idx = 0
        self._analyst_idx = 0

    @classmethod
    def for_scenario(cls, scenario_id: str) -> "RecordedLLM":
        root = Path(__file__).resolve().parents[3]
        fixture_path = root / "fixtures" / "recorded" / f"{scenario_id}.json"
        data = json.loads(fixture_path.read_text(encoding="utf-8"))
        return cls(data)

    def complete(self, role: str, payload: dict[str, Any]) -> dict[str, Any]:
        _ = payload
        if role == "planner":
            responses = self.data.get("planner", [])
            if not responses:
                return {"tools": [], "done": True}
            idx = min(self._planner_idx, len(responses) - 1)
            self._planner_idx += 1
            return dict(responses[idx])

        if role == "analyst":
            responses = self.data.get("analyst", [])
            if not responses:
                return {"items": []}
            idx = min(self._analyst_idx, len(responses) - 1)
            self._analyst_idx += 1
            return dict(responses[idx])

        return {}
