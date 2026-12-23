"""Schemas for scrum_agent domain entities and contracts."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class Link(BaseModel):
    type: Literal["depends_on", "blocks"]
    target: str


class Item(BaseModel):
    id: str
    title: str
    team: str
    type: str = "story"
    state: str  # "To Do" | "In Progress" | "In Review" | "Testing" | "Done"
    started: str | None = None
    done: str | None = None
    blocked: bool = False
    blocked_reason: str | None = None
    links: list[dict[str, Any]] = Field(default_factory=list)


class Sprint(BaseModel):
    start: str
    end: str
    as_of: str
    goal: str


class PlantedRisk(BaseModel):
    kind: str  # "dependency" | "blocked" | "aging" | "goal_at_risk" | "wip_over_limit"
    item_ids: list[str] = Field(default_factory=list)
    notes: str | None = None


class Standup(BaseModel):
    speaker: str | None = None
    team: str | None = None
    text: str


class Board(BaseModel):
    sprint: Sprint
    items: list[dict[str, Any]]
    standups: list[dict[str, Any]] = Field(default_factory=list)
    history_cycle_days: list[int | float] = Field(default_factory=list)
    wip_limit: int = 5
    yesterday: list[dict[str, Any]] | None = None
    planted_risks: list[dict[str, Any]] = Field(default_factory=list)
    provenance: str = "synthetic"
    scenario_id: str | None = None
    organization: str | None = None


class AgingResult(BaseModel):
    threshold_days: int | float | None
    items: list[dict[str, Any]]


class Projection(BaseModel):
    status: Literal["on_track", "at_risk", "unknown"]
    rate_per_day: float | None
    projected_done: float | None


class Snapshot(BaseModel):
    total: int
    done: int
    days_elapsed: int
    days_total: int
    counts_by_state: dict[str, int]
    wip_count: int
    wip_limit: int
    projection: Projection
    working_days_elapsed: int | None = None
    working_days_total: int | None = None


class Diff(BaseModel):
    newly_blocked: list[str] = Field(default_factory=list)
    unblocked: list[str] = Field(default_factory=list)
    completed: list[str] = Field(default_factory=list)
    added: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
    moved: list[dict[str, Any]] = Field(default_factory=list)


OwnerRole = Literal[
    "scrum_master",
    "product_owner",
    "developers",
    "testers",
    "stakeholders",
    "team",
]

Urgency = Literal["low", "med", "high"]

Provenance = Literal["CALCULATED", "INFERRED", "RECOMMENDED"]


class BriefItem(BaseModel):
    title: str
    why_it_matters: str
    evidence: list[str]
    item_refs: list[str] = Field(default_factory=list)
    suggested_conversation: str
    owner_role: OwnerRole
    urgency: Urgency
    provenance: Provenance


class Brief(BaseModel):
    run_id: str
    scenario_id: str
    items: list[BriefItem] = Field(default_factory=list)
    not_inferred: list[str] = Field(default_factory=list)


class Validation(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)


class TraceStep(BaseModel):
    node: Literal["planner", "tool", "analyst", "critic", "brief_writer"]
    tool: str | None = None
    input_summary: str | None = None
    output_summary: str | None = None
    status: str = "success"


class RunState(BaseModel):
    run_id: str
    status: Literal["running", "awaiting_approval", "completed", "failed"]
    trace: list[TraceStep] = Field(default_factory=list)
    tool_outputs: dict[str, Any] = Field(default_factory=dict)
    draft_brief: Brief | None = None
    final_brief: Brief | None = None
    # Calculated risks the brief does not cover. Shown to the person who decides.
    missing_findings: list[dict[str, Any]] = Field(default_factory=list)
    error_code: str | None = None
    audit: list[dict[str, Any]] = Field(default_factory=list)
    known_item_ids: list[str] = Field(default_factory=list)
    scenario_id: str


class Decision(BaseModel):
    action: Literal["approve", "edit", "reject"]
    item: dict[str, Any] | BriefItem | None = None


class DecisionsPayload(BaseModel):
    decisions: dict[str, Decision]
