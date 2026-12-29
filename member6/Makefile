.PHONY: help venv install run test lint format typecheck security check migrate

PYTHON := .venv/bin/python
UV := uv

help:
	@echo "Available targets: install, run, test, lint, format, typecheck, security, check, migrate"

install:
	$(UV) venv --python 3.12 .venv
	$(UV) pip install --python $(PYTHON) -e ".[dev]"

run:
	$(PYTHON) -m uvicorn amongus_m6.main:app --host 127.0.0.1 --port 8000 --reload

test:
	.venv/bin/pytest

lint:
	.venv/bin/ruff check src tests

format:
	.venv/bin/ruff format src tests

format-check:
	.venv/bin/ruff format --check src tests

typecheck:
	.venv/bin/mypy

security:
	.venv/bin/bandit -c pyproject.toml -r src

check: lint format-check typecheck security test

migrate:
	.venv/bin/alembic upgrade head
