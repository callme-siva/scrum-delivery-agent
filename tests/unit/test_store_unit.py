"""Unit tests for SQLite store."""

from pathlib import Path

from scrum_agent.schemas import Brief, RunState, TraceStep
from scrum_agent.store import RunStore


def test_run_store_lifecycle(tmp_path: Path) -> None:
    db_file = tmp_path / "test_runs.sqlite"
    store = RunStore(db_path=db_file)

    state = RunState(
        run_id="run-123",
        status="awaiting_approval",
        trace=[TraceStep(node="planner", status="success")],
        tool_outputs={"find_blocked_items#1": []},
        draft_brief=Brief(
            run_id="run-123",
            scenario_id="nexus-bank",
            items=[],
            not_inferred=["No conclusions about individual performance."],
        ),
        final_brief=None,
        error_code=None,
        audit=[],
        known_item_ids=["NX-101"],
        scenario_id="nexus-bank",
    )

    store.save_run(state)
    retrieved = store.get_run("run-123")
    assert retrieved is not None
    assert retrieved.run_id == "run-123"
    assert retrieved.scenario_id == "nexus-bank"
    assert retrieved.status == "awaiting_approval"

    # List runs
    all_runs = store.list_runs()
    assert len(all_runs) == 1
    assert all_runs[0].run_id == "run-123"

    # Non-existent run
    assert store.get_run("missing") is None
