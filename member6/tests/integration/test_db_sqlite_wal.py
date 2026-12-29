"""Integration tests for SQLite WAL engine configuration and Alembic metadata."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from sqlalchemy import text

from amongus_m6.core.config import Settings
from amongus_m6.db import Base, create_db_engine, create_session_factory, ping_database

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.integration


def test_sqlite_wal_pragmas_and_directory_creation(tmp_path: Path) -> None:
    db_path = tmp_path / "nested" / "wal_check.db"
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=f"sqlite:///{db_path}",
    )
    engine = create_db_engine(settings)
    try:
        assert ping_database(engine) is True
        assert db_path.exists()

        with engine.connect() as conn:
            journal_mode = conn.execute(text("PRAGMA journal_mode;")).scalar_one()
            synchronous = conn.execute(text("PRAGMA synchronous;")).scalar_one()
            foreign_keys = conn.execute(text("PRAGMA foreign_keys;")).scalar_one()
            busy_timeout = conn.execute(text("PRAGMA busy_timeout;")).scalar_one()

        assert str(journal_mode).lower() == "wal"
        assert int(synchronous) == 2  # FULL
        assert int(foreign_keys) == 1
        assert int(busy_timeout) >= 5000

        session_factory = create_session_factory(engine)
        with session_factory() as session:
            assert session.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        engine.dispose()


def test_base_metadata_uses_deterministic_naming_convention() -> None:
    assert "fk" in Base.metadata.naming_convention
    assert "ck" in Base.metadata.naming_convention
    assert "uq" in Base.metadata.naming_convention
