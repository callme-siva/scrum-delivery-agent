"""LangGraph implementation of the scrum delivery agent workflow."""

from typing import Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from scrum_agent.brief import (
    invented_numbers,
    missing_findings,
    unsupported_alarms,
    validate_brief,
)
from scrum_agent.prompts import TOOLS, board_for_model, outputs_for_model
from scrum_agent.schemas import BriefItem, TraceStep
from scrum_agent.tools import (
    compare_to_yesterday,
    detect_dependency_risks,
    extract_standup_signals,
    find_aging_items,
    find_blocked_items,
    get_sprint_snapshot,
)


class GraphState(TypedDict, total=False):
    run_id: str
    scenario_id: str
    board: dict[str, Any]
    max_iterations: int
    iteration: int
    status: str
    trace: list[dict[str, Any]]
    tool_outputs: dict[str, Any]
    known_item_ids: list[str]
    planned_tools: list[str]
    planner_done: bool
    draft_brief: dict[str, Any] | None
    final_brief: dict[str, Any] | None
    error_code: str | None
    audit: list[dict[str, Any]]
    analyst_retries: int
    validation_errors: list[str]
    missing_findings: list[dict[str, Any]]
    decisions: dict[str, Any]


ALLOWED_TOOLS = frozenset(TOOLS)
MAX_TOOLS_PER_STEP = 10


def planner_node(state: GraphState, config: RunnableConfig | None = None) -> dict[str, Any]:
    conf = (config or {}).get("configurable", {})
    llm = conf.get("llm")
    if llm is None:
        from scrum_agent.llm.fake import FakeLLM

        llm = FakeLLM()
    iteration = state.get("iteration", 0) + 1
    max_iter = state.get("max_iterations", 3)
    trace = list(state.get("trace", []))

    trace_step = TraceStep(
        node="planner",
        tool=None,
        input_summary=f"Planning step {iteration}/{max_iter}",
        output_summary=None,
        status="success",
    )

    resp = llm.complete(
        role="planner",
        payload={
            "board": board_for_model(state["board"]),
            "tool_outputs": outputs_for_model(state.get("tool_outputs", {})),
            "iteration": iteration,
        },
    )

    # A model answer is untrusted: keep only a short list of names, each once.
    raw_tools = resp.get("tools", [])
    names = [t[:80] for t in raw_tools if isinstance(t, str)] if isinstance(raw_tools, list) else []
    tools = list(dict.fromkeys(names))[:MAX_TOOLS_PER_STEP]
    done = resp.get("done", True) is not False
    trace_step.output_summary = (
        f"Selected tools: {', '.join(tools) if tools else 'none'}, done={done}"
    )
    trace.append(trace_step.model_dump())

    return {
        "iteration": iteration,
        "planned_tools": tools,
        "planner_done": done,
        "trace": trace,
    }


def tool_executor_node(state: GraphState) -> dict[str, Any]:
    board = state["board"]
    items = board.get("items", [])
    sprint = board.get("sprint", {})
    tool_outputs = dict(state.get("tool_outputs", {}))
    trace = list(state.get("trace", []))

    planned = list(state.get("planned_tools", []))
    if state.get("planner_done", False):
        # The checks are free and local. A model must not be able to hide a risk by skipping one.
        skipped = [
            t
            for t in TOOLS
            if t not in planned
            and f"{t}#1" not in tool_outputs
            and (t != "compare_to_yesterday" or board.get("yesterday"))
        ]
        if skipped:
            trace.append(
                TraceStep(
                    node="tool",
                    tool=None,
                    input_summary="Completing the checks the planner left out",
                    output_summary=", ".join(skipped),
                    status="success",
                ).model_dump()
            )
        planned += skipped

    for tool_name in planned:
        if tool_name not in ALLOWED_TOOLS:
            trace.append(
                TraceStep(
                    node="tool",
                    tool=tool_name,
                    input_summary="Execution request",
                    output_summary="Tool rejected (not allow-listed)",
                    status="rejected",
                ).model_dump()
            )
            continue

        if tool_name == "compare_to_yesterday" and not board.get("yesterday"):
            trace.append(
                TraceStep(
                    node="tool",
                    tool=tool_name,
                    input_summary="Execution request",
                    output_summary="Tool rejected (no yesterday data)",
                    status="rejected",
                ).model_dump()
            )
            continue

        if tool_name == "find_aging_items":
            history = board.get("history_cycle_days", [])
            as_of = sprint.get("as_of", "")
            res = find_aging_items(items, as_of, history)
            tool_outputs["find_aging_items#1"] = res.model_dump()
            trace.append(
                TraceStep(
                    node="tool",
                    tool=tool_name,
                    input_summary=f"as_of={as_of}, history_len={len(history)}",
                    output_summary=f"Flagged {len(res.items)} aging items (threshold={res.threshold_days})",
                    status="success",
                ).model_dump()
            )

        elif tool_name == "find_blocked_items":
            blocked_res = find_blocked_items(items)
            tool_outputs["find_blocked_items#1"] = blocked_res
            trace.append(
                TraceStep(
                    node="tool",
                    tool=tool_name,
                    input_summary=f"Inspecting {len(items)} items",
                    output_summary=f"Found {len(blocked_res)} blocked items",
                    status="success",
                ).model_dump()
            )

        elif tool_name == "detect_dependency_risks":
            dep_res = detect_dependency_risks(items)
            tool_outputs["detect_dependency_risks#1"] = dep_res
            trace.append(
                TraceStep(
                    node="tool",
                    tool=tool_name,
                    input_summary=f"Checking dependencies across {len(items)} items",
                    output_summary=f"Found {len(dep_res)} dependency risks",
                    status="success",
                ).model_dump()
            )

        elif tool_name == "get_sprint_snapshot":
            snap = get_sprint_snapshot(board)
            tool_outputs["get_sprint_snapshot#1"] = snap.model_dump()
            trace.append(
                TraceStep(
                    node="tool",
                    tool=tool_name,
                    input_summary=f"start={sprint.get('start')}, end={sprint.get('end')}",
                    output_summary=f"total={snap.total}, done={snap.done}, proj={snap.projection.status}",
                    status="success",
                ).model_dump()
            )

        elif tool_name == "extract_standup_signals":
            notes = board.get("standups", [])
            full_text = "\n".join(n.get("text", "") for n in notes)
            sig_res = extract_standup_signals(full_text)
            tool_outputs["extract_standup_signals#1"] = sig_res
            trace.append(
                TraceStep(
                    node="tool",
                    tool=tool_name,
                    input_summary=f"Analyzing {len(notes)} notes",
                    output_summary=f"Extracted {len(sig_res)} delivery signals",
                    status="success",
                ).model_dump()
            )

        elif tool_name == "compare_to_yesterday":
            diff = compare_to_yesterday(items, board.get("yesterday", []))
            tool_outputs["compare_to_yesterday#1"] = diff.model_dump()
            trace.append(
                TraceStep(
                    node="tool",
                    tool=tool_name,
                    input_summary="Comparing today against yesterday items",
                    output_summary=f"Diff: +{len(diff.added)} -{len(diff.removed)} moved={len(diff.moved)}",
                    status="success",
                ).model_dump()
            )

    return {"tool_outputs": tool_outputs, "trace": trace}


def analyst_node(state: GraphState, config: RunnableConfig | None = None) -> dict[str, Any]:
    conf = (config or {}).get("configurable", {})
    llm = conf.get("llm")
    if llm is None:
        from scrum_agent.llm.fake import FakeLLM

        llm = FakeLLM()
    tool_outputs = state.get("tool_outputs", {})
    board = state["board"]
    trace = list(state.get("trace", []))
    retries = state.get("analyst_retries", 0)

    trace.append(
        TraceStep(
            node="analyst",
            tool=None,
            input_summary=f"Synthesizing {len(tool_outputs)} tool outputs",
            output_summary="Draft brief items generated",
            status="success",
        ).model_dump()
    )

    resp = llm.complete(
        role="analyst",
        payload={
            "tool_outputs": outputs_for_model(tool_outputs),
            "board": board_for_model(board),
            "findings_to_cover": missing_findings([], tool_outputs),
            "validation_errors": state.get("validation_errors", []),
            "previous_items": (state.get("draft_brief") or {}).get("items", []),
        },
    )

    raw_items = resp.get("items", [])
    not_inferred = [
        "No conclusions about individual performance.",
        "No estimates of individual developer velocity.",
        "No attribution of delays to individual team members.",
    ]

    brief_dict = {
        "run_id": state["run_id"],
        "scenario_id": state["scenario_id"],
        "items": raw_items,
        "not_inferred": not_inferred,
    }

    return {"draft_brief": brief_dict, "trace": trace, "analyst_retries": retries}


def critic_node(state: GraphState) -> dict[str, Any]:
    draft = state.get("draft_brief")
    tool_outputs = state.get("tool_outputs", {})
    known_ids = state.get("known_item_ids", [])
    trace = list(state.get("trace", []))
    retries = state.get("analyst_retries", 0)

    val = validate_brief(draft, tool_outputs, known_ids)

    if val.valid and draft is not None:
        items = [BriefItem.model_validate(i) for i in draft["items"]]
        val.errors = invented_numbers(items, tool_outputs)
        val.errors += unsupported_alarms(items, tool_outputs)
        val.valid = not val.errors

    if val.valid and draft is not None:
        missing = missing_findings(items, tool_outputs)
        if missing and retries == 0:
            trace.append(
                TraceStep(
                    node="critic",
                    tool=None,
                    input_summary="Comparing the brief with the calculated findings",
                    output_summary=f"{len(missing)} findings left out, asking once more",
                    status="failed",
                ).model_dump()
            )
            return {
                "validation_errors": [
                    f"Left out: {m['kind']} {', '.join(m['item_ids'])} from {m['tool']}#1"
                    for m in missing
                ],
                "analyst_retries": 1,
                "trace": trace,
            }
        trace.append(
            TraceStep(
                node="critic",
                tool=None,
                input_summary="Validating brief against safety and evidence checks",
                output_summary=f"Passed, but {len(missing)} findings are not covered"
                if missing
                else "All checks passed",
                status="success",
            ).model_dump()
        )
        return {"validation_errors": [], "missing_findings": missing, "trace": trace}

    trace.append(
        TraceStep(
            node="critic",
            tool=None,
            input_summary="Validating brief against safety and evidence checks",
            output_summary=f"Validation errors ({len(val.errors)}): {'; '.join(val.errors[:2])}",
            status="failed",
        ).model_dump()
    )

    return {
        "validation_errors": val.errors,
        "analyst_retries": retries + 1,
        "trace": trace,
    }


def brief_writer_node(state: GraphState) -> dict[str, Any]:
    trace = list(state.get("trace", []))
    draft = state.get("draft_brief")
    n_items = len(draft.get("items", [])) if draft else 0

    trace.append(
        TraceStep(
            node="brief_writer",
            tool=None,
            input_summary="Formatting validated brief for review",
            output_summary=f"Ready with {n_items} items awaiting human review",
            status="success",
        ).model_dump()
    )

    return {"status": "awaiting_approval", "trace": trace}


def human_approval_node(state: GraphState) -> dict[str, Any]:
    answer = interrupt(
        {"message": "Awaiting human review decisions", "draft_brief": state.get("draft_brief")}
    )
    return {"decisions": answer["decisions"], "status": "completed"}


def build_scrum_graph() -> Any:
    builder = StateGraph(GraphState)

    builder.add_node("planner", planner_node)
    builder.add_node("tool_executor", tool_executor_node)
    builder.add_node("analyst", analyst_node)
    builder.add_node("critic", critic_node)
    builder.add_node("brief_writer", brief_writer_node)
    builder.add_node("human_approval", human_approval_node)

    def route_planner(state: GraphState) -> str:
        if state.get("planner_done", False):
            return "tool_executor"
        if state.get("iteration", 0) >= state.get("max_iterations", 3):
            return END
        return "tool_executor"

    def route_tool_executor(state: GraphState) -> str:
        if state.get("planner_done", False):
            return "analyst"
        if state.get("iteration", 0) >= state.get("max_iterations", 3):
            return END
        return "planner"

    def route_critic(state: GraphState) -> str:
        errors = state.get("validation_errors", [])
        if not errors:
            return "brief_writer"
        if state.get("analyst_retries", 0) <= 1:
            return "analyst"
        return END

    builder.add_edge(START, "planner")
    builder.add_conditional_edges("planner", route_planner)
    builder.add_conditional_edges("tool_executor", route_tool_executor)
    builder.add_edge("analyst", "critic")
    builder.add_conditional_edges("critic", route_critic)
    builder.add_edge("brief_writer", "human_approval")
    builder.add_edge("human_approval", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)
