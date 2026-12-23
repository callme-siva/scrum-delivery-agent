# Acceptance tests: what the agent must do, written before the code.
import ast
import re
from pathlib import Path

import pytest

from scrum_agent.messages.catalog import load_catalog, msg, placeholders

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src" / "scrum_agent"
BANNED = ["root cause", "guaranteed", "will improve by", "100%", "proven", "definitely", "caused by"]
REQUIRED = {
    "error.scenario_not_found": ["scenario"],
    "error.run_not_found": ["run_id"],
    "error.run_not_awaiting_approval": [],
    "error.iteration_limit": ["max"],
    "error.output_invalid": ["reason"],
    "error.decision_invalid": ["reason"],
    "error.key_missing": [],
    "error.key_invalid": ["provider"],
    "error.provider_unavailable": ["provider"],
    "error.provider_timeout": ["provider", "seconds"],
    "warning.synthetic_data": [],
    "empty.no_runs": [],
    "info.nothing_is_final": [],
    "toast.exported": ["file"],
}


@pytest.mark.parametrize(("code", "names"), REQUIRED.items())
def test_required_keys_have_their_placeholders(code: str, names: list[str]) -> None:
    entry = load_catalog().get(code)
    assert entry, code
    text = f"{entry['title']} {entry['detail']} {entry['action']}"
    for n in names:
        assert f"{{{n}}}" in text, f"{code} must use {{{n}}}"


def test_entries_complete_errors_have_actions_wording_safe() -> None:
    for code, e in load_catalog().items():
        assert re.fullmatch(r"(error|warning|empty|toast|info)\.[a-z0-9_]+", code), code
        assert e["title"].strip() and e["detail"].strip(), code
        if code.startswith("error."):
            assert e["action"].strip(), code
    text = repr(load_catalog()).lower()
    for phrase in BANNED:
        assert not re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", text), phrase


def test_msg_fills_placeholders_and_falls_back() -> None:
    assert "3" in msg("error.iteration_limit", max=3)["detail"]
    assert msg("error.nope")["code"] == "error.unknown" and placeholders("{a} {b}") == ["a", "b"]


def test_no_message_text_in_code() -> None:
    sinks = {"print", "echo", "error", "warning", "info", "success"}
    bad: list[str] = []
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and node.args):
                continue
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) and fn.id == "print" else (
                fn.attr if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in {"typer", "console", "st"} else "")
            a = node.args[0]
            if name in sinks and isinstance(a, ast.Constant) and isinstance(a.value, str) and re.search(r"[A-Za-z]{3,}", a.value):
                bad.append(f"{path.name}:{node.lineno}")
    assert not bad, bad


def test_http_errors_carry_codes_not_text() -> None:
    """FastAPI handlers must raise AgentError(code, ...) or return {code, params}; never HTTPException(detail='text')."""
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "HTTPException":
                for kw in node.keywords:
                    assert kw.arg != "detail" or not (isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)), path.name


def test_the_graph_is_a_langgraph_with_a_human_interrupt() -> None:
    src = (SRC / "graph.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
    }
    assert any(m.startswith("langgraph") for m in imports), "graph.py must use LangGraph"
    assert "interrupt" in src, "the approval node must be a LangGraph interrupt"
    for node in ["planner", "tool_executor", "analyst", "critic", "brief_writer", "human_approval"]:
        assert node in src, f"graph node {node} missing"


def test_adapter_and_no_write_back_integrations() -> None:
    """The agent only reads; no Jira/Slack/GitHub write clients exist by design."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in SRC.rglob("*.py")).lower()
    for forbidden in ["slack_sdk", "jira.", "atlassian", "pygithub", "requests.post(\"https://hooks"]:
        assert forbidden not in text, forbidden
