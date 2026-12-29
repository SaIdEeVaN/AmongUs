"""Integration tests for authenticated ZIP upload, durable queueing, restart, and auditing."""

from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.container import AppContainer, build_container
from amongus_m6.core.errors import ConflictError, ForbiddenError
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import GameRound, Team
from amongus_m6.domain.enums import (
    JobPriorityLane,
    JobStatus,
    OrbitMartModule,
    RoundPhase,
    SkillTier,
    SubmissionSource,
    SubmissionStatus,
    TeamRole,
    TeamStatus,
)
from amongus_m6.integrations.mocks import (
    MockIdentityAndTeamAdapter,
    MockRoundLifecycleAdapter,
    MockTestManifestAdapter,
)
from amongus_m6.integrations.ports import TestManifest
from amongus_m6.main import create_app
from amongus_m6.queue.db_queue import DbQueueAdapter
from amongus_m6.repositories import SubmissionRepository
from amongus_m6.services import AuditService

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_T0 = datetime(2026, 12, 27, 14, 0, 0, tzinfo=UTC)
_SHA = "e" * 64


def _zip_bytes(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _seed_container(tmp_path: Path, *, max_queue_depth: int = 50) -> tuple[AppContainer, Path]:
    db_path = tmp_path / "subs.db"
    db_url = f"sqlite:///{db_path}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="testing",
        database_url=db_url,
        staging_dir=str(tmp_path / "staging"),
        max_upload_bytes=32 * 1024,
        max_request_body_bytes=64 * 1024,
        max_uncompressed_bytes=128 * 1024,
        max_zip_file_bytes=64 * 1024,
        max_queue_depth=max_queue_depth,
    )
    built = build_container(settings, clock=FixedClock(_T0))

    assert isinstance(built.member_1_identity, MockIdentityAndTeamAdapter)
    built.member_1_identity.register_team(
        Team(
            team_id="team-01",
            event_id="evt-2026",
            zone_id="zone-1",
            team_code="OM-01",
            team_name="Alpha",
            skill_tier=SkillTier.ADVANCED,
            role=TeamRole.CREWMATE,
            status=TeamStatus.ACTIVE,
            registered_at_utc=_T0,
        )
    )
    built.member_1_identity.register_team(
        Team(
            team_id="team-02",
            event_id="evt-2026",
            zone_id="zone-1",
            team_code="OM-02",
            team_name="Beta",
            skill_tier=SkillTier.INTERMEDIATE,
            role=TeamRole.CREWMATE,
            status=TeamStatus.ACTIVE,
            registered_at_utc=_T0,
        )
    )
    built.member_1_identity.register_session(
        "tok-team-01",
        AuthPrincipal(
            subject_id="p-01",
            role=PrincipalRole.TEAM_CREWMATE,
            team_id="team-01",
            zone_id="zone-1",
        ),
    )
    built.member_1_identity.register_session(
        "tok-team-02",
        AuthPrincipal(
            subject_id="p-02",
            role=PrincipalRole.TEAM_CREWMATE,
            team_id="team-02",
            zone_id="zone-1",
        ),
    )
    built.member_1_identity.register_session(
        "tok-admin",
        AuthPrincipal(subject_id="admin-1", role=PrincipalRole.ADMIN),
    )

    assert isinstance(built.member_2_round, MockRoundLifecycleAdapter)
    built.member_2_round.register_round(
        GameRound(
            round_id="round-1",
            event_id="evt-2026",
            round_number=1,
            title="System Boot",
            phase=RoundPhase.ACTIVE_CODING,
            started_at_utc=_T0,
            hard_stop_at_utc=_T0 + timedelta(minutes=22),
            voting_open_at_utc=_T0 + timedelta(minutes=27, seconds=30),
            voting_close_at_utc=_T0 + timedelta(minutes=29),
            round_end_at_utc=_T0 + timedelta(minutes=30),
        )
    )
    assert isinstance(built.member_5_manifest, MockTestManifestAdapter)
    built.member_5_manifest.register_manifest(
        TestManifest(
            manifest_version="r1-v1",
            round_id="round-1",
            sha256=_SHA,
            modules=(OrbitMartModule.BILLING, OrbitMartModule.INVENTORY),
            allowlist_paths=("orbit_mart/billing.py", "orbit_mart/inventory.py"),
        )
    )
    return built, db_path


def test_http_upload_auth_dedupe_isolation_cancel_and_restart_survival(tmp_path: Path) -> None:
    built, db_path = _seed_container(tmp_path)
    app = create_app(container=built)
    valid_zip = _zip_bytes({"orbit_mart/billing.py": b"def calc(x): return x + 1\n"})
    try:
        with TestClient(app) as client:
            # Missing token -> 401
            unauth = client.post(
                "/api/v1/submissions/upload",
                headers={"Idempotency-Key": "sub-unauth-001"},
                data={"round_id": "round-1", "source": "ship_cli_manual"},
                files={"file": ("sub.zip", valid_zip, "application/zip")},
            )
            assert unauth.status_code == 401

            # Unsafe traversal zip -> 422 + audit rejection recorded
            evil_zip = _zip_bytes({"../evil.py": b"import os\n"})
            bad = client.post(
                "/api/v1/submissions/upload",
                headers={
                    "Authorization": "Bearer tok-team-01",
                    "Idempotency-Key": "sub-evil-001",
                },
                data={"round_id": "round-1", "source": "ship_cli_manual"},
                files={"file": ("evil.zip", evil_zip, "application/zip")},
            )
            assert bad.status_code == 422
            assert bad.json()["code"] == "PATH_TRAVERSAL"

            # Valid manual upload -> 202 queued
            ok = client.post(
                "/api/v1/submissions/upload",
                headers={
                    "Authorization": "Bearer tok-team-01",
                    "Idempotency-Key": "sub-ok-001",
                },
                data={"round_id": "round-1", "source": "ship_cli_manual"},
                files={"file": ("sub.zip", valid_zip, "application/zip")},
            )
            assert ok.status_code == 202
            body = ok.json()
            sub_id = body["submission_id"]
            job_id = body["job_id"]
            assert body["status"] == "queued"
            assert body["priority_lane"] == "standard_submission"

            # Staged archive exists unextracted inside staging root (no extracted .py on host!)
            assert built.archive_store.exists(
                event_id="evt-2026", round_id="round-1", submission_id=sub_id
            )
            assert not list((tmp_path / "staging").rglob("billing.py"))

            # Duplicate idempotency key returns same submission & job (never creates 2nd job)
            dup_idem = client.post(
                "/api/v1/submissions/upload",
                headers={
                    "Authorization": "Bearer tok-team-01",
                    "Idempotency-Key": "sub-ok-001",
                },
                data={"round_id": "round-1", "source": "ship_cli_manual"},
                files={"file": ("sub.zip", valid_zip, "application/zip")},
            )
            assert dup_idem.status_code == 202
            assert dup_idem.json()["submission_id"] == sub_id
            assert dup_idem.json()["job_id"] == job_id

            # Duplicate identical archive with NEW idempotency key also reuses existing job
            dup_hash = client.post(
                "/api/v1/submissions/upload",
                headers={
                    "Authorization": "Bearer tok-team-01",
                    "Idempotency-Key": "sub-ok-002",
                },
                data={"round_id": "round-1", "source": "ship_cli_manual"},
                files={"file": ("sub.zip", valid_zip, "application/zip")},
            )
            assert dup_hash.status_code == 202
            assert dup_hash.json()["job_id"] == job_id

            # Cross-team read forbidden
            cross = client.get(
                f"/api/v1/submissions/{sub_id}",
                headers={"Authorization": "Bearer tok-team-02"},
            )
            assert cross.status_code == 403

            # Admin can inspect job status
            job_resp = client.get(
                f"/api/v1/jobs/{job_id}",
                headers={"Authorization": "Bearer tok-admin"},
            )
            assert job_resp.status_code == 200
            assert job_resp.json()["status"] == "pending"

            # Reactor check gets priority lane
            reactor_zip = _zip_bytes({"orbit_mart/inventory.py": b"def fix(): return True\n"})
            rx = client.post(
                "/api/v1/submissions/upload",
                headers={
                    "Authorization": "Bearer tok-team-01",
                    "Idempotency-Key": "sub-rx-001",
                },
                data={
                    "round_id": "round-1",
                    "source": "team_portal",
                    "is_reactor_check": "true",
                },
                files={"file": ("rx.zip", reactor_zip, "application/zip")},
            )
            assert rx.status_code == 202
            assert rx.json()["priority_lane"] == JobPriorityLane.REACTOR_FIX.value
            rx_sub_id = rx.json()["submission_id"]

            # Team cancels its queued Reactor submission cleanly
            cancelled = client.post(
                f"/api/v1/submissions/{rx_sub_id}/cancel",
                headers={"Authorization": "Bearer tok-team-01"},
                json={"reason": "Replacing with updated fix"},
            )
            assert cancelled.status_code == 200
            assert cancelled.json()["status"] == SubmissionStatus.CANCELLED.value
    finally:
        built.dispose()

    # Restart simulation: reopen fresh container against same DB file and staging dir.
    reopened = build_container(
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env="testing",
            database_url=f"sqlite:///{db_path}",
            staging_dir=str(tmp_path / "staging"),
        ),
        clock=FixedClock(_T0),
    )
    try:
        queue_health = reopened.queue.health_check()
        assert queue_health.reachable is True
        assert queue_health.pending_depth == 1  # sub-ok survives; cancelled rx is excluded

        with reopened.db.read_session() as session:
            loaded = SubmissionRepository(session).get_submission(sub_id)
            assert loaded is not None and loaded.status == SubmissionStatus.QUEUED
            chain = AuditService.verify_chain(session, event_id="evt-2026")
            assert chain.valid is True
            assert chain.event_count >= 4
    finally:
        reopened.dispose()


def test_state_machine_auto_hard_stop_and_lease_recovery(tmp_path: Path) -> None:
    built, _ = _seed_container(tmp_path)
    try:
        auto_zip = _zip_bytes({"orbit_mart/billing.py": b"x = 42\n"})
        res = built.submissions.submit_archive(
            session_token="tok-team-01",
            round_id="round-1",
            source=SubmissionSource.SHIP_CLI_AUTO_HARD_STOP,
            idempotency_key="auto-sub-001",
            archive_bytes=auto_zip,
        )
        assert res.job.priority_lane == JobPriorityLane.ROUND_END_BATCH

        # Simulate worker leasing job then crashing past lease_expires_at_utc.
        with built.db.write_transaction() as session:
            SubmissionRepository(session).lease_job(
                res.job.job_id,
                worker_id="worker-1",
                lease_token="lease-crash",
                lease_expires_at_utc=_T0 + timedelta(seconds=30),
                started_at_utc=_T0,
            )

        assert isinstance(built.queue, DbQueueAdapter)
        recovered = built.queue.recover_expired_leases(now_utc=_T0 + timedelta(seconds=45))
        assert recovered == 1
        with built.db.read_session() as session:
            job = SubmissionRepository(session).get_job(res.job.job_id)
            assert job is not None and job.status == JobStatus.PENDING

        # Valid transitions: QUEUED -> RUNNING -> COMPLETED; illegal COMPLETED -> QUEUED rejected.
        built.submissions.transition_status(
            submission_id=res.submission.submission_id,
            new_status=SubmissionStatus.RUNNING,
            actor_id="worker-2",
            actor_role="service_internal",
            reason="Picked up by worker-2",
        )
        built.submissions.transition_status(
            submission_id=res.submission.submission_id,
            new_status=SubmissionStatus.COMPLETED,
            actor_id="worker-2",
            actor_role="service_internal",
            reason="All sandbox runs completed",
        )
        with pytest.raises(ConflictError, match="Illegal submission status transition"):
            built.submissions.transition_status(
                submission_id=res.submission.submission_id,
                new_status=SubmissionStatus.QUEUED,
                actor_id="worker-2",
                actor_role="service_internal",
                reason="Invalid backtrack",
            )

        with pytest.raises(ForbiddenError):
            built.submissions.cancel_submission(
                session_token="tok-team-02",
                submission_id=res.submission.submission_id,
                reason="Cross-team cancel attempt",
            )
    finally:
        built.dispose()
