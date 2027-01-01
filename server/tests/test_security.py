"""Tests for Event Security Mode monitoring, deduplication, WS auth presence, and admin dismissal."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from amongus.main import create_app


class Clock:
    def __init__(self, start=1_700_000_000.0):
        self.t = start

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


class SecurityMonitoringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clock = Clock()
        self.app = create_app(
            data_dir=Path(self.tmp.name),
            demo=False,
            lite=True,
            now=self.clock,
            start_loops=False,
        )
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.app.state.game.db.close)
        self.client = TestClient(self.app)
        secrets = self.app.state.secrets["staff"]

        r = self.client.post("/api/staff/login", json={"username": "admin", "password": secrets["admin"]})
        self.assertEqual(r.status_code, 200)
        self.admin = {"Authorization": f"Bearer {r.json()['token']}"}

        r = self.client.post("/api/staff/login", json={"username": "mod1", "password": secrets["mod1"]})
        self.assertEqual(r.status_code, 200)
        self.mod = {"Authorization": f"Bearer {r.json()['token']}"}

        # Open registration on the fresh non-demo event, then register and log in one team
        self.assertEqual(
            self.client.post("/api/admin/registration", json={"open": True}, headers=self.admin).status_code, 200
        )
        r = self.client.post(
            "/api/register",
            json={
                "name": "Orion Crew",
                "members": ["Alice", "Bob"],
                "college_1": "Alpha Tech",
                "college_2": "Alpha Tech",
                "emails": ["orion@example.com"],
                "phone": "9876543210",
                "consent": True,
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        creds = r.json()
        self.team_id = creds["team"]["id"]
        r = self.client.post("/api/login", json={"code": self.team_id, "pin": creds["pin"]})
        self.assertEqual(r.status_code, 200)
        self.team_token = r.json()["token"]
        self.team_hdr = {"Authorization": f"Bearer {self.team_token}"}

    def tearDown(self):
        pass

    def test_security_event_persists_deduplicates_and_upgrades_burst(self):
        # window_blur followed quickly by fullscreen_exit should collapse into 1 alert upgraded to fullscreen_exit.
        r1 = self.client.post(
            "/api/security/event",
            json={"kind": "window_blur", "detail": "focus lost"},
            headers=self.team_hdr,
        )
        self.assertEqual(r1.status_code, 200)
        self.assertTrue(r1.json()["recorded"])

        self.clock.advance(0.2)
        r2 = self.client.post(
            "/api/security/event",
            json={"kind": "fullscreen_exit", "detail": "esc pressed"},
            headers=self.team_hdr,
        )
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json()["upgraded"])

        # Trailing lower-priority event inside burst window is suppressed.
        self.clock.advance(0.5)
        r3 = self.client.post(
            "/api/security/event",
            json={"kind": "tab_hidden", "detail": "hidden"},
            headers=self.team_hdr,
        )
        self.assertEqual(r3.status_code, 200)
        self.assertTrue(r3.json()["deduplicated"])

        # Same kind within 10s is suppressed.
        self.clock.advance(5.0)
        r4 = self.client.post(
            "/api/security/event",
            json={"kind": "fullscreen_exit", "detail": "again"},
            headers=self.team_hdr,
        )
        self.assertEqual(r4.status_code, 200)
        self.assertTrue(r4.json()["deduplicated"])

        # After dedup window elapses, a new violation records cleanly.
        self.clock.advance(12.0)
        r5 = self.client.post(
            "/api/security/event",
            json={"kind": "tab_hidden", "detail": "alt tab"},
            headers=self.team_hdr,
        )
        self.assertEqual(r5.status_code, 200)
        self.assertTrue(r5.json()["recorded"])

        # Admin sees 2 deduplicated events with full team info, zero role/pin leakage.
        ov = self.client.get("/api/admin/security", headers=self.admin)
        self.assertEqual(ov.status_code, 200)
        body = ov.json()
        self.assertEqual(body["summary"]["active_events"], 2)
        self.assertEqual(body["summary"]["flagged_teams"], 1)
        self.assertEqual(len(body["events"]), 2)
        self.assertEqual(body["events"][0]["kind"], "tab_hidden")
        self.assertEqual(body["events"][1]["kind"], "fullscreen_exit")
        self.assertEqual(body["events"][0]["team_id"], self.team_id)
        self.assertEqual(body["events"][0]["team_name"], "Orion Crew")
        self.assertNotIn("pin", body["events"][0])
        self.assertNotIn("role", body["events"][0])

    def test_authorization_and_dismiss(self):
        r = self.client.post(
            "/api/security/event",
            json={"kind": "fullscreen_exit", "detail": "test"},
            headers=self.team_hdr,
        )
        event_id = r.json()["event_id"]

        # Teams and moderators cannot read or dismiss admin security alerts.
        self.assertEqual(self.client.get("/api/admin/security", headers=self.team_hdr).status_code, 403)
        self.assertEqual(self.client.get("/api/admin/security", headers=self.mod).status_code, 403)
        self.assertEqual(
            self.client.post(f"/api/admin/security/{event_id}/dismiss", headers=self.mod).status_code, 403
        )

        # Unknown event kinds rejected.
        self.assertEqual(
            self.client.post("/api/security/event", json={"kind": "invalid"}, headers=self.team_hdr).status_code, 400
        )

        # Admin dismiss updates DB and totals.
        d = self.client.post(f"/api/admin/security/{event_id}/dismiss", headers=self.admin)
        self.assertEqual(d.status_code, 200)
        ov = self.client.get("/api/admin/security", headers=self.admin).json()
        self.assertEqual(ov["summary"]["active_events"], 0)
        self.assertEqual(ov["summary"]["dismissed_events"], 1)
        self.assertEqual(ov["totals_by_team"][0]["total_count"], 1)
        self.assertEqual(ov["totals_by_team"][0]["active_count"], 0)

    def test_disabled_after_event_finished(self):
        self.app.state.game.db.execute("UPDATE event SET status = 'finished' WHERE id = 1")
        r = self.client.post(
            "/api/security/event",
            json={"kind": "fullscreen_exit", "detail": "after end"},
            headers=self.team_hdr,
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["recorded"])
        self.assertFalse(r.json()["monitoring_active"])
        ov = self.client.get("/api/admin/security", headers=self.admin).json()
        self.assertFalse(ov["monitoring_active"])
        self.assertEqual(ov["summary"]["total_events"], 0)

    def test_ws_auth_presence_tracking_without_secret_leakage(self):
        with self.client.websocket_connect("/ws") as ws:
            hello = ws.receive_json()
            self.assertEqual(hello["t"], "hello")
            self.assertNotIn("role", hello)
            ws.send_json({"t": "auth", "token": self.team_token})
            ack = ws.receive_json()
            self.assertEqual(ack["t"], "auth_ok")
            self.assertNotIn("role", ack)
            self.assertIn(self.team_id, self.app.state.hub.online_team_ids())

            ov = self.client.get("/api/admin/security", headers=self.admin).json()
            self.assertEqual(ov["summary"]["online_teams"], 1)

            ws.send_json({"t": "unauth"})
        self.assertNotIn(self.team_id, self.app.state.hub.online_team_ids())
