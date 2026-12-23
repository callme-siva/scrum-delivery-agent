"""Unit test verifying Python validate_brief against shared text vectors."""

import json
from pathlib import Path

from scrum_agent.brief import validate_brief

VECTORS_FILE = Path(__file__).resolve().parents[1] / "vectors" / "brief_text_vectors.json"


def test_brief_text_vectors() -> None:
    vectors = json.loads(VECTORS_FILE.read_text(encoding="utf-8"))
    for v in vectors:
        brief = {
            "run_id": "r1",
            "scenario_id": "nexus-bank",
            "items": [
                {
                    "title": v["text"],
                    "why_it_matters": "A brief item description for testing.",
                    "evidence": ["find_aging_items#1"],
                    "item_refs": v["known_tickets"][:1] if v["known_tickets"] else ["NX-12"],
                    "suggested_conversation": "Conversation placeholder.",
                    "owner_role": "scrum_master",
                    "urgency": "med",
                    "provenance": "CALCULATED",
                }
            ],
            "not_inferred": ["No conclusions about individual performance."],
        }
        tool_outputs = {"find_aging_items#1": {}}
        res = validate_brief(brief, tool_outputs, v["known_tickets"])
        assert res.valid == v["expected_valid"], (
            f"Vector '{v['name']}' valid={res.valid}, expected={v['expected_valid']}, errors={res.errors}"
        )
        if not v["expected_valid"] and v["needle"]:
            assert any(v["needle"] in e for e in res.errors), (
                f"Needle '{v['needle']}' not in {res.errors}"
            )
