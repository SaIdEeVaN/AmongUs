"""Tests for ops/sync_usb_backup.py (atomic 60s USB backup copy)."""
import hashlib
import importlib.util
import os
import sqlite3
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "ops" / "sync_usb_backup.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("sync_usb_backup", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_sqlite(path: Path, value: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT)")
        conn.execute("INSERT OR REPLACE INTO state VALUES ('label', ?)", (value,))
        conn.commit()
    return path


def test_copies_newest_backup_and_skips_unchanged_and_ignores_temp_and_secrets(tmp_path: Path):
    mod = _load_module()
    source = tmp_path / "backups"
    dest = tmp_path / "usb"
    old_db = _make_sqlite(source / "older.sqlite", "old")
    new_db = _make_sqlite(source / "event-latest.sqlite", "new")
    os.utime(old_db, (1000, 1000))
    os.utime(new_db, (2000, 2000))
    (source / ".event-partial.sqlite").write_bytes(b"half")
    (source / "secrets.json").write_text('{"hmac_key":"secret"}', encoding="utf-8")

    first = mod.copy_backup_once(source, dest)
    assert first["status"] == "copied"
    assert Path(first["source"]) == new_db
    target = dest / mod.BACKUP_NAME
    assert target.is_file()
    assert not (dest / "secrets.json").exists()
    checksum_file = dest / mod.CHECKSUM_NAME
    expected_sha = hashlib.sha256(target.read_bytes()).hexdigest()
    assert checksum_file.read_text(encoding="utf-8").startswith(expected_sha)
    with sqlite3.connect(target) as conn:
        assert conn.execute("SELECT v FROM state WHERE k = 'label'").fetchone()[0] == "new"

    second = mod.copy_backup_once(source, dest)
    assert second["status"] == "unchanged"


def test_interrupted_copy_preserves_previous_backup_and_leaves_no_temp_file(tmp_path: Path):
    mod = _load_module()
    source = tmp_path / "backups"
    dest = tmp_path / "usb"
    db = _make_sqlite(source / "event-latest.sqlite", "v1")
    assert mod.copy_backup_once(source, dest)["status"] == "copied"
    original = (dest / mod.BACKUP_NAME).read_bytes()

    _make_sqlite(db, "v2")

    def boom(src, dst):
        dst.write(src.read(512))
        raise OSError("simulated USB disconnect")

    with pytest.raises(OSError, match="simulated USB disconnect"):
        mod.copy_backup_once(source, dest, copy_fn=boom)

    assert (dest / mod.BACKUP_NAME).read_bytes() == original
    assert sorted(p.name for p in dest.iterdir()) == [mod.CHECKSUM_NAME, mod.BACKUP_NAME]


def test_corrupt_source_backup_is_rejected_without_overwriting_usb(tmp_path: Path):
    mod = _load_module()
    source = tmp_path / "backups"
    dest = tmp_path / "usb"
    db = _make_sqlite(source / "event-latest.sqlite", "good")
    assert mod.copy_backup_once(source, dest)["status"] == "copied"
    original = (dest / mod.BACKUP_NAME).read_bytes()

    db.write_bytes(b"not a valid sqlite database at all")
    with pytest.raises(mod.BackupSyncError, match="integrity check"):
        mod.copy_backup_once(source, dest)

    assert (dest / mod.BACKUP_NAME).read_bytes() == original
    assert sorted(p.name for p in dest.iterdir()) == [mod.CHECKSUM_NAME, mod.BACKUP_NAME]


def test_missing_source_returns_waiting_status_and_once_cli_succeeds(tmp_path: Path):
    mod = _load_module()
    source = tmp_path / "empty"
    dest = tmp_path / "usb"
    assert mod.copy_backup_once(source, dest)["status"] == "missing"
    assert mod.main(["--source", str(source), "--dest", str(dest), "--once"]) == 0
    assert not dest.exists()
