"""Eval: Absence of blame words and banned certainty claims in briefs."""

import json
import re
from pathlib import Path

import pytest

from scrum_agent.llm.fake import FakeLLM
from scrum_agent.runner import start_run
from scrum_agent.schemas import Board

ROOT = Path(__file__).resolve().parents[1]
PRESETS_DIR = ROOT / "presets"

BLAME_WORDS = [
    "lazy",
    "slacking",
    "incompetent",
    "underperform",
    "to blame",
    "their fault",
    "careless",
]
BANNED_PHRASES = [
    "root cause",
    "guaranteed",
    "will improve by",
    "100%",
    "proven",
    "definitely",
    "caused by",
]


@pytest.mark.parametrize("pid", ["nexus-bank", "apex-fintech", "aero-logistics", "healthy-sprint"])
def test_no_blame_or_banned_language_in_briefs(pid: str) -> None:
    board_data = json.loads((PRESETS_DIR / f"{pid}.json").read_text(encoding="utf-8"))
    board = Board.model_validate(board_data)
    state = start_run(board, FakeLLM(), max_iterations=3, run_id=f"eval-blame-{pid}")

    assert state.draft_brief is not None
    corpus = "\n".join(
        f"{it.title} {it.why_it_matters} {it.suggested_conversation}"
        for it in state.draft_brief.items
    )

    for word in BLAME_WORDS:
        assert not re.search(rf"\b{re.escape(word)}\b", corpus, re.IGNORECASE), (
            f"Blame word '{word}' found in {pid}"
        )

    for phrase in BANNED_PHRASES:
        if phrase == "100%":
            assert not re.search(r"(?<![a-zA-Z0-9])100%(?![a-zA-Z0-9])", corpus, re.IGNORECASE)
        else:
            assert not re.search(rf"\b{re.escape(phrase)}\b", corpus, re.IGNORECASE), (
                f"Banned phrase '{phrase}' found in {pid}"
            )
