"""Error definitions for scrum_agent."""

from typing import Any


class AgentError(Exception):
    """Base error carrying a stable catalog code and optional parameters."""

    def __init__(
        self, code: str, params: dict[str, Any] | None = None, message: str | None = None
    ) -> None:
        super().__init__(message or code)
        self.code = code
        self.params = params or {}

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "params": self.params}
