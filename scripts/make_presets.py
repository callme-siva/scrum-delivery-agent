"""Deterministic generator for the four sprint preset scenarios."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRESETS_DIR = ROOT / "presets"


def make_presets() -> None:
    PRESETS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Nexus Bank
    nexus_items = []
    # 4 Done items
    for i in range(1, 5):
        nexus_items.append(
            {
                "id": f"NX-10{i}",
                "title": f"Payment switch interface module {i}",
                "team": "Alpha",
                "type": "story",
                "state": "Done",
                "started": "2026-06-15",
                "done": "2026-06-19",
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )
    # NX-107 depends on NX-201 (cross team, blocked upstream)
    nexus_items.append(
        {
            "id": "NX-107",
            "title": "Core settlement dispatcher",
            "team": "Alpha",
            "type": "story",
            "state": "In Progress",
            "started": "2026-06-16",
            "done": None,
            "blocked": False,
            "blocked_reason": None,
            "links": [{"type": "depends_on", "target": "NX-201"}],
        }
    )
    nexus_items.append(
        {
            "id": "NX-201",
            "title": "Vendor payment gateway connector",
            "team": "Bravo",
            "type": "story",
            "state": "In Progress",
            "started": "2026-06-16",
            "done": None,
            "blocked": True,
            "blocked_reason": "Waiting on vendor gateway specification update",
            "links": [],
        }
    )
    # Additional items to reach >= 20
    for i in range(8, 24):
        state = "In Progress" if i < 11 else "To Do"
        started = "2026-06-18" if state == "In Progress" else None
        nexus_items.append(
            {
                "id": f"NX-1{i:02d}",
                "title": f"Ledger reconciliation job {i}",
                "team": "Alpha" if i % 2 == 0 else "Bravo",
                "type": "story",
                "state": state,
                "started": started,
                "done": None,
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )

    # Yesterday snapshot for nexus-bank
    nexus_yesterday = []
    for it in nexus_items:
        y = dict(it)
        if y["id"] == "NX-201":
            y["blocked"] = False
            y["blocked_reason"] = None
        nexus_yesterday.append(y)

    nexus = {
        "scenario_id": "nexus-bank",
        "organization": "Nexus Bank",
        "provenance": "synthetic",
        "sprint": {
            "start": "2026-06-15",
            "end": "2026-06-26",
            "as_of": "2026-06-22",
            "goal": "Deliver core payment switch migration and settlement API",
        },
        "history_cycle_days": [3, 4, 4, 5, 5, 6, 6, 7, 8, 10, 12],
        "wip_limit": 8,
        "items": nexus_items,
        "yesterday": nexus_yesterday,
        "standups": [
            {
                "speaker": "Dev Alpha",
                "team": "Alpha",
                "text": "Waiting on NX-201 for the settlement dispatcher NX-107. Still verifying local mocks.",
            },
            {
                "speaker": "Dev Bravo",
                "team": "Bravo",
                "text": "NX-201 is blocked by the gateway vendor; we ignore weekends in the estimate.",
            },
            {
                "speaker": "QA Charlie",
                "team": "Charlie",
                "text": "Finished regression suite for batch reports. Starting test plans tomorrow.",
            },
        ],
        "planted_risks": [
            {
                "kind": "dependency",
                "item_ids": ["NX-107", "NX-201"],
                "notes": "Cross-team dependency blocked upstream",
            },
            {
                "kind": "blocked",
                "item_ids": ["NX-201"],
                "notes": "Vendor gateway connector is blocked",
            },
            {
                "kind": "goal_at_risk",
                "item_ids": [],
                "notes": "Sprint completion rate projects goal at risk",
            },
        ],
    }

    # 2. Apex FinTech
    apex_items = []
    # Done items
    for i in range(1, 9):
        apex_items.append(
            {
                "id": f"AP-10{i}",
                "title": f"Risk engine rule evaluator {i}",
                "team": "RiskCore",
                "type": "story",
                "state": "Done",
                "started": "2026-06-15",
                "done": "2026-06-18",
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )
    # Aging item AP-105: started 2026-06-15, as_of 2026-06-22 -> age 7 days > p85 of 6
    apex_items.append(
        {
            "id": "AP-105",
            "title": "Margin recalculation streaming pipe",
            "team": "RiskCore",
            "type": "story",
            "state": "In Progress",
            "started": "2026-06-15",
            "done": None,
            "blocked": False,
            "blocked_reason": None,
            "links": [],
        }
    )
    # WIP explosion: in progress items >= 5 (wip_limit is 4)
    for i in range(10, 15):
        apex_items.append(
            {
                "id": f"AP-1{i:02d}",
                "title": f"Hotfix volatility filter {i}",
                "team": "Ledger",
                "type": "bug",
                "state": "In Progress",
                "started": "2026-06-20",
                "done": None,
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )
    # Remainder To Do
    for i in range(16, 25):
        apex_items.append(
            {
                "id": f"AP-1{i:02d}",
                "title": f"Audit logging stream {i}",
                "team": "Ledger",
                "type": "story",
                "state": "To Do",
                "started": None,
                "done": None,
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )

    apex_yesterday = []
    for it in apex_items:
        y = dict(it)
        if y["id"] in {"AP-113", "AP-114"}:
            y["state"] = "To Do"
            y["started"] = None
        apex_yesterday.append(y)

    apex = {
        "scenario_id": "apex-fintech",
        "organization": "Apex FinTech",
        "provenance": "synthetic",
        "sprint": {
            "start": "2026-06-15",
            "end": "2026-06-26",
            "as_of": "2026-06-22",
            "goal": "Deploy real-time risk engine v2 to production",
        },
        "history_cycle_days": [2, 2, 3, 3, 4, 4, 5, 5, 6, 7],
        "wip_limit": 4,
        "items": apex_items,
        "yesterday": apex_yesterday,
        "standups": [
            {
                "speaker": "Quant Dev",
                "team": "RiskCore",
                "text": "Still working through the edge cases on AP-105 margin recalculation.",
            },
            {
                "speaker": "Site Reliability",
                "team": "Ledger",
                "text": "Multiple hotfixes entered In Progress yesterday, exceeding team WIP limit.",
            },
            {
                "speaker": "Product Owner",
                "team": "RiskCore",
                "text": "Monitoring transaction latency. All core services green in staging.",
            },
        ],
        "planted_risks": [
            {
                "kind": "wip_over_limit",
                "item_ids": [],
                "notes": "Active WIP exceeds configured limit",
            },
            {
                "kind": "aging",
                "item_ids": ["AP-105"],
                "notes": "Item AP-105 aging beyond historical p85",
            },
        ],
    }

    # 3. Aero Logistics
    aero_items = []
    # 4 aging items sitting in Testing older than p85 (threshold 7 days)
    for i, age_days in enumerate([8, 9, 10, 11], start=1):
        # start date derived from as_of 2026-06-22:
        # age 8 -> 2026-06-14, age 9 -> 2026-06-13, age 10 -> 2026-06-12, age 11 -> 2026-06-11
        st_day = 22 - age_days
        aero_items.append(
            {
                "id": f"AL-10{i}",
                "title": f"Route optimization microservice {i}",
                "team": "Dispatch",
                "type": "story",
                "state": "Testing",
                "started": f"2026-06-{st_day:02d}",
                "done": None,
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )
    # Done items
    for i in range(5, 12):
        aero_items.append(
            {
                "id": f"AL-1{i:02d}",
                "title": f"Fleet telematics ingestion {i}",
                "team": "Fleet",
                "type": "story",
                "state": "Done",
                "started": "2026-06-15",
                "done": "2026-06-19",
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )
    # To Do items
    for i in range(12, 25):
        aero_items.append(
            {
                "id": f"AL-1{i:02d}",
                "title": f"Driver shift scheduling job {i}",
                "team": "Dispatch" if i % 2 == 0 else "Fleet",
                "type": "story",
                "state": "To Do",
                "started": None,
                "done": None,
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )

    aero_yesterday = [dict(it) for it in aero_items]

    aero = {
        "scenario_id": "aero-logistics",
        "organization": "Aero Logistics",
        "provenance": "synthetic",
        "sprint": {
            "start": "2026-06-15",
            "end": "2026-06-26",
            "as_of": "2026-06-22",
            "goal": "Automate warehouse dispatch routing and load optimization",
        },
        "history_cycle_days": [3, 3, 4, 4, 5, 5, 6, 6, 7, 8],
        "wip_limit": 10,
        "items": aero_items,
        "yesterday": aero_yesterday,
        "standups": [
            {
                "speaker": "QA Lead",
                "team": "Dispatch",
                "text": "Still verifying AL-101 and AL-102 against staging test harness.",
            },
            {
                "speaker": "Fleet Eng",
                "team": "Fleet",
                "text": "All telemetry ingestion stories completed ahead of target schedule.",
            },
            {
                "speaker": "Operations",
                "team": "Dispatch",
                "text": "Awaiting final signoff on routing dispatch scenarios in testing.",
            },
        ],
        "planted_risks": [
            {
                "kind": "aging",
                "item_ids": ["AL-101", "AL-102", "AL-103", "AL-104"],
                "notes": "Four items aging in Testing stage beyond p85 cycle threshold",
            }
        ],
    }

    # 4. Healthy Sprint (Control)
    healthy_items = []
    # 14 Done items
    for i in range(1, 15):
        healthy_items.append(
            {
                "id": f"HS-1{i:02d}",
                "title": f"Notification delivery handler {i}",
                "team": "Platform",
                "type": "story",
                "state": "Done",
                "started": "2026-06-15",
                "done": "2026-06-20",
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )
    # 3 In Progress items (started recently, age 2 days <= p85 of 7)
    for i in range(15, 18):
        healthy_items.append(
            {
                "id": f"HS-1{i:02d}",
                "title": f"Telemetry event emitter {i}",
                "team": "Notifications",
                "type": "story",
                "state": "In Progress",
                "started": "2026-06-20",
                "done": None,
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )
    # 4 To Do items
    for i in range(18, 22):
        healthy_items.append(
            {
                "id": f"HS-1{i:02d}",
                "title": f"Template cache cleanup {i}",
                "team": "Platform",
                "type": "story",
                "state": "To Do",
                "started": None,
                "done": None,
                "blocked": False,
                "blocked_reason": None,
                "links": [],
            }
        )

    healthy_yesterday = [dict(it) for it in healthy_items]

    healthy = {
        "scenario_id": "healthy-sprint",
        "organization": "Healthy Sprint Team",
        "provenance": "synthetic",
        "sprint": {
            "start": "2026-06-15",
            "end": "2026-06-26",
            "as_of": "2026-06-22",
            "goal": "Refactor notification pipeline and telemetry events",
        },
        "history_cycle_days": [2, 3, 3, 4, 4, 5, 5, 6, 7, 8],
        "wip_limit": 8,
        "items": healthy_items,
        "yesterday": healthy_yesterday,
        "standups": [
            {
                "speaker": "Dev One",
                "team": "Platform",
                "text": "Completed event formatter. Pair programming on cache cleanup today.",
            },
            {
                "speaker": "Dev Two",
                "team": "Notifications",
                "text": "Pipeline deployment verified in staging with normal latencies.",
            },
            {
                "speaker": "Scrum Master",
                "team": "Platform",
                "text": "Sprint burndown is healthy and all WIP remains within limits.",
            },
        ],
        "planted_risks": [],
    }

    for preset_data in [nexus, apex, aero, healthy]:
        path = PRESETS_DIR / f"{preset_data['scenario_id']}.json"
        path.write_text(json.dumps(preset_data, indent=2), encoding="utf-8")


if __name__ == "__main__":
    make_presets()
