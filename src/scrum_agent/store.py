"""SQLite storage for RunState persistence."""

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from scrum_agent.schemas import RunState


class RunStore:
    """Manages SQLite storage for agent runs without persisting credentials."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        if db_path is None:
            db_path = os.environ.get("SCRUM_AGENT_DB", "runs.sqlite")
        self.db_path = str(db_path)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    scenario_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    state_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_run(self, state: RunState) -> None:
        state_dict = state.model_dump()
        state_json = json.dumps(state_dict)
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO runs (run_id, scenario_id, status, state_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    status=excluded.status,
                    state_json=excluded.state_json
                """,
                (state.run_id, state.scenario_id, state.status, state_json),
            )
            conn.commit()

    def get_run(self, run_id: str) -> RunState | None:
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT state_json FROM runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if not row:
                return None
            data: dict[str, Any] = json.loads(row["state_json"])
            return RunState.model_validate(data)

    def list_runs(self) -> list[RunState]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT state_json FROM runs").fetchall()
            return [RunState.model_validate(json.loads(r["state_json"])) for r in rows]
