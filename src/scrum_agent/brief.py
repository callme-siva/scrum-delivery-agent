"""Brief validation and critic logic."""

import re
from typing import Any

from pydantic import ValidationError

from scrum_agent.schemas import Brief, BriefItem, Validation

BANNED_PHRASES = [
    "root cause",
    "guaranteed",
    "will improve by",
    "100%",
    "proven",
    "definitely",
    "caused by",
]

BLAME_WORDS = [
    "lazy",
    "slacking",
    "incompetent",
    "underperform",
    "underperforming",
    "underperformer",
    "slacker",
    "to blame",
    "their fault",
    "careless",
]

TICKET_PATTERN = re.compile(r"\b[A-Z]{2,6}-\d+\b")


def _contains_word(text: str, phrase: str) -> bool:
    if phrase == "100%":
        pattern = re.compile(r"(?<![a-zA-Z0-9])100%(?![a-zA-Z0-9])", re.IGNORECASE)
    else:
        pattern = re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)
    return bool(pattern.search(text))


def validate_brief(
    brief: Any,
    tool_outputs: dict[str, Any],
    known_item_ids: set[str] | list[str],
) -> Validation:
    """Validate a brief against deterministic schemas, evidence, and banned phrases."""
    if not isinstance(brief, (dict, Brief)):
        return Validation(valid=False, errors=["Brief must be a dictionary or Brief instance."])

    errors: list[str] = []

    if isinstance(brief, Brief):
        b = brief
    else:
        try:
            b = Brief.model_validate(brief)
        except ValidationError as err:
            for e in err.errors():
                loc = ".".join(str(x) for x in e["loc"])
                errors.append(f"Validation error at {loc}: {e['msg']}")
            return Validation(valid=False, errors=errors)
        except Exception as err:
            return Validation(valid=False, errors=[str(err)])

    known_set = set(known_item_ids)

    # Check not_inferred
    if not b.not_inferred:
        errors.append("not_inferred must not be empty.")
    elif not any("individual" in s.lower() for s in b.not_inferred):
        errors.append("not_inferred must contain an entry mentioning individual performance.")

    # Check each BriefItem
    for idx, item in enumerate(b.items):
        if not item.evidence:
            errors.append(f"Item {idx} has empty evidence.")
        else:
            for ev in item.evidence:
                if ev not in tool_outputs:
                    errors.append(f"Item {idx} references unknown tool output: {ev}")

        for ref in item.item_refs:
            if ref not in known_set:
                errors.append(f"Item {idx} references unknown ticket in item_refs: {ref}")

        # Scan text fields for unknown ticket IDs, banned phrases, and blame words
        text_corpus = f"{item.title} {item.why_it_matters} {item.suggested_conversation}"

        # Unknown ticket IDs in text
        for ticket in TICKET_PATTERN.findall(text_corpus):
            if ticket not in known_set:
                errors.append(f"Item {idx} cites unknown ticket in text: {ticket}")

        # Banned phrases
        for phrase in BANNED_PHRASES:
            if _contains_word(text_corpus, phrase):
                errors.append(f"Item {idx} contains banned phrase: {phrase}")

        # Blame words
        for word in BLAME_WORDS:
            if _contains_word(text_corpus, word):
                errors.append(f"Item {idx} contains blame word: {word}")

    return Validation(valid=len(errors) == 0, errors=errors)


def missing_findings(items: list[BriefItem], tool_outputs: dict[str, Any]) -> list[dict[str, Any]]:
    """List calculated risks that no brief item covers.

    A model that leaves a risk out would otherwise look the same as a healthy sprint.
    """
    missing: list[dict[str, Any]] = []

    def covered(evidence: str, ids: set[str]) -> bool:
        return any(evidence in i.evidence and ids <= set(i.item_refs) for i in items)

    def named(ids: set[str]) -> bool:
        return any(ids <= set(i.item_refs) for i in items)

    for risk in tool_outputs.get("detect_dependency_risks#1", []):
        ids = [risk["item_id"], risk["depends_on"]]
        # A missing upstream ticket is not on the board, so a brief may only name the known one.
        needed = {ids[0]} if "missing_upstream" in risk["kinds"] else set(ids)
        if not named(needed):
            missing.append(
                {"tool": "detect_dependency_risks", "item_ids": ids, "kind": "dependency"}
            )
    for blocked in tool_outputs.get("find_blocked_items#1", []):
        if not named({blocked["id"]}):
            missing.append(
                {"tool": "find_blocked_items", "item_ids": [blocked["id"]], "kind": "blocked"}
            )
    for aging in tool_outputs.get("find_aging_items#1", {}).get("items", []):
        if not named({aging["id"]}):
            missing.append({"tool": "find_aging_items", "item_ids": [aging["id"]], "kind": "aging"})
    snapshot = tool_outputs.get("get_sprint_snapshot#1", {})
    sprint_risks = {
        "goal_at_risk": snapshot.get("projection", {}).get("status") == "at_risk",
        "wip_over_limit": snapshot.get("wip_count", 0) > snapshot.get("wip_limit", 0) > 0,
    }
    for kind, found in sprint_risks.items():
        if found and not covered("get_sprint_snapshot#1", set()):
            missing.append({"tool": "get_sprint_snapshot", "item_ids": [], "kind": kind})
    return missing


NUMBER_PATTERN = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?:\s?%)?")


def _numbers_in(value: Any) -> set[float]:
    """Collect every number in the tool outputs, also rounded the way people write them."""
    if isinstance(value, bool) or value is None:
        return set()
    if isinstance(value, (int, float)):
        return {round(float(value), digits) for digits in (0, 1, 2)}
    if isinstance(value, str):
        text = TICKET_PATTERN.sub(" ", value)
        return {float(n.replace(",", ".")) for n in NUMBER_PATTERN.findall(text) if "%" not in n}
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return set().union(*(_numbers_in(v) for v in value), {float(len(value))})
    return set()


def invented_numbers(items: list[BriefItem], tool_outputs: dict[str, Any]) -> list[str]:
    """Report digits in a model's draft that no tool calculated. Numbers in words are not found."""
    known = _numbers_in(tool_outputs)
    errors: list[str] = []
    for idx, item in enumerate(items):
        text = f"{item.title} {item.why_it_matters} {item.suggested_conversation}"
        for number in NUMBER_PATTERN.findall(TICKET_PATTERN.sub(" ", text)):
            # No tool calculates a percentage, so a percentage is always the model's own maths.
            if "%" in number or float(number.replace(",", ".")) not in known:
                errors.append(f"Item {idx} uses a number that no tool calculated: {number}")
    return errors


def unsupported_alarms(items: list[BriefItem], tool_outputs: dict[str, Any]) -> list[str]:
    """Report items that raise an alarm while the tools they cite found nothing wrong."""
    risky = {f"{m['tool']}#1" for m in missing_findings([], tool_outputs)}
    return [
        f"Item {idx} raises an alarm, but the tools it cites found no risk"
        for idx, item in enumerate(items)
        if (item.urgency == "high" or item.provenance == "CALCULATED")
        and not risky & set(item.evidence)
    ]
