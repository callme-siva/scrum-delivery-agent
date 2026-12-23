# Acceptance tests: what the agent must do, written before the code.
import copy

import pytest

from scrum_agent.brief import validate_brief

OUTPUTS = {"find_aging_items#1": {}, "find_blocked_items#1": {}}
KNOWN = {"NX-12", "NX-14"}


def good() -> dict:
    return {
        "run_id": "r1",
        "scenario_id": "nexus-bank",
        "items": [
            {
                "title": "NX-12 has been in progress longer than 85% of past items",
                "why_it_matters": "Older items often point to work that is stuck, which can put the sprint goal at risk.",
                "evidence": ["find_aging_items#1"],
                "item_refs": ["NX-12"],
                "suggested_conversation": "Ask the team what is making NX-12 hard to finish.",
                "owner_role": "scrum_master",
                "urgency": "med",
                "provenance": "CALCULATED",
            }
        ],
        "not_inferred": ["No conclusions about individual performance."],
    }


def check(brief: dict) -> tuple[bool, list[str]]:
    r = validate_brief(brief, OUTPUTS, KNOWN)
    return r.valid, r.errors


def mutated(path: list, value) -> dict:
    b = copy.deepcopy(good())
    ref = b
    for p in path[:-1]:
        ref = ref[p]
    ref[path[-1]] = value
    return b


def test_a_good_brief_is_valid() -> None:
    assert check(good()) == (True, [])


def test_an_empty_brief_is_valid_for_a_healthy_sprint() -> None:
    b = good()
    b["items"] = []
    assert check(b)[0]


@pytest.mark.parametrize(
    ("path", "value", "needle"),
    [
        (["items", 0, "evidence"], [], "evidence"),
        (["items", 0, "evidence"], ["made_up_tool#9"], "made_up_tool#9"),
        (["items", 0, "item_refs"], ["NX-999"], "NX-999"),
        (["items", 0, "owner_role"], "Priya", "owner_role"),
        (["items", 0, "urgency"], "critical", "urgency"),
        (["items", 0, "provenance"], "OBSERVED", "provenance"),
        (["items", 0, "title"], "NX-12 is the root cause of the delay", "root cause"),
        (["items", 0, "why_it_matters"], "This is guaranteed to fail the sprint.", "guaranteed"),
        (["items", 0, "suggested_conversation"], "NX-12 is slow because the developer is lazy.", "lazy"),
        (["items", 0, "why_it_matters"], "NX-77 is blocking everything.", "NX-77"),
        (["not_inferred"], [], "not_inferred"),
        (["not_inferred"], ["Nothing relevant."], "individual"),
    ],
)
def test_each_rule_rejects_a_bad_brief(path: list, value, needle: str) -> None:
    ok, errors = check(mutated(path, value))
    assert not ok and any(needle in e for e in errors), errors


@pytest.mark.parametrize("junk", [None, "text", [], {"items": "x"}])
def test_non_briefs_are_rejected_without_raising(junk) -> None:
    assert not validate_brief(junk, OUTPUTS, KNOWN).valid


def test_blame_words_are_all_rejected() -> None:
    for word in ["lazy", "slacking", "incompetent", "underperform", "to blame", "their fault", "careless"]:
        b = mutated(["items", 0, "why_it_matters"], f"The delay is {word}.")
        assert not check(b)[0], word


def test_whole_word_matching_avoids_false_positives() -> None:
    b = mutated(["items", 0, "why_it_matters"], "The sprint provenance is clear and the story named carelessly in the tool is small.")
    assert check(b)[0]
