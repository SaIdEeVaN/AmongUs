"""Tests for scripts/backup_sqlite.py (60-second scheduler, mirror, verify, restore-check)."""

from __future__ import annotations

import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from amongus_m6.core.config import Settings
from amongus_m6.db import DatabaseManager, create_db_engine
from amongus_m6.domain.enums import AuditAction
from amongus_m6.services.audit_service import AuditService

if TYPE_CHECKING:
    import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_backup_script() -> Any:
    script_path = _REPO_ROOT / "scripts" / "backup_sqlite.py"
    spec = importlib.util.spec_from_file_location("backup_sqlite", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _seed_db(db_path: Path) -> None:
    db_url = f"sqlite:///{db_path}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    engine = create_db_engine(Settings(_env_file=None, database_url=db_url))  # type: ignore[call-arg]
    db = DatabaseManager(engine)
    try:
        with db.write_transaction() as session:
            AuditService.append_in_session(
                session,
                event_id="evt-bak",
                action=AuditAction.LEDGER_TRANSACTION_POSTED,
                actor_id="admin-1",
                actor_role="admin",
                resource_type="score_transaction",
                resource_id="tx-1",
                reason="Initial snapshot seed",
                occurred_at_utc=datetime(2026, 12, 28, 10, 0, tzinfo=UTC),
            )
    finally:
        db.dispose()


def test_backup_script_once_mirror_verify_and_restore_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mod = _load_backup_script()
    src_db = tmp_path / "live.db"
    primary_dir = tmp_path / "backups"
    secondary_dir = tmp_path / "usb_mirror"
    _seed_db(src_db)

    rc = mod.main(
        [
            "--once",
            "--db",
            str(src_db),
            "--backup-dir",
            str(primary_dir),
            "--secondary-dir",
            str(secondary_dir),
            "--retention",
            "5",
            "--verify-after-backup",
        ]
    )
    assert rc == 0
    out_line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out_line["event"] == "backup_completed"
    assert out_line["secondary_ok"] is True
    assert out_line["restore_check"]["status"] == "ok"
    assert out_line["restore_check"]["chains"][0]["valid"] is True

    primary_snaps = list(primary_dir.glob("amongus_m6-*.db"))
    secondary_snaps = list(secondary_dir.glob("amongus_m6-*.db"))
    assert len(primary_snaps) == 1
    assert len(secondary_snaps) == 1
    assert Path(f"{primary_snaps[0]}.sha256").is_file()
    assert Path(f"{secondary_snaps[0]}.sha256").is_file()

    assert mod.main(["--verify-only", "--backup-dir", str(primary_dir)]) == 0
    assert mod.main(["--restore-check", "--backup-dir", str(primary_dir)]) == 0

    # Tamper audit record inside snapshot (and drop sidecar so audit check actually runs)
    snap = primary_snaps[0]
    Path(f"{snap}.sha256").unlink()
    eng = create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{snap}"))  # type: ignore[call-arg]
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS trg_audit_events_no_update"))
            conn.execute(text("UPDATE audit_events SET reason = 'corrupted'"))
    finally:
        eng.dispose()

    capsys.readouterr()
    rc_bad = mod.main(["--restore-check", "--backup-dir", str(primary_dir)])
    assert rc_bad == 1
    bad_line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert bad_line["stage"] == "audit_chain"
