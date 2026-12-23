"""FastAPI application exposing runs, decisions, events, and audit endpoints."""

import json
import os
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from scrum_agent.errors import AgentError
from scrum_agent.llm.recorded import RecordedLLM
from scrum_agent.runner import resume_run, start_run
from scrum_agent.schemas import Board
from scrum_agent.store import RunStore

SCENARIO_ID = re.compile(r"^[a-z0-9-]{1,64}$")
DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"
DEFAULT_HOSTS = "localhost,127.0.0.1"
MAX_BODY_BYTES = 200_000
MAX_NOTE_CHARS = 2_000


def _env_list(name: str, default: str) -> list[str]:
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


def _bad_request(reason: str) -> JSONResponse:
    return JSONResponse(
        status_code=422, content={"code": "error.invalid_request", "params": {"reason": reason}}
    )


async def _json_object(request: Request) -> dict[str, Any] | None:
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY_BYTES:
            raise AgentError("error.invalid_request", params={"reason": "Body is too large"})
    try:
        payload = json.loads(raw)
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def create_app() -> FastAPI:
    """Create and configure the FastAPI service for Scrum Delivery Agent."""
    app = FastAPI(title="Scrum Delivery Agent API", docs_url=None, redoc_url=None)

    # Explicit origins, no cookies: the BYOK key travels in a header, never a credential.
    origins = _env_list("SCRUM_AGENT_CORS_ORIGINS", DEFAULT_ORIGINS)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Api-Key", "X-Provider"],
    )

    # There is no login, so by default only this computer can use the API.
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=_env_list("SCRUM_AGENT_ALLOWED_HOSTS", DEFAULT_HOSTS)
    )

    @app.middleware("http")
    async def refuse_other_websites(request: Request, call_next: Any) -> Any:
        origin = request.headers.get("origin")
        if origin is not None and origin not in origins:
            return JSONResponse(
                status_code=403, content={"code": "error.origin_not_allowed", "params": {}}
            )
        return await call_next(request)

    root_dir = Path(__file__).resolve().parents[2]
    presets_dir = root_dir / "presets"

    def get_store() -> RunStore:
        return RunStore()

    @app.exception_handler(AgentError)
    async def agent_error_handler(_request: Request, exc: AgentError) -> JSONResponse:
        status_code = 422
        if "not_found" in exc.code:
            status_code = 404
        elif "not_awaiting" in exc.code:
            status_code = 422
        elif "key" in exc.code:
            status_code = 401
        return JSONResponse(status_code=status_code, content=exc.to_dict())

    @app.post("/runs", status_code=201)
    async def create_run(
        request: Request,
        x_api_key: str | None = Header(None, alias="X-Api-Key"),
        x_provider: str | None = Header(None, alias="X-Provider"),
    ) -> JSONResponse:
        payload = await _json_object(request)
        if payload is None:
            return _bad_request("Body must be a JSON object")
        scenario_id = payload.get("scenario_id", "")
        mode = payload.get("mode", "offline")
        if mode not in {"offline", "live"}:
            return _bad_request("mode must be 'offline' or 'live'")

        note = payload.get("standup_note", "")
        if not isinstance(note, str) or len(note) > MAX_NOTE_CHARS:
            return _bad_request(f"standup_note must be text of at most {MAX_NOTE_CHARS} characters")

        provider = (x_provider or "groq").lower()
        if mode == "live" and not x_api_key and provider != "ollama":
            return JSONResponse(
                status_code=401,
                content={"code": "error.key_missing", "params": {}},
            )

        # Allow-list the id before it touches the filesystem (no ../ traversal).
        valid_id = isinstance(scenario_id, str) and SCENARIO_ID.fullmatch(scenario_id)
        preset_file = presets_dir / f"{scenario_id}.json" if valid_id else None
        if preset_file is None or not preset_file.exists():
            return JSONResponse(
                status_code=404,
                content={"code": "error.scenario_not_found", "params": {"scenario": scenario_id}},
            )

        board_data = json.loads(preset_file.read_text(encoding="utf-8"))
        if note.strip():
            board_data.setdefault("standups", []).append({"text": note})
        board = Board.model_validate(board_data)
        run_id = f"run-{uuid.uuid4().hex[:8]}"

        if mode == "live":
            from scrum_agent.llm.live import LiveLLM

            llm: Any = LiveLLM(api_key=x_api_key or "", provider=provider)
        else:
            llm = RecordedLLM.for_scenario(scenario_id)

        # AgentError propagates to agent_error_handler: 401 for key errors, 422 otherwise.
        # The model calls block, so keep them off the event loop.
        state = await run_in_threadpool(start_run, board, llm, max_iterations=3, run_id=run_id)

        store = get_store()
        store.save_run(state)

        return JSONResponse(
            status_code=201, content={"run_id": state.run_id, "status": state.status}
        )

    @app.get("/runs/{run_id}")
    async def get_run_details(run_id: str) -> JSONResponse:
        store = get_store()
        state = store.get_run(run_id)
        if not state:
            return JSONResponse(
                status_code=404,
                content={"code": "error.run_not_found", "params": {"run_id": run_id}},
            )
        return JSONResponse(status_code=200, content=state.model_dump())

    @app.get("/runs/{run_id}/events")
    async def stream_run_events(run_id: str) -> Response:
        store = get_store()
        state = store.get_run(run_id)
        if not state:
            return JSONResponse(
                status_code=404,
                content={"code": "error.run_not_found", "params": {"run_id": run_id}},
            )

        lines: list[str] = []
        for step in state.trace:
            lines.append(f"data: {step.model_dump_json()}\n\n")

        content = "".join(lines)
        return Response(content=content, media_type="text/event-stream")

    @app.post("/runs/{run_id}/decisions")
    async def submit_decisions(run_id: str, request: Request) -> JSONResponse:
        store = get_store()
        state = store.get_run(run_id)
        if not state:
            return JSONResponse(
                status_code=404,
                content={"code": "error.run_not_found", "params": {"run_id": run_id}},
            )

        payload = await _json_object(request)
        decisions = payload.get("decisions") if payload is not None else None
        if not isinstance(decisions, dict) or not all(
            isinstance(v, dict) for v in decisions.values()
        ):
            return _bad_request("decisions must map item index to an object")

        try:
            new_state = resume_run(state, decisions)
        except AgentError as exc:
            return JSONResponse(status_code=422, content=exc.to_dict())

        store.save_run(new_state)
        return JSONResponse(status_code=200, content=new_state.model_dump())

    @app.get("/runs/{run_id}/audit")
    async def get_run_audit(run_id: str) -> JSONResponse:
        store = get_store()
        state = store.get_run(run_id)
        if not state:
            return JSONResponse(
                status_code=404,
                content={"code": "error.run_not_found", "params": {"run_id": run_id}},
            )
        return JSONResponse(status_code=200, content={"entries": state.audit})

    return app
