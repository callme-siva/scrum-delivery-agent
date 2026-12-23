"""Fake rule-based deterministic LLM for offline runs and testing."""

from typing import Any


class FakeLLM:
    """Rule-based pseudo-LLM that generates deterministic planner and analyst responses."""

    def complete(self, role: str, payload: dict[str, Any]) -> dict[str, Any]:
        if role == "planner":
            return {
                "tools": [
                    "find_aging_items",
                    "find_blocked_items",
                    "detect_dependency_risks",
                    "get_sprint_snapshot",
                    "extract_standup_signals",
                    "compare_to_yesterday",
                ],
                "done": True,
            }

        if role == "analyst":
            tool_outputs = payload.get("tool_outputs", {})
            board = payload.get("board", {})
            known_ids = set()
            for it in board.get("items", []):
                known_ids.add(it.get("id"))

            items: list[dict[str, Any]] = []

            # 1. Dependency risks
            dep_res = tool_outputs.get("detect_dependency_risks#1", [])
            for r in dep_res:
                kinds = r.get("kinds", [])
                urgency = "high" if ("blocked_upstream" in kinds or "cycle" in kinds) else "med"
                item_id = r["item_id"]
                depends_on = r["depends_on"]
                items.append(
                    {
                        "title": f"{item_id} depends on {depends_on} ({', '.join(kinds)})",
                        "why_it_matters": "Cross-team and blocked dependencies may stall delivery and put the sprint goal at risk.",
                        "evidence": ["detect_dependency_risks#1"],
                        "item_refs": [item_id, depends_on],
                        "suggested_conversation": f"What would it take to coordinate between teams on the dependency between {item_id} and {depends_on}?",
                        "owner_role": "scrum_master",
                        "urgency": urgency,
                        "provenance": "CALCULATED",
                    }
                )

            # 2. Blocked items
            blocked_res = tool_outputs.get("find_blocked_items#1", [])
            for b in blocked_res:
                b_id = b["id"]
                reason = b.get("reason") or "awaiting resolution"
                items.append(
                    {
                        "title": f"{b_id} is blocked: {reason}",
                        "why_it_matters": "Blocked work in progress delays flow and ties up team capacity.",
                        "evidence": ["find_blocked_items#1"],
                        "item_refs": [b_id],
                        "suggested_conversation": f"What would it take to unblock {b_id} this week?",
                        "owner_role": "scrum_master",
                        "urgency": "med",
                        "provenance": "CALCULATED",
                    }
                )

            # 3. Aging items
            aging_res = tool_outputs.get("find_aging_items#1", {})
            threshold = aging_res.get("threshold_days")
            for a in aging_res.get("items", []):
                a_id = a["id"]
                age = a.get("age_days", 0)
                urgency = "high" if (threshold is not None and age > 2 * threshold) else "med"
                items.append(
                    {
                        "title": f"{a_id} has been in progress for {age} days exceeding historical p85 cycle time",
                        "why_it_matters": "Work aging far past historical completion times often indicates unseen complexity or scope creep.",
                        "evidence": ["find_aging_items#1"],
                        "item_refs": [a_id],
                        "suggested_conversation": f"How might the team swarm or split {a_id} to get it across the line?",
                        "owner_role": "developers",
                        "urgency": urgency,
                        "provenance": "CALCULATED",
                    }
                )

            # 4. Sprint snapshot: projection and WIP
            snap_res = tool_outputs.get("get_sprint_snapshot#1", {})
            proj = snap_res.get("projection", {})
            if proj.get("status") == "at_risk":
                items.append(
                    {
                        "title": "Sprint goal may be at risk based on completion pace",
                        "why_it_matters": "Current completion rates suggest remaining work will exceed available sprint days.",
                        "evidence": ["get_sprint_snapshot#1"],
                        "item_refs": [],
                        "suggested_conversation": "Which sprint commitments could the team and product owner adjust to safeguard the sprint goal?",
                        "owner_role": "product_owner",
                        "urgency": "high",
                        "provenance": "CALCULATED",
                    }
                )

            wip_count = snap_res.get("wip_count", 0)
            wip_limit = snap_res.get("wip_limit", 0)
            if wip_limit > 0 and wip_count > wip_limit:
                items.append(
                    {
                        "title": f"Active WIP count ({wip_count}) exceeds limit ({wip_limit})",
                        "why_it_matters": "High WIP spreads team attention thin and tends to prolong cycle times across all tickets.",
                        "evidence": ["get_sprint_snapshot#1"],
                        "item_refs": [],
                        "suggested_conversation": "How might the team focus on completing in-flight items before pulling new work?",
                        "owner_role": "team",
                        "urgency": "med",
                        "provenance": "CALCULATED",
                    }
                )

            # 5. Stand-up signals with known ticket
            signals_res = tool_outputs.get("extract_standup_signals#1", [])
            merged_ticket_sets: list[set[str]] = []
            for sig in signals_res:
                refs = {r for r in sig.get("item_refs", []) if r in known_ids}
                if not refs:
                    continue
                matching_sets = [s for s in merged_ticket_sets if s & refs]
                if matching_sets:
                    for s in matching_sets:
                        merged_ticket_sets.remove(s)
                        refs |= s
                merged_ticket_sets.append(refs)

            for ticket_set in merged_ticket_sets:
                sorted_refs = sorted(ticket_set)
                ref_str = ", ".join(sorted_refs)
                items.append(
                    {
                        "title": f"Stand-up note highlighted attention on {ref_str}",
                        "why_it_matters": "Informal stand-up discussions indicate potential delay signals not yet reflected on the board.",
                        "evidence": ["extract_standup_signals#1"],
                        "item_refs": sorted_refs,
                        "suggested_conversation": f"What questions should we ask in stand-up to clarify progress on {ref_str}?",
                        "owner_role": "scrum_master",
                        "urgency": "low",
                        "provenance": "INFERRED",
                    }
                )

            return {"items": items}

        return {}
