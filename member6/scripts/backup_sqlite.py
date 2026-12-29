#!/usr/bin/env python3
"""Scheduled 60-second WAL-safe SQLite backup, mirror copy, and restore verification."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import sqlite3
import sys
import tempfile
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from amongus_m6.db.backup import backup_sqlite_database, verify_sqlite_backup
from amongus_m6.services.audit_service import AuditService


def _emit(payload: dict[str, Any]) -> None:
    record = {"ts": datetime.now(UTC).isoformat(), **payload}
    print(json.dumps(record, sort_keys=True), flush=True)


def _latest_snapshot(backup_dir: Path, prefix: str) -> Path | None:
    snapshots = sorted(backup_dir.glob(f"{prefix}-*.db"))
    return snapshots[-1] if snapshots else None


def _mirror_snapshot(
    *,
    backup_path: Path,
    checksum_path: Path,
    secondary_dir: Path,
    prefix: str,
    retention: int,
) -> dict[str, Any]:
    if secondary_dir.exists() and secondary_dir.is_symlink():
        raise ValueError("Secondary backup directory must not be a symlink.")
    secondary_dir.mkdir(parents=True, exist_ok=True, mode=0o700)

    dst_db = secondary_dir / backup_path.name
    dst_sha = secondary_dir / checksum_path.name
    tmp_db = secondary_dir / f".{backup_path.name}.tmp"
    tmp_sha = secondary_dir / f".{checksum_path.name}.tmp"

    shutil.copyfile(backup_path, tmp_db)
    os.chmod(tmp_db, 0o600)
    os.replace(tmp_db, dst_db)

    shutil.copyfile(checksum_path, tmp_sha)
    os.chmod(tmp_sha, 0o600)
    os.replace(tmp_sha, dst_sha)

    ok, detail = verify_sqlite_backup(dst_db, checksum_path=dst_sha)
    if not ok:
        raise RuntimeError(f"Secondary backup verification failed: {detail}")

    snapshots = sorted(secondary_dir.glob(f"{prefix}-*.db"))
    pruned = 0
    if len(snapshots) > retention:
        for old in snapshots[: len(snapshots) - retention]:
            old.unlink(missing_ok=True)
            Path(f"{old}.sha256").unlink(missing_ok=True)
            pruned += 1

    return {"secondary_path": str(dst_db), "secondary_ok": True, "secondary_pruned": pruned}


def run_restore_check(snapshot_path: Path) -> tuple[bool, dict[str, Any]]:
    """Restore snapshot to an isolated temp dir and verify DB integrity + audit hash chains."""
    ok, detail = verify_sqlite_backup(snapshot_path)
    if not ok:
        return False, {"status": "failed", "stage": "checksum_or_pragma", "detail": detail}

    with tempfile.TemporaryDirectory(prefix="amongus_restore_check_") as tmp:
        restored = Path(tmp) / snapshot_path.name
        src_conn = sqlite3.connect(
            f"file:{snapshot_path.resolve()}?mode=ro", uri=True, timeout=10.0
        )
        dst_conn = sqlite3.connect(str(restored), timeout=10.0)
        try:
            src_conn.backup(dst_conn)
            dst_conn.commit()
        finally:
            dst_conn.close()
            src_conn.close()

        restored_ok, restored_detail = verify_sqlite_backup(restored)
        if not restored_ok:
            return False, {
                "status": "failed",
                "stage": "restored_pragma",
                "detail": restored_detail,
            }

        engine = create_engine(f"sqlite:///{restored}", future=True)
        try:
            tables = set(inspect(engine).get_table_names())
            ledger_rows = 0
            chain_results: list[dict[str, Any]] = []
            with Session(engine) as session:
                if "score_transactions" in tables:
                    ledger_rows = int(
                        session.execute(
                            text("SELECT COUNT(*) FROM score_transactions")
                        ).scalar_one()
                    )
                if "audit_events" in tables:
                    event_ids = [
                        str(r[0])
                        for r in session.execute(
                            text("SELECT DISTINCT event_id FROM audit_events ORDER BY event_id")
                        ).all()
                    ]
                    for eid in event_ids:
                        check = AuditService.verify_chain(session, event_id=eid, limit=None)
                        chain_results.append(
                            {
                                "event_id": check.event_id,
                                "event_count": check.event_count,
                                "valid": check.valid,
                                "broken_audit_id": check.broken_audit_id,
                            }
                        )
                        if not check.valid:
                            return False, {
                                "status": "failed",
                                "stage": "audit_chain",
                                "snapshot": str(snapshot_path),
                                "ledger_rows": ledger_rows,
                                "chains": chain_results,
                            }
            return True, {
                "status": "ok",
                "snapshot": str(snapshot_path),
                "tables": sorted(tables),
                "ledger_rows": ledger_rows,
                "chains": chain_results,
            }
        finally:
            engine.dispose()


def _run_one_backup(args: argparse.Namespace) -> int:
    result = backup_sqlite_database(
        args.db,
        args.backup_dir,
        retention=args.retention,
        prefix=args.prefix,
    )
    payload: dict[str, Any] = {
        "event": "backup_completed",
        "backup_path": str(result.backup_path),
        "checksum_path": str(result.checksum_path),
        "sha256": result.sha256,
        "size_bytes": result.size_bytes,
        "integrity_ok": result.integrity_ok,
        "pruned_count": len(result.pruned_files),
    }
    if args.secondary_dir is not None:
        payload.update(
            _mirror_snapshot(
                backup_path=result.backup_path,
                checksum_path=result.checksum_path,
                secondary_dir=Path(args.secondary_dir),
                prefix=args.prefix,
                retention=args.retention,
            )
        )
    if args.restore_check:
        ok, report = run_restore_check(result.backup_path)
        payload["restore_check"] = report
        if not ok:
            _emit({"event": "restore_check_failed", **payload})
            return 1
    _emit(payload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="WAL-safe 60-second SQLite backup and restore verification tool."
    )
    parser.add_argument("--db", default="./data/amongus_m6.db", help="Source SQLite DB path")
    parser.add_argument(
        "--backup-dir", default="./data/backups", help="Primary backup destination directory"
    )
    parser.add_argument(
        "--secondary-dir",
        default=None,
        help="Optional secondary/USB mirror directory verified with SHA-256",
    )
    parser.add_argument("--prefix", default="amongus_m6", help="Snapshot filename prefix")
    parser.add_argument(
        "--retention",
        type=int,
        default=60,
        help="Snapshots to keep per backup directory (default: 60 = 1h at 60s interval)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Run one backup snapshot and exit")
    mode.add_argument("--loop", action="store_true", help="Run continuous snapshots on --interval")
    mode.add_argument(
        "--verify-only",
        action="store_true",
        help="Verify latest snapshot checksum and PRAGMA integrity_check",
    )
    mode.add_argument(
        "--restore-check",
        action="store_true",
        help="Restore latest snapshot to temp dir and verify integrity + audit hash chains",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=60.0,
        help="Seconds between snapshots in --loop mode (default: 60)",
    )
    parser.add_argument(
        "--verify-after-backup",
        action="store_true",
        help="Run full restore + audit-chain check after every backup in --once/--loop mode",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.retention < 1:
        _emit({"event": "error", "detail": "--retention must be >= 1"})
        return 2
    if args.interval <= 0:
        _emit({"event": "error", "detail": "--interval must be > 0"})
        return 2

    backup_dir = Path(args.backup_dir)

    if args.verify_only:
        latest = _latest_snapshot(backup_dir, args.prefix)
        if latest is None:
            _emit({"event": "verify_failed", "detail": f"No snapshots found in {backup_dir}"})
            return 1
        ok, detail = verify_sqlite_backup(latest)
        _emit({"event": "verify_completed", "snapshot": str(latest), "ok": ok, "detail": detail})
        return 0 if ok else 1

    if args.restore_check and not args.once and not args.loop:
        latest = _latest_snapshot(backup_dir, args.prefix)
        if latest is None:
            _emit(
                {"event": "restore_check_failed", "detail": f"No snapshots found in {backup_dir}"}
            )
            return 1
        ok, report = run_restore_check(latest)
        _emit({"event": "restore_check_completed", **report})
        return 0 if ok else 1

    # Normalize flag so _run_one_backup runs restore-check when explicitly requested.
    args.restore_check = bool(args.verify_after_backup)

    if not args.loop:
        try:
            return _run_one_backup(args)
        except Exception as exc:
            _emit({"event": "backup_failed", "error_class": type(exc).__name__, "detail": str(exc)})
            return 1

    stop_event = threading.Event()

    def _handle_stop(_signum: int, _frame: Any) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    _emit(
        {
            "event": "backup_loop_started",
            "db": args.db,
            "backup_dir": args.backup_dir,
            "interval_seconds": args.interval,
            "retention": args.retention,
        }
    )
    while not stop_event.is_set():
        try:
            _run_one_backup(args)
        except Exception as exc:
            _emit({"event": "backup_failed", "error_class": type(exc).__name__, "detail": str(exc)})
        stop_event.wait(args.interval)
    _emit({"event": "backup_loop_stopped"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
