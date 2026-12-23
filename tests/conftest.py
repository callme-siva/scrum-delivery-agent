"""Pytest fixtures and configuration."""

import pytest


@pytest.fixture(autouse=True)
def _allow_test_client_host(monkeypatch: pytest.MonkeyPatch) -> None:
    """TestClient calls itself "testserver"; the API only answers known host names."""
    monkeypatch.setenv("SCRUM_AGENT_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
