"""Locust load-test scenario for Among Us Live Member 6 (150 concurrent participants).

Run against a staging/benchmark instance (requires `pip install locust`):
    locust -f load_tests/locustfile.py --host http://127.0.0.1:8000 \
        --users 150 --spawn-rate 25 --run-time 60s --headless
"""

from __future__ import annotations

import io
import itertools
import random
import uuid
import zipfile

from locust import HttpUser, between, task

EVENT_ID = "evt-load-15"
ROUND_ID = "round-2"
_USER_COUNTER = itertools.count(0)


def _sample_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("orbit_mart/billing.py", b"def calc(x):\n    return x\n")
    return buf.getvalue()


_SAMPLE_ZIP_BYTES = _sample_zip()


class ParticipantUser(HttpUser):
    """Simulates one authenticated team member (2 users per team -> 75 teams = 150 users)."""

    wait_time = between(0.2, 0.8)

    def on_start(self) -> None:
        idx = next(_USER_COUNTER)
        team_num = (idx % 75) + 1
        member_num = 1 if (idx // 75) % 2 == 0 else 2
        self.team_id = f"team-{team_num:02d}"
        self.token = f"tok-{self.team_id}-m{member_num}"
        self.headers = {"Authorization": f"Bearer {self.token}"}
        self.last_job_id: str | None = None
        self.voted = False

    @task(5)
    def view_public_leaderboard(self) -> None:
        self.client.get(
            f"/api/v1/leaderboards/teams?event_id={EVENT_ID}&page=1&page_size=25",
            headers=self.headers,
            name="GET /leaderboards/teams",
        )

    @task(2)
    def view_zone_leaderboard(self) -> None:
        self.client.get(
            f"/api/v1/leaderboards/zones?event_id={EVENT_ID}",
            headers=self.headers,
            name="GET /leaderboards/zones",
        )

    @task(3)
    def view_own_score(self) -> None:
        self.client.get(
            f"/api/v1/teams/{self.team_id}/score?event_id={EVENT_ID}",
            headers=self.headers,
            name="GET /teams/{id}/score",
        )

    @task(1)
    def upload_submission(self) -> None:
        idem = f"locust-sub-{self.team_id}-{uuid.uuid4().hex[:12]}"
        payload_bytes = _SAMPLE_ZIP_BYTES
        resp = self.client.post(
            "/api/v1/submissions/upload",
            headers={**self.headers, "Idempotency-Key": idem},
            data={"round_id": ROUND_ID, "source": "ship_cli_manual"},
            files={"file": ("sub.zip", payload_bytes, "application/zip")},
            name="POST /submissions/upload",
        )
        if resp.status_code == 202:
            self.last_job_id = resp.json().get("job_id")

    @task(2)
    def poll_job(self) -> None:
        if self.last_job_id:
            self.client.get(
                f"/api/v1/jobs/{self.last_job_id}",
                headers=self.headers,
                name="GET /jobs/{id}",
            )

    @task(1)
    def cast_ballot_once(self) -> None:
        if self.voted:
            return
        self.voted = True
        self.client.post(
            f"/api/v1/rounds/{ROUND_ID}/ballots",
            headers=self.headers,
            json={
                "event_id": EVENT_ID,
                "is_skip": True,
                "idempotency_key": f"locust-bal-{self.team_id}-{uuid.uuid4().hex[:8]}",
            },
            name="POST /rounds/{id}/ballots",
        )


class AdminMonitorUser(HttpUser):
    """Simulates Judge/Admin monitoring queue metrics, audit events, and revealed rankings."""

    wait_time = between(1.0, 2.0)

    def on_start(self) -> None:
        self.headers = {"Authorization": "Bearer tok-admin"}

    @task(2)
    def queue_metrics(self) -> None:
        self.client.get(
            "/api/v1/admin/queue/metrics",
            headers=self.headers,
            name="GET /admin/queue/metrics",
        )

    @task(1)
    def audit_events(self) -> None:
        self.client.get(
            f"/api/v1/admin/audit-events?event_id={EVENT_ID}&limit=50",
            headers=self.headers,
            name="GET /admin/audit-events",
        )

    @task(1)
    def revealed_leaderboard(self) -> None:
        if random.random() < 0.5:  # noqa: S311
            self.client.get(
                f"/api/v1/leaderboards/teams/revealed?event_id={EVENT_ID}&page=1&page_size=25",
                headers=self.headers,
                name="GET /leaderboards/teams/revealed",
            )
