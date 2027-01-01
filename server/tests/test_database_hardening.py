
import os
import json
import sqlite3

import pytest

from amongus.db import Database
from amongus.main import _write_secret_file, validate_cloud_configuration


def test_database_uses_wal_full_sync_and_reports_health(tmp_path, monkeypatch):
    monkeypatch.setenv("AMONGUS_CLOUD", "1")
    monkeypatch.setenv("AMONGUS_SQLITE_SYNCHRONOUS", "FULL")
    db = Database(tmp_path / "nested" / "event.sqlite")
    try:
        info = db.diagnostics()
        assert info == {
            "journal_mode": "wal",
            "synchronous": 2,
            "foreign_keys": True,
            "quick_check": "ok",
        }
        db.execute(
            "INSERT INTO audit_log (ts, actor, kind) VALUES (1, 'test', 'created')"
        )
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute("UPDATE audit_log SET kind='changed' WHERE actor='test'")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute("DELETE FROM audit_log WHERE actor='test'")
    finally:
        db.close()


def test_database_rejects_invalid_busy_timeout(tmp_path, monkeypatch):
    monkeypatch.setenv("AMONGUS_SQLITE_BUSY_TIMEOUT_MS", "2")
    with pytest.raises(ValueError, match="SQLITE_BUSY_TIMEOUT_MS"):
        Database(tmp_path / "event.sqlite")


def test_secret_file_is_atomically_written_with_owner_only_permissions(tmp_path):
    path = tmp_path / "secrets.json"
    _write_secret_file(path, {"hmac_key": "secret", "staff": {"admin": "pw"}})
    assert path.exists()
    if os.name != "nt":
        assert path.stat().st_mode & 0o777 == 0o600
        assert not list(tmp_path.glob(".secrets-*"))


def test_cloud_configuration_fails_closed(monkeypatch, tmp_path):
    monkeypatch.setenv("AMONGUS_CLOUD", "1")
    monkeypatch.setenv("AMONGUS_DATA", str(tmp_path))
    with pytest.raises(RuntimeError, match="Unsafe cloud configuration"):
        validate_cloud_configuration(tmp_path, demo=False)


def test_cloud_configuration_accepts_single_instance_safe_baseline(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("AMONGUS_CLOUD", "1")
    monkeypatch.setenv("AMONGUS_DATA", str(tmp_path))
    monkeypatch.setenv("AMONGUS_PUBLIC", "1")
    monkeypatch.setenv("AMONGUS_TRUST_PROXY", "1")
    monkeypatch.setenv("AMONGUS_GUARD", "1")
    monkeypatch.setenv("AMONGUS_API_DOCS", "0")
    monkeypatch.setenv("AMONGUS_RUNNER", "docker")
    monkeypatch.setenv("AMONGUS_STANDBY_DIR", str(tmp_path / "standby"))
    validate_cloud_configuration(tmp_path, demo=False)


def test_readiness_endpoint_reports_storage_health(tmp_path):
    from fastapi.testclient import TestClient
    from conftest import PACK, fake_scorer
    from amongus.main import create_app
    from amongus.pack import Pack

    pack = Pack(PACK)
    app = create_app(
        data_dir=tmp_path,
        pack_dir=PACK,
        demo=False,
        scorer=fake_scorer(pack),
        inline_scoring=True,
        start_loops=False,
    )
    try:
        with TestClient(app, client=("203.0.113.10", 43123)) as client:
            response = client.get("/api/ready")
            assert response.status_code == 200
            assert response.json()["ready"] is True
            assert response.json()["database"]["journal_mode"] == "wal"
    finally:
        app.state.game.pool.shutdown(wait=False, cancel_futures=True)
        app.state.game.db.close()


def test_load_secrets_fails_if_existing_file_permissions_cannot_be_secured(
    tmp_path, monkeypatch
):
    from amongus import main

    path = tmp_path / "secrets.json"
    path.write_text(
        json.dumps(
            {
                "hmac_key": "secret",
                "staff": {
                    name: "password" for name in main.staff_names()
                },
            }
        ),
        encoding="utf-8",
    )

    def fail_permissions(fd, target):
        raise OSError("permission denied")

    monkeypatch.setattr(main, "owner_only", fail_permissions)

    with pytest.raises(OSError, match="permission denied"):
        main.load_secrets(tmp_path, demo=False)
