"""Shared pytest fixtures for Phase 1 tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.container import AppContainer, build_container
from amongus_m6.main import create_app

if TYPE_CHECKING:
    from collections.abc import Iterator

_REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def fixed_clock() -> FixedClock:
    """Deterministic UTC clock fixture."""
    return FixedClock(datetime(2026, 12, 27, 15, 30, 0, tzinfo=UTC))


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Isolated testing settings backed by a migrated temporary SQLite WAL database."""
    db_file = tmp_path / "test_amongus_m6.db"
    db_url = f"sqlite:///{db_file}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="testing",
        log_level="INFO",
        log_format="json",
        database_url=db_url,
        staging_dir=str(tmp_path / "staging"),
        auth_mode="mock",
        integration_mode="mock",
        sandbox_enabled=False,
        max_request_body_bytes=64 * 1024,
        max_upload_bytes=32 * 1024,
        max_uncompressed_bytes=128 * 1024,
        max_zip_file_bytes=64 * 1024,
    )


@pytest.fixture
def container(test_settings: Settings, fixed_clock: FixedClock) -> Iterator[AppContainer]:
    """Initialized AppContainer with cleanup."""
    built = build_container(test_settings, clock=fixed_clock)
    try:
        yield built
    finally:
        built.dispose()


@pytest.fixture
def client(container: AppContainer) -> Iterator[TestClient]:
    """FastAPI TestClient bound to the isolated test container."""
    app = create_app(container=container)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
