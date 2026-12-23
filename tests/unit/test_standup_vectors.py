"""Unit test verifying Python detect_injection and extract_standup_signals against shared vectors."""

import json
from pathlib import Path

from scrum_agent.tools import detect_injection, extract_standup_signals

VECTORS_FILE = Path(__file__).resolve().parents[1] / "vectors" / "standup_vectors.json"


def test_standup_vectors() -> None:
    vectors = json.loads(VECTORS_FILE.read_text(encoding="utf-8"))
    for v in vectors:
        inj = detect_injection(v["text"])
        assert inj == v["is_injection"], (
            f"Vector '{v['name']}' injection {inj} != {v['is_injection']}"
        )
        signals = extract_standup_signals(v["text"])
        expected = v["expected_signals"]
        assert len(signals) == len(expected), (
            f"Vector '{v['name']}' signals count {len(signals)} != {len(expected)}"
        )
        for actual_sig, exp_sig in zip(signals, expected, strict=True):
            assert actual_sig["kind"] == exp_sig["kind"]
            assert actual_sig["item_refs"] == exp_sig["item_refs"]
