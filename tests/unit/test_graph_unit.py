"""Unit tests for LangGraph state machine execution and interrupt."""

import json
from pathlib import Path

from langgraph.types import Command

from scrum_agent.graph import build_scrum_graph
from scrum_agent.llm.fake import FakeLLM

ROOT = Path(__file__).resolve().parents[2]
PRESETS_DIR = ROOT / "presets"


def test_langgraph_full_execution_with_interrupt() -> None:
    board_data = json.loads((PRESETS_DIR / "nexus-bank.json").read_text(encoding="utf-8"))
    known_ids = [i["id"] for i in board_data.get("items", [])]

    graph = build_scrum_graph()
    thread_id = "test-graph-thread-1"
    config = {"configurable": {"thread_id": thread_id, "llm": FakeLLM()}}

    initial_state = {
        "run_id": "graph-run-1",
        "scenario_id": "nexus-bank",
        "board": board_data,
        "max_iterations": 3,
        "iteration": 0,
        "status": "running",
        "trace": [],
        "tool_outputs": {},
        "known_item_ids": known_ids,
        "planned_tools": [],
        "planner_done": False,
        "draft_brief": None,
        "final_brief": None,
        "error_code": None,
        "audit": [],
        "analyst_retries": 0,
        "validation_errors": [],
    }

    # Execute graph up to human_approval interrupt
    res = graph.invoke(initial_state, config=config)
    assert "__interrupt__" in res or res.get("status") == "awaiting_approval"

    # Resume the interrupted execution
    res_resumed = graph.invoke(
        Command(resume={"decisions": {0: {"action": "approve"}}}),
        config=config,
    )
    assert res_resumed["decisions"] == {0: {"action": "approve"}}
    assert res_resumed["status"] == "completed"
