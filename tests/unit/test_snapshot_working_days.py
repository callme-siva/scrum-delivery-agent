"""Unit test verifying that get_sprint_snapshot handles weekends and working days correctly."""

from scrum_agent.tools import get_sprint_snapshot


def test_snapshot_working_days_weekend_handling() -> None:
    # 2-week sprint: Monday 2026-06-15 to Friday 2026-06-26
    # Total calendar days = 12, working days (Mon-Fri) = 10
    # As of Monday 2026-06-22: elapsed calendar days = 8, elapsed working days = 6 (skipping weekend June 20-21)
    board = {
        "sprint": {
            "start": "2026-06-15",
            "end": "2026-06-26",
            "as_of": "2026-06-22",
            "goal": "Deliver checkout MVP",
        },
        "items": [
            {"id": "A", "state": "Done", "started": "2026-06-15", "done": "2026-06-18"},
            {"id": "B", "state": "In Progress", "started": "2026-06-16", "done": None},
            {"id": "C", "state": "To Do", "started": None, "done": None},
        ],
        "wip_limit": 2,
    }

    s = get_sprint_snapshot(board)
    assert s.days_elapsed == 8
    assert s.days_total == 12
    assert s.working_days_elapsed == 6
    assert s.working_days_total == 10
    # The projection uses working days: 1 item in 6 days, 4 days left
    assert s.projection.projected_done is not None
    assert abs(s.projection.projected_done - 10 / 6) < 1e-9


def test_snapshot_after_the_sprint_end_does_not_project_backwards() -> None:
    board = {
        "sprint": {"start": "2026-06-15", "end": "2026-06-26", "as_of": "2026-07-03", "goal": "g"},
        "items": [{"id": "A", "state": "Done"}, {"id": "B", "state": "To Do"}],
        "wip_limit": 2,
    }
    s = get_sprint_snapshot(board)
    assert s.projection.projected_done == 1 and s.projection.status == "at_risk"
