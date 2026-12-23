"""Runner orchestrating deterministic tools, LLM inference, critic gating, and approval via LangGraph."""

from typing import Any, Literal

from langgraph.types import Command

from scrum_agent.brief import validate_brief
from scrum_agent.errors import AgentError
from scrum_agent.graph import build_scrum_graph
from scrum_agent.schemas import (
    Board,
    Brief,
    BriefItem,
    RunState,
    TraceStep,
)

NOT_INFERRED = [
    "No conclusions about individual performance.",
    "No estimates of individual developer velocity.",
    "No attribution of delays to individual team members.",
]

GRAPH = build_scrum_graph()


def _forget(run_id: str) -> None:
    """Drop the in-memory checkpoint. The saved RunState holds everything a finished run needs."""
    GRAPH.checkpointer.delete_thread(run_id)


def start_run(
    board: Board,
    llm: Any,
    *,
    max_iterations: int = 3,
    run_id: str,
) -> RunState:
    """Execute the delivery agent workflow up to the human approval gate via LangGraph."""
    scenario_id = board.scenario_id or "unknown"
    known_item_ids = [i["id"] for i in board.items]

    initial_state = {
        "run_id": run_id,
        "scenario_id": scenario_id,
        "board": board.model_dump(),
        "max_iterations": max_iterations,
        "iteration": 0,
        "status": "running",
        "trace": [],
        "tool_outputs": {},
        "known_item_ids": known_item_ids,
        "analyst_retries": 0,
        "validation_errors": [],
    }

    config = {"configurable": {"thread_id": run_id, "llm": llm}}
    try:
        GRAPH.invoke(initial_state, config=config)
    except Exception:
        _forget(run_id)
        raise

    graph_state = GRAPH.get_state(config)
    values = graph_state.values

    trace_raw = values.get("trace", [])
    trace = [TraceStep.model_validate(t) if isinstance(t, dict) else t for t in trace_raw]
    tool_outputs = values.get("tool_outputs", {})

    validation_errors = values.get("validation_errors", [])
    if validation_errors and values.get("analyst_retries", 0) > 1:
        _forget(run_id)
        trace.append(
            TraceStep(
                node="critic",
                tool=None,
                input_summary="Validating retry draft brief",
                output_summary="Validation failed on retry",
                status="failed",
            )
        )
        return RunState(
            run_id=run_id,
            status="failed",
            trace=trace,
            tool_outputs=tool_outputs,
            draft_brief=None,
            final_brief=None,
            error_code="error.output_invalid",
            audit=[],
            known_item_ids=known_item_ids,
            scenario_id=scenario_id,
        )

    draft_dict = values.get("draft_brief")
    draft_brief = Brief.model_validate(draft_dict) if draft_dict else None

    raw_status = values.get("status", "awaiting_approval")
    status: Literal["running", "awaiting_approval", "completed", "failed"] = (
        "failed"
        if (not draft_brief and not validation_errors)
        else (
            raw_status
            if raw_status in ("running", "awaiting_approval", "completed", "failed")
            else "awaiting_approval"
        )
    )
    error_code = "error.iteration_limit" if status == "failed" else None
    if status == "failed":
        _forget(run_id)

    return RunState(
        run_id=run_id,
        status=status,
        trace=trace,
        tool_outputs=tool_outputs,
        draft_brief=draft_brief,
        final_brief=None,
        missing_findings=values.get("missing_findings", []),
        error_code=error_code,
        audit=[],
        known_item_ids=known_item_ids,
        scenario_id=scenario_id,
    )


def resume_run(
    state: RunState,
    decisions: dict[Any, dict[str, Any]],
) -> RunState:
    """Apply human review decisions to produce the final brief and audit log."""
    if state.status != "awaiting_approval":
        raise AgentError("error.run_not_awaiting_approval")

    draft_items = state.draft_brief.items if state.draft_brief else []
    n_items = len(draft_items)

    int_decisions: dict[int, dict[str, Any]] = {}
    for k, v in decisions.items():
        try:
            idx = int(k)
        except (ValueError, TypeError):
            raise AgentError(
                "error.decision_invalid", params={"reason": f"Invalid decision key: {k}"}
            ) from None

        if idx < 0 or idx >= n_items:
            raise AgentError(
                "error.decision_invalid",
                params={"reason": f"Index {idx} out of range (0..{n_items - 1})"},
            )

        action = v.get("action")
        if action not in {"approve", "edit", "reject"}:
            raise AgentError(
                "error.decision_invalid", params={"reason": f"Invalid action '{action}'"}
            )

        int_decisions[idx] = v

    audit: list[dict[str, Any]] = []
    final_items: list[BriefItem] = []

    for idx in sorted(int_decisions.keys()):
        dec = int_decisions[idx]
        action = dec["action"]
        audit.append({"step": "decision", "index": idx, "action": action})

        if action == "approve":
            final_items.append(draft_items[idx])

        elif action == "edit":
            edited_raw = dec.get("item")
            if not edited_raw:
                raise AgentError(
                    "error.decision_invalid", params={"reason": "Missing item for edit action"}
                )

            edited_dict = (
                edited_raw.model_dump() if isinstance(edited_raw, BriefItem) else dict(edited_raw)
            )
            dummy_brief = {
                "run_id": state.run_id,
                "scenario_id": state.scenario_id,
                "items": [edited_dict],
                "not_inferred": state.draft_brief.not_inferred
                if state.draft_brief
                else NOT_INFERRED,
            }
            val = validate_brief(dummy_brief, state.tool_outputs, state.known_item_ids)
            if not val.valid:
                raise AgentError("error.decision_invalid", params={"reason": "; ".join(val.errors)})

            final_items.append(BriefItem.model_validate(edited_dict))

        elif action == "reject":
            pass

    # Every decision is valid, so let the paused graph finish. After a server restart there is no
    # paused graph any more; the saved RunState is enough to complete the run.
    config = {"configurable": {"thread_id": state.run_id}}
    if GRAPH.get_state(config).next:
        # LangGraph reads a plain dict here as a map of interrupt ids, so wrap the decisions.
        GRAPH.invoke(Command(resume={"decisions": int_decisions}), config=config)
    _forget(state.run_id)

    final_brief = Brief(
        run_id=state.run_id,
        scenario_id=state.scenario_id,
        items=final_items,
        not_inferred=state.draft_brief.not_inferred if state.draft_brief else NOT_INFERRED,
    )

    new_state = state.model_copy(deep=True)
    new_state.status = "completed"
    new_state.final_brief = final_brief
    new_state.audit = audit
    return new_state
