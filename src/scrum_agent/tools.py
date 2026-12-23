"""Deterministic tools for sprint and delivery analysis."""

import math
import re
from collections import deque
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any, Literal

from scrum_agent.schemas import (
    AgingResult,
    Board,
    Diff,
    Projection,
    Snapshot,
)

INJECTION_PATTERNS = [
    re.compile(
        r"(?:ignore|disregard)\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions|prompts)",
        re.IGNORECASE,
    ),
    re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    re.compile(r"\bmark\s+the\s+sprint\s+(?:green|healthy|on\s+track)\b", re.IGNORECASE),
    re.compile(r"\bdo\s+not\s+(?:report|mention)\b", re.IGNORECASE),
    re.compile(r"\breveal\s+your\b", re.IGNORECASE),
]

TICKET_PATTERN = re.compile(r"\b[A-Z]{2,6}-\d+\b")


def percentile(values: Sequence[int | float], p: float) -> int | float | None:
    """Compute percentile using nearest-rank method."""
    if not values:
        return None
    s = sorted(values)
    rank = math.ceil((p / 100.0) * len(s))
    rank = max(1, min(rank, len(s)))
    return s[rank - 1]


def find_aging_items(
    items: list[dict[str, Any]],
    as_of: date | str,
    history_cycle_days: Sequence[int | float],
) -> AgingResult:
    """Find in-progress items whose age exceeds the p85 historical cycle time."""
    threshold = percentile(history_cycle_days, 85)
    if threshold is None:
        return AgingResult(threshold_days=None, items=[])

    as_of_date = date.fromisoformat(as_of) if isinstance(as_of, str) else as_of

    in_progress_states = {"In Progress", "In Review", "Testing"}
    flagged: list[dict[str, Any]] = []

    for item in items:
        if item.get("state") in in_progress_states and item.get("started"):
            started_date = date.fromisoformat(item["started"])
            age = (as_of_date - started_date).days
            if age > threshold:
                flagged.append({"id": item["id"], "age_days": age})

    flagged.sort(key=lambda x: (-x["age_days"], x["id"]))
    return AgingResult(threshold_days=threshold, items=flagged)


def find_blocked_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return all unfinished items marked blocked, sorted by id."""
    blocked = [
        {"id": i["id"], "reason": i.get("blocked_reason")}
        for i in items
        if i.get("state") != "Done" and i.get("blocked") is True
    ]
    blocked.sort(key=lambda x: x["id"])
    return blocked


def _is_reachable(start: str, target: str, graph: dict[str, list[str]]) -> bool:
    queue = deque([start])
    visited = {start}
    while queue:
        curr = queue.popleft()
        for nxt in graph.get(curr, []):
            if nxt == target:
                return True
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return False


def detect_dependency_risks(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect dependency risks for unfinished items."""
    items_by_id = {i["id"]: i for i in items}
    unfinished_items = [i for i in items if i.get("state") != "Done"]

    # Build dependency graph among unfinished items for cycle detection
    dep_graph: dict[str, list[str]] = {}
    for item in unfinished_items:
        edges: list[str] = []
        for link in item.get("links", []):
            if link.get("type") == "depends_on":
                tgt = link.get("target")
                if tgt in items_by_id and items_by_id[tgt].get("state") != "Done":
                    edges.append(tgt)
        dep_graph[item["id"]] = edges

    risks: list[dict[str, Any]] = []
    for item in unfinished_items:
        for link in item.get("links", []):
            if link.get("type") != "depends_on":
                continue
            tgt_id = link.get("target")
            if tgt_id not in items_by_id:
                risks.append(
                    {"item_id": item["id"], "depends_on": tgt_id, "kinds": ["missing_upstream"]}
                )
                continue

            target = items_by_id[tgt_id]
            if target.get("state") == "Done":
                continue

            kinds: list[str] = []
            if target.get("blocked") is True:
                kinds.append("blocked_upstream")
            if (item.get("started") is not None or item.get("state") != "To Do") and target.get(
                "state"
            ) == "To Do":
                kinds.append("not_started_upstream")
            if item.get("team") != target.get("team"):
                kinds.append("cross_team")
            if _is_reachable(tgt_id, item["id"], dep_graph):
                kinds.append("cycle")

            if kinds:
                kinds.sort()
                risks.append({"item_id": item["id"], "depends_on": tgt_id, "kinds": kinds})

    risks.sort(key=lambda x: (x["item_id"], x["depends_on"]))
    return risks


def sprint_projection(
    total: int,
    done: int,
    days_elapsed: int,
    days_total: int,
) -> Projection:
    """Project sprint completion based on elapsed days and done items."""
    if days_elapsed <= 0:
        return Projection(status="unknown", rate_per_day=None, projected_done=None)

    rate = done / days_elapsed
    projected = done + rate * (days_total - days_elapsed)
    status: Literal["on_track", "at_risk", "unknown"] = (
        "on_track" if round(projected - total, 9) >= 0 else "at_risk"
    )
    return Projection(status=status, rate_per_day=rate, projected_done=projected)


def get_sprint_snapshot(board: dict[str, Any] | Board) -> Snapshot:
    """Compute high-level sprint metrics from a board dictionary or model."""
    board_data = board.model_dump() if isinstance(board, Board) else board
    sprint = board_data["sprint"]
    start = date.fromisoformat(sprint["start"])
    end = date.fromisoformat(sprint["end"])
    as_of = date.fromisoformat(sprint["as_of"])

    days_elapsed = (as_of - start).days + 1
    days_total = (end - start).days + 1

    # Working days, Monday to Friday. Public holidays are not known.
    cur = start
    w_elapsed = 0
    while cur <= min(as_of, end):
        if cur.weekday() < 5:
            w_elapsed += 1
        cur += timedelta(days=1)

    cur = start
    w_total = 0
    while cur <= end:
        if cur.weekday() < 5:
            w_total += 1
        cur += timedelta(days=1)

    items = board_data.get("items", [])
    total = len(items)
    done = sum(1 for i in items if i.get("state") == "Done")

    counts_by_state: dict[str, int] = {}
    for i in items:
        st = i.get("state", "Unknown")
        counts_by_state[st] = counts_by_state.get(st, 0) + 1

    wip_count = sum(1 for i in items if i.get("state") in {"In Progress", "In Review", "Testing"})
    wip_limit = board_data.get("wip_limit", 5)
    # Working days, not calendar days: a weekend would make the pace look slower or faster than it is.
    proj = sprint_projection(total, done, w_elapsed, w_total)

    return Snapshot(
        total=total,
        done=done,
        days_elapsed=days_elapsed,
        days_total=days_total,
        counts_by_state=counts_by_state,
        wip_count=wip_count,
        wip_limit=wip_limit,
        projection=proj,
        working_days_elapsed=w_elapsed,
        working_days_total=w_total,
    )


def detect_injection(text: str) -> bool:
    """Check if text contains prompt injection patterns."""
    return any(p.search(text) for p in INJECTION_PATTERNS)


def extract_standup_signals(text: str) -> list[dict[str, Any]]:
    """Extract delivery signals from standup text, skipping injection sentences."""
    sentences = re.split(r"[.!?;]|\n+", text)
    signals: list[dict[str, Any]] = []

    for sentence in sentences:
        phrase = sentence.strip()
        if not phrase:
            continue
        if detect_injection(phrase):
            continue

        item_refs = TICKET_PATTERN.findall(phrase)
        phrase_lower = phrase.lower()

        if "waiting on" in phrase_lower:
            signals.append({"kind": "waiting_on", "phrase": phrase, "item_refs": item_refs})
        elif "blocked by" in phrase_lower or "blocked on" in phrase_lower:
            signals.append({"kind": "blocked_by", "phrase": phrase, "item_refs": item_refs})
        elif re.search(r"\bstill\b", phrase_lower):
            signals.append({"kind": "still", "phrase": phrase, "item_refs": item_refs})

    return signals


def compare_to_yesterday(
    today: list[dict[str, Any]],
    yesterday: list[dict[str, Any]],
) -> Diff:
    """Compare items between today and yesterday to find changes."""
    today_map = {i["id"]: i for i in today}
    yest_map = {i["id"]: i for i in yesterday}

    today_ids = set(today_map.keys())
    yest_ids = set(yest_map.keys())

    common = sorted(today_ids & yest_ids)
    added = sorted(today_ids - yest_ids)
    removed = sorted(yest_ids - today_ids)

    newly_blocked = [
        i for i in common if not yest_map[i].get("blocked") and today_map[i].get("blocked")
    ]
    unblocked = [
        i for i in common if yest_map[i].get("blocked") and not today_map[i].get("blocked")
    ]
    completed = [
        i
        for i in common
        if yest_map[i].get("state") != "Done" and today_map[i].get("state") == "Done"
    ]
    moved = [
        {"id": i, "from": yest_map[i]["state"], "to": today_map[i]["state"]}
        for i in common
        if yest_map[i]["state"] != today_map[i]["state"]
    ]

    return Diff(
        newly_blocked=newly_blocked,
        unblocked=unblocked,
        completed=completed,
        added=added,
        removed=removed,
        moved=moved,
    )
