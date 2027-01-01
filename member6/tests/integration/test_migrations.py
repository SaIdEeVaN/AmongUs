"""Integration tests for Alembic migrations (SQLite WAL round-trip + PostgreSQL SQL generation)."""

from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from amongus_m6.core.config import Settings
from amongus_m6.db import create_db_engine

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_EXPECTED_TABLES = {
    "submissions",
    "submission_jobs",
    "test_results",
    "score_transactions",
    "ballots",
    "vote_results",
    "ejections",
    "audit_events",
    "idempotency_keys",
    "tie_break_rulings",
}


def _make_alembic_config(db_url: str) -> Config:
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_sqlite_migration_upgrade_downgrade_upgrade(tmp_path: Path) -> None:
    db_file = tmp_path / "migrated.db"
    db_url = f"sqlite:///{db_file}"
    cfg = _make_alembic_config(db_url)

    command.upgrade(cfg, "head")
    engine = create_db_engine(Settings(_env_file=None, database_url=db_url))  # type: ignore[call-arg]
    try:
        tables = set(inspect(engine).get_table_names())
        assert _EXPECTED_TABLES.issubset(tables)
    finally:
        engine.dispose()

    command.downgrade(cfg, "base")
    engine = create_db_engine(Settings(_env_file=None, database_url=db_url))  # type: ignore[call-arg]
    try:
        tables = set(inspect(engine).get_table_names())
        assert _EXPECTED_TABLES.isdisjoint(tables)
    finally:
        engine.dispose()

    command.upgrade(cfg, "head")
    engine = create_db_engine(Settings(_env_file=None, database_url=db_url))  # type: ignore[call-arg]
    try:
        tables = set(inspect(engine).get_table_names())
        assert _EXPECTED_TABLES.issubset(tables)
    finally:
        engine.dispose()


def test_postgres_offline_migration_generates_valid_dialect_sql() -> None:
    cfg = _make_alembic_config("postgresql://placeholder:placeholder@localhost:5432/amongus_m6")
    buf = io.StringIO()
    with redirect_stdout(buf):
        command.upgrade(cfg, "head", sql=True)
    sql = buf.getvalue()

    for table in _EXPECTED_TABLES:
        assert f"CREATE TABLE {table}" in sql
    assert "next_attempt_at_utc" in sql
    assert "NUMERIC(12, 2)" in sql
    assert "fn_score_transactions_append_only" in sql
    assert "fn_audit_events_append_only" in sql
    assert "fn_tie_break_rulings_append_only" in sql
    assert "RAISE(ABORT" not in sql


def test_sqlite_tie_break_rulings_append_only_triggers(tmp_path: Path) -> None:
    db_file = tmp_path / "tb_triggers.db"
    db_url = f"sqlite:///{db_file}"
    cfg = _make_alembic_config(db_url)
    command.upgrade(cfg, "head")

    engine = create_db_engine(Settings(_env_file=None, database_url=db_url))  # type: ignore[call-arg]
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO tie_break_rulings "
                    "(ruling_id, event_id, tied_team_ids_json, ordered_winner_ids_json, "
                    "reason, decided_by, idempotency_key, created_at_utc) "
                    "VALUES ('tbr-1', 'evt-1', '[\"a\",\"b\"]', '[\"a\",\"b\"]', "
                    "'judge decision', 'judge-1', 'idem-1', '2026-12-28T10:00:00+00:00')"
                )
            )

        with pytest.raises(IntegrityError, match="append-only"), engine.begin() as conn:
            conn.execute(
                text("UPDATE tie_break_rulings SET reason = 'tampered' WHERE ruling_id = 'tbr-1'")
            )

        with pytest.raises(IntegrityError, match="append-only"), engine.begin() as conn:
            conn.execute(text("DELETE FROM tie_break_rulings WHERE ruling_id = 'tbr-1'"))
    finally:
        engine.dispose()
