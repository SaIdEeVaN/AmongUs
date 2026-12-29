"""Hash-chained tamper-evident audit_log verification (ported from member6)."""
import sqlite3

from amongus.db import Database


def test_audit_chain_empty_and_valid(tmp_path):
    db = Database(tmp_path / "event.db", now=lambda: 100.0)
    try:
        assert db.verify_audit_chain() == {
            "valid": True,
            "checked": 0,
            "legacy_unhashed": 0,
            "broken_id": None,
            "reason": None,
        }
        db.audit("admin", "start", "round:1", {"scale": 1})
        db.audit("mod-1", "vote", "zone:1", {"team": "t01"})
        db.audit("judge", "override", "team:t02", {"points": 5})

        result = db.verify_audit_chain()
        assert result["valid"] is True
        assert result["checked"] == 3
        assert result["legacy_unhashed"] == 0
        assert result["broken_id"] is None

        tail = db.verify_audit_chain(limit=2)
        assert tail["valid"] is True
        assert tail["checked"] == 2
    finally:
        db.close()


def test_audit_chain_handles_legacy_unhashed_rows_before_chain(tmp_path):
    db_path = tmp_path / "legacy.db"
    db = Database(db_path, now=lambda: 200.0)
    try:
        db.execute(
            "INSERT INTO audit_log (ts, actor, kind, subject, data) VALUES (?, ?, ?, ?, ?)",
            (150.0, "old-admin", "legacy_event", None, None),
        )
        db.audit("admin", "new_event_1", "r1", {"ok": True})
        db.audit("admin", "new_event_2", "r2", {"ok": True})

        res = db.verify_audit_chain()
        assert res["valid"] is True
        assert res["legacy_unhashed"] == 1
        assert res["checked"] == 2
    finally:
        db.close()


def test_audit_chain_detects_payload_tampering(tmp_path):
    db_path = tmp_path / "tamper.db"
    db = Database(db_path, now=lambda: 300.0)
    try:
        db.audit("admin", "e1", "s1", {"v": 1})
        db.audit("admin", "e2", "s2", {"v": 2})
        db.audit("admin", "e3", "s3", {"v": 3})
        rows = db.query("SELECT id FROM audit_log ORDER BY id ASC")
        target_id = rows[1]["id"]
    finally:
        db.close()

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("DROP TRIGGER audit_no_update")
        conn.execute("UPDATE audit_log SET data = '{\"v\":999}' WHERE id = ?", (target_id,))
        conn.commit()
    finally:
        conn.close()

    db = Database(db_path, now=lambda: 300.0)
    try:
        res = db.verify_audit_chain()
        assert res["valid"] is False
        assert res["broken_id"] == target_id
        assert res["reason"] == "entry_hash mismatch"
    finally:
        db.close()


def test_audit_chain_detects_prev_hash_tampering(tmp_path):
    db_path = tmp_path / "link.db"
    db = Database(db_path, now=lambda: 400.0)
    try:
        db.audit("admin", "e1", "s1", {"v": 1})
        db.audit("admin", "e2", "s2", {"v": 2})
        rows = db.query("SELECT id FROM audit_log ORDER BY id ASC")
        second_id = rows[1]["id"]
    finally:
        db.close()

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("DROP TRIGGER audit_no_update")
        conn.execute("UPDATE audit_log SET prev_hash = 'deadbeef' WHERE id = ?", (second_id,))
        conn.commit()
    finally:
        conn.close()

    db = Database(db_path, now=lambda: 400.0)
    try:
        res = db.verify_audit_chain()
        assert res["valid"] is False
        assert res["broken_id"] == second_id
        assert res["reason"] == "prev_hash mismatch"
    finally:
        db.close()


def test_admin_audit_verify_endpoint(world):
    # Unauthenticated and team callers must be rejected.
    assert world.client.get("/api/admin/audit/verify").status_code in (401, 403)
    assert world.get(world.team("T01"), "/api/admin/audit/verify").status_code == 403

    world.game.db.audit("admin", "check", "event:1", {"phase": "test"})
    resp = world.get(world.staff("admin"), "/api/admin/audit/verify")
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is True
    assert body["checked"] >= 1
    assert body["broken_id"] is None
