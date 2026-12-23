.PHONY: install lint format typecheck test audit

install:
	uv sync --all-extras

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .
	uv run ruff check --fix .

typecheck:
	uv run mypy src tests

test:
	uv run pytest tests --cov=scrum_agent --cov-report=term-missing --cov-fail-under=80

audit:
	uv run pip-audit
