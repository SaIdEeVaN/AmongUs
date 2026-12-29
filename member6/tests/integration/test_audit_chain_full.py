"""Full audit hash-chain integrity tests covering 550 events and tamper detection."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from amongus_m6.core.config import Settings
from amongus_m6.db import DatabaseManager, create_db_engine
from amongus_m6.domain.enums import AuditAction
from amongus_m6.services.audit_service import AuditService

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BASE_TIME = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)
_CHAIN_LENGTH = 550


def _build_550_event_db(db_path: Path) -> tuple[str, str]:
    db_url = f"sqlite:///{db_path}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    engine = create_db_engine(Settings(_env_file=None, database_url=db_url))  # type: ignore[call-arg]
    db = DatabaseManager(engine)
    genesis_id = "aud-seq-0001"
    mid_id = "aud-seq-0250"
    try:
        with db.write_transaction() as session:
            for idx in range(1, _CHAIN_LENGTH + 1):
                AuditService.append_in_session(
                    session,
                    audit_id=f"aud-seq-{idx:04d}",
                    event_id="evt-chain",
                    action=AuditAction.LEDGER_TRANSACTION_POSTED,
                    actor_id="judge-1",
                    actor_role="judge",
                    resource_type="score_transaction",
                    resource_id=f"tx-{idx:04d}",
                    reason=f"Chain record {idx}",
                    metadata={"idx": idx},
                    occurred_at_utc=_BASE_TIME + timedelta(seconds=idx),
                )
    finally:
        db.dispose()
    return genesis_id, mid_id


def _clone_db(src: Path, dst: Path) -> None:
    """Copy a SQLite WAL database consistently (including uncheckpointed -wal frames)."""
    src_conn = sqlite3.connect(f"file:{src.resolve()}?mode=ro", uri=True)
    dst_conn = sqlite3.connect(str(dst))
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()


def _drop_audit_triggers(db_path: Path) -> None:
    engine = create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{db_path}"))  # type: ignore[call-arg]
    try:
        with engine.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_events_no_update"))
            conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_events_no_delete"))
    finally:
        engine.dispose()


def test_full_hash_chain_550_events_and_tamper_detection(tmp_path: Path) -> None:
    clean_db = tmp_path / "clean_chain.db"
    genesis_id, mid_id = _build_550_event_db(clean_db)

    engine = create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{clean_db}"))  # type: ignore[call-arg]
    db = DatabaseManager(engine)
    try:
        with db.read_session() as session:
            full = AuditService.verify_chain(session, event_id="evt-chain", limit=None)
            tail = AuditService.verify_chain(session, event_id="evt-chain", limit=100)
        assert full.valid is True
        assert full.event_count == _CHAIN_LENGTH
        assert full.broken_audit_id is None
        assert tail.valid is True
        assert tail.event_count == 100
    finally:
        db.dispose()

    # Case 1: Genesis prev_hash corruption (non-None genesis pointer)
    db_gen_prev = tmp_path / "tamper_gen_prev.db"
    _clone_db(clean_db, db_gen_prev)
    _drop_audit_triggers(db_gen_prev)
    eng = create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{db_gen_prev}"))  # type: ignore[call-arg]
    try:
        with eng.begin() as conn:
            conn.execute(
                text("UPDATE audit_events SET prev_hash = :h WHERE audit_id = :aid"),
                {"h": "f" * 64, "aid": genesis_id},
            )
        with DatabaseManager(eng).read_session() as session:
            res = AuditService.verify_chain(session, event_id="evt-chain")
        assert res.valid is False
        assert res.broken_audit_id == genesis_id
    finally:
        eng.dispose()

    # Case 2: Genesis payload corruption (reason modified)
    db_gen_reason = tmp_path / "tamper_gen_reason.db"
    _clone_db(clean_db, db_gen_reason)
    _drop_audit_triggers(db_gen_reason)
    eng = create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{db_gen_reason}"))  # type: ignore[call-arg]
    try:
        with eng.begin() as conn:
            conn.execute(
                text("UPDATE audit_events SET reason = 'forged' WHERE audit_id = :aid"),
                {"aid": genesis_id},
            )
        with DatabaseManager(eng).read_session() as session:
            res = AuditService.verify_chain(session, event_id="evt-chain")
        assert res.valid is False
        assert res.broken_audit_id == genesis_id
    finally:
        eng.dispose()

    # Case 3: Intermediate record payload corruption (seq=250 metadata)
    db_mid_meta = tmp_path / "tamper_mid_meta.db"
    _clone_db(clean_db, db_mid_meta)
    _drop_audit_triggers(db_mid_meta)
    eng = create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{db_mid_meta}"))  # type: ignore[call-arg]
    try:
        with eng.begin() as conn:
            conn.execute(
                text("UPDATE audit_events SET metadata_json = :meta WHERE audit_id = :aid"),
                {"meta": '{"idx":9999}', "aid": mid_id},
            )
        with DatabaseManager(eng).read_session() as session:
            res = AuditService.verify_chain(session, event_id="evt-chain")
        assert res.valid is False
        assert res.broken_audit_id == mid_id
    finally:
        eng.dispose()

    # Case 4: Intermediate record prev_hash link corruption (seq=250)
    db_mid_prev = tmp_path / "tamper_mid_prev.db"
    _clone_db(clean_db, db_mid_prev)
    _drop_audit_triggers(db_mid_prev)
    eng = create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{db_mid_prev}"))  # type: ignore[call-arg]
    try:
        with eng.begin() as conn:
            conn.execute(
                text("UPDATE audit_events SET prev_hash = :h WHERE audit_id = :aid"),
                {"h": "a" * 64, "aid": mid_id},
            )
        with DatabaseManager(eng).read_session() as session:
            res = AuditService.verify_chain(session, event_id="evt-chain")
        assert res.valid is False
        assert res.broken_audit_id == mid_id
    finally:
        eng.dispose()
