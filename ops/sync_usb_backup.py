#!/usr/bin/env python3
"""Copy the newest SQLite event backup to a USB folder every 60 seconds atomically.

How it prevents half-written files:
  1. Stages the copy into a hidden temp file inside the destination folder.
  2. Flushes and fsyncs the temp file to disk.
  3. Verifies SQLite integrity (PRAGMA integrity_check) on the staged copy.
  4. Replaces `event-latest.sqlite` atomically via `os.replace`.
  5. Deletes the temp file in `finally` if anything fails (e.g. USB pulled/full),
     leaving the previous good backup untouched.

Note: `secrets.json` is intentionally NOT copied to the backup USB. Keep
`secrets.json` on separately protected storage as documented in docs/RUNBOOK.md.

Usage:
  python ops/sync_usb_backup.py --source data/backups --dest E:/amongus-backup
  python ops/sync_usb_backup.py --source data/backups --dest E:/amongus-backup --once

Python 3.11+ standard library only. Works offline with no extra packages.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

BACKUP_NAME = "event-latest.sqlite"
CHECKSUM_NAME = "event-latest.sha256"
CHUNK_SIZE = 1024 * 1024


class BackupSyncError(Exception):
    """Raised when a backup cannot be read, verified, or safely published."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def find_newest_backup(source: Path) -> Path | None:
    """Return the newest non-temp SQLite backup file in source (or source itself)."""
    source = Path(source)
    if source.is_file():
        return source
    if not source.is_dir():
        return None
    candidates = [
        p for p in source.iterdir()
        if p.is_file()
        and p.suffix.lower() == ".sqlite"
        and not p.name.startswith(".")
        and not p.name.endswith(".tmp")
    ]
    if not candidates:
        return None
    # Prefer the server's canonical event-latest.sqlite if present; otherwise pick newest mtime.
    return max(candidates, key=lambda p: (p.stat().st_mtime, p.name == BACKUP_NAME))


def verify_sqlite(path: Path) -> None:
    """Verify the staged SQLite file opens cleanly and passes integrity_check."""
    try:
        with closing(sqlite3.connect(str(path))) as conn:
            result = conn.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.Error as error:
        raise BackupSyncError("SQLite integrity check failed: %s" % error) from error
    if not result or result[0] != "ok":
        raise BackupSyncError("SQLite integrity check returned %r" % (result,))


def _write_text_atomic(target: Path, text: str) -> None:
    tmp_path = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix=".tmp-", suffix=".sha256", mode="w", encoding="utf-8", delete=False) as tmp:
            tmp_path = Path(tmp.name)
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, target)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def copy_backup_once(source: Path, dest_dir: Path, *, copy_fn=None) -> dict:
    """Copy the newest backup from source to dest_dir atomically.

    Returns a status dict with keys: status ('copied', 'unchanged', 'missing'),
    source, dest, sha256, bytes.
    """
    copy_fn = copy_fn or shutil.copyfileobj
    newest = find_newest_backup(source)
    if newest is None:
        return {"status": "missing", "source": None, "dest": None, "sha256": None, "bytes": 0}

    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / BACKUP_NAME

    src_sha = sha256_file(newest)
    if target.is_file() and sha256_file(target) == src_sha:
        return {
            "status": "unchanged",
            "source": str(newest),
            "dest": str(target),
            "sha256": src_sha,
            "bytes": target.stat().st_size,
        }

    staged: Path | None = None
    try:
        with NamedTemporaryFile(dir=dest_dir, prefix=".event-usb-", suffix=".tmp", delete=False) as tmp:
            staged = Path(tmp.name)
        with newest.open("rb") as src_fh, staged.open("wb") as dst_fh:
            copy_fn(src_fh, dst_fh)
            dst_fh.flush()
            os.fsync(dst_fh.fileno())

        staged_sha = sha256_file(staged)
        if staged_sha != src_sha:
            raise BackupSyncError("Checksum changed during copy (source may have been updated or copy truncated).")
        verify_sqlite(staged)
        size = staged.stat().st_size
        os.replace(staged, target)
        staged = None
        _write_text_atomic(dest_dir / CHECKSUM_NAME, "%s  %s\n" % (staged_sha, BACKUP_NAME))
        return {
            "status": "copied",
            "source": str(newest),
            "dest": str(target),
            "sha256": staged_sha,
            "bytes": size,
        }
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def run_loop(source: Path, dest_dir: Path, *, interval: float = 60.0, once: bool = False, max_runs: int | None = None) -> int:
    print("Watching backup source: %s" % source)
    print("Destination USB folder: %s (every %gs)" % (dest_dir, interval))
    print("Reminder: secrets.json is NOT copied here; keep it on separately protected storage.")
    runs = 0
    errors = 0
    try:
        while True:
            runs += 1
            stamp = time.strftime("%H:%M:%S")
            try:
                info = copy_backup_once(source, dest_dir)
                if info["status"] == "copied":
                    print("[%s] COPIED   %s -> %s (%d bytes, sha256 %s...)" % (
                        stamp, Path(info["source"]).name, info["dest"], info["bytes"], info["sha256"][:12]
                    ))
                elif info["status"] == "unchanged":
                    print("[%s] UNCHANGED %s (already matches USB copy)" % (stamp, Path(info["source"]).name))
                else:
                    print("[%s] WAITING  no .sqlite backup found in %s yet" % (stamp, source))
            except (BackupSyncError, OSError) as error:
                errors += 1
                print("[%s] ERROR    %s (previous USB copy preserved)" % (stamp, error), file=sys.stderr)
            if once or (max_runs is not None and runs >= max_runs):
                break
            time.sleep(interval)
    except KeyboardInterrupt:
        print("Stopped.")
    return 1 if (once and errors) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Copy the newest event SQLite backup to a USB folder every 60 s atomically.")
    parser.add_argument("--source", type=Path, default=Path("data") / "backups", help="folder (or file) holding server backups (default: data/backups)")
    parser.add_argument("--dest", type=Path, required=True, help="destination USB backup folder")
    parser.add_argument("--interval", type=float, default=60.0, help="seconds between checks (default: 60)")
    parser.add_argument("--once", action="store_true", help="copy once and exit")
    args = parser.parse_args(argv)
    if args.interval < 1 and not args.once:
        print("sync-usb-backup: --interval must be at least 1 second", file=sys.stderr)
        return 2
    return run_loop(args.source, args.dest, interval=args.interval, once=args.once)


if __name__ == "__main__":
    raise SystemExit(main())
