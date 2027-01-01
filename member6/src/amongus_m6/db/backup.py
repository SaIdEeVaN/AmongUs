"""WAL-safe online SQLite backup, SHA-256 checksum, integrity check, and retention utilities."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DatabaseBackupResult:
    """Metadata produced by a verified SQLite online backup snapshot."""

    backup_path: Path
    checksum_path: Path
    sha256: str
    size_bytes: int
    integrity_ok: bool
    pruned_files: tuple[Path, ...]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sqlite_backup(
    backup_path: Path | str,
    *,
    checksum_path: Path | str | None = None,
) -> tuple[bool, str]:
    """Verify SHA-256 sidecar (when present) and run SQLite `PRAGMA integrity_check`."""
    target = Path(backup_path)
    if not target.exists() or not target.is_file():
        return False, "Backup file does not exist."
    if target.is_symlink():
        return False, "Backup file must not be a symlink."

    sidecar = Path(checksum_path) if checksum_path is not None else Path(f"{target}.sha256")
    if sidecar.exists():
        if sidecar.is_symlink():
            return False, "Checksum sidecar must not be a symlink."
        expected = sidecar.read_text(encoding="utf-8").strip().split()[0]
        actual = _sha256_file(target)
        if expected != actual:
            return False, "SHA-256 checksum mismatch."

    try:
        conn = sqlite3.connect(f"file:{target.resolve()}?mode=ro", uri=True)
        try:
            row = conn.execute("PRAGMA integrity_check;").fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return False, f"SQLite integrity check error: {type(exc).__name__}"

    if row is None or str(row[0]).lower() != "ok":
        return False, f"SQLite integrity check failed: {row[0] if row else 'empty'}"
    return True, "ok"


def backup_sqlite_database(
    source_path: Path | str,
    backup_dir: Path | str,
    *,
    retention: int = 30,
    prefix: str = "amongus_m6",
    now_utc: datetime | None = None,
) -> DatabaseBackupResult:
    """Create a consistent online WAL-safe SQLite backup with SHA-256 and integrity check."""
    if retention < 1:
        raise ValueError("retention must be at least 1")
    source = Path(source_path)
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(f"SQLite source database not found: {source}")
    if source.is_symlink():
        raise ValueError("SQLite source path must not be a symlink.")

    dest_dir = Path(backup_dir)
    if dest_dir.exists() and dest_dir.is_symlink():
        raise ValueError("Backup destination directory must not be a symlink.")
    dest_dir.mkdir(parents=True, exist_ok=True, mode=0o700)

    ts = (now_utc or datetime.now(UTC)).astimezone(UTC).strftime("%Y%m%dT%H%M%S_%fZ")
    final_path = dest_dir / f"{prefix}-{ts}.db"
    tmp_path = dest_dir / f".{prefix}-{ts}.db.tmp"
    checksum_path = Path(f"{final_path}.sha256")

    # Use SQLite online backup API so live WAL readers/writers are never blocked or corrupted.
    src_conn = sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True, timeout=10.0)
    dst_conn = sqlite3.connect(str(tmp_path), timeout=10.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    except Exception:
        dst_conn.close()
        src_conn.close()
        tmp_path.unlink(missing_ok=True)
        raise
    else:
        dst_conn.close()
        src_conn.close()

    integrity_ok, detail = verify_sqlite_backup(tmp_path)
    if not integrity_ok:
        tmp_path.unlink(missing_ok=True)
        raise RuntimeError(f"Backup failed integrity verification: {detail}")

    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, final_path)

    digest = _sha256_file(final_path)
    checksum_tmp = Path(f"{checksum_path}.tmp")
    checksum_tmp.write_text(f"{digest}  {final_path.name}\n", encoding="utf-8")
    os.chmod(checksum_tmp, 0o600)
    os.replace(checksum_tmp, checksum_path)

    # Prune oldest snapshots beyond retention count (along with their .sha256 sidecars).
    snapshots = sorted(dest_dir.glob(f"{prefix}-*.db"))
    pruned: list[Path] = []
    if len(snapshots) > retention:
        for old in snapshots[: len(snapshots) - retention]:
            old.unlink(missing_ok=True)
            Path(f"{old}.sha256").unlink(missing_ok=True)
            pruned.append(old)

    return DatabaseBackupResult(
        backup_path=final_path,
        checksum_path=checksum_path,
        sha256=digest,
        size_bytes=final_path.stat().st_size,
        integrity_ok=True,
        pruned_files=tuple(pruned),
    )
