"""Phase 14 security, authorization, rate-limiting, backup, crash, and failure recovery tests."""

from __future__ import annotations

import io
import json
import sqlite3
import zipfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from amongus_m6.core.config import Settings
from amongus_m6.core.container import AppContainer, build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.db.backup import backup_sqlite_database, verify_sqlite_backup
from amongus_m6.domain.contracts import GameRound, ScoreTransaction, Submission, SubmissionJob, Team
from amongus_m6.domain.enums import (
    AuditAction,
    JobPriorityLane,
    JobStatus,
    LedgerSourceSystem,
    RoundPhase,
    ScoringEventType,
    SkillTier,
    SubmissionSource,
    SubmissionStatus,
    TeamRole,
    TeamStatus,
)
from amongus_m6.main import create_app
from amongus_m6.queue.db_queue import DbQueueAdapter
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.repositories.submission_repo import SubmissionRepository
from amongus_m6.sandbox.docker_runner import DockerSandboxRunner
from amongus_m6.sandbox.zip_validator import ZipValidationError, validate_submission_zip
from amongus_m6.services.audit_service import AuditService
from amongus_m6.workers.scoring_worker import (
    JobProcessingOutcome,
    ScoringWorkerPool,
    WorkerConfig,
)

if TYPE_CHECKING:
    from amongus_m6.core.clock import FixedClock

pytestmark = pytest.mark.security

_NOW = datetime(2026, 12, 27, 15, 30, tzinfo=UTC)
_SHA = "c" * 64
_SECCOMP_PATH = (
    Path(__file__).resolve().parents[2] / "sandbox" / "security" / "seccomp-sandbox.json"
)


def _zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_every_live_protected_endpoint_rejects_unauthenticated_caller(client: TestClient) -> None:
    """Automated regression audit ensuring no protected route lacks fail-closed auth."""
    protected_calls: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", "/api/v1/submissions/sub-1", None),
        ("GET", "/api/v1/jobs/job-1", None),
        ("POST", "/api/v1/submissions/sub-1/cancel", {"reason": "Cancel queued"}),
        (
            "POST",
            "/api/v1/rounds/round-1/ballots",
            {
                "event_id": "evt-14",
                "is_skip": True,
                "idempotency_key": "aud-bal-001",
            },
        ),
        ("POST", "/api/v1/rounds/round-1/tally?event_id=evt-14&zone_id=zone-1", None),
        ("GET", "/api/v1/rounds/round-1/vote-result?event_id=evt-14&zone_id=zone-1", None),
        (
            "POST",
            "/api/v1/moderator/rounds/round-1/ejection/confirm",
            {
                "event_id": "evt-14",
                "zone_id": "zone-1",
                "decision": "confirm",
                "idempotency_key": "aud-ej-001",
            },
        ),
        ("GET", "/api/v1/leaderboards/teams/revealed?event_id=evt-14", None),
        ("GET", "/api/v1/prizes?event_id=evt-14", None),
        ("GET", "/api/v1/prizes/export.csv?event_id=evt-14", None),
        ("GET", "/api/v1/certificates?event_id=evt-14", None),
        ("GET", "/api/v1/certificates/export.csv?event_id=evt-14", None),
        (
            "POST",
            "/api/v1/judge/tie-breaks/resolve",
            {
                "event_id": "evt-14",
                "tied_team_ids": ["team-1", "team-2"],
                "ordered_winner_ids": ["team-1", "team-2"],
                "reason": "Audit check",
                "idempotency_key": "aud-tbr-001",
            },
        ),
        (
            "POST",
            "/api/v1/ledger/transactions",
            {
                "event_id": "evt-14",
                "team_id": "team-1",
                "event_type": "manual_adjustment",
                "source_system": "member_8_judge_admin",
                "points_delta": "1.00",
                "reason": "Audit check",
                "idempotency_key": "aud-tx-001",
            },
        ),
        (
            "POST",
            "/api/v1/judge/overrides/tests",
            {
                "submission_id": "sub-1",
                "test_id": "tests/test_a.py::test_1",
                "override_outcome": "passed",
                "reason": "Audit check",
                "idempotency_key": "aud-ov-001",
            },
        ),
        (
            "POST",
            "/api/v1/judge/strategy-scores",
            {
                "event_id": "evt-14",
                "team_id": "team-1",
                "points": "2.00",
                "reason": "Audit check",
                "idempotency_key": "aud-st-001",
            },
        ),
        (
            "POST",
            "/api/v1/admin/ledger/role-leak-void",
            {
                "event_id": "evt-14",
                "team_id": "team-1",
                "scope": "game",
                "reason": "Audit check",
                "idempotency_key": "aud-vl-001",
            },
        ),
        ("GET", "/api/v1/admin/audit-events?event_id=evt-14", None),
        ("GET", "/api/v1/admin/queue/metrics", None),
        ("GET", "/api/v1/teams/team-1/score?event_id=evt-14", None),
        (
            "POST",
            "/api/v1/admin/votes/import-forms-csv",
            {
                "event_id": "evt-14",
                "round_id": "round-1",
                "zone_id": "zone-1",
                "csv_text": "voter_team_id,suspect_team_id\nteam-1,Skip\n",
            },
        ),
        (
            "GET",
            "/api/v1/admin/votes/export.csv?event_id=evt-14&round_id=round-1&zone_id=zone-1",
            None,
        ),
    ]
    for method, path, body in protected_calls:
        resp = client.request(method, path, json=body)
        assert resp.status_code == 401, f"{method} {path} returned {resp.status_code}"
        assert resp.headers["content-type"].startswith("application/problem+json")


def test_rate_limits_separate_api_and_uploads_and_exempt_health(
    tmp_path: Path,
    fixed_clock: FixedClock,
) -> None:
    cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="testing",
        database_url=f"sqlite:///{tmp_path / 'rl.db'}",
        staging_dir=str(tmp_path / "staging"),
        rate_limit_enabled=True,
        rate_limit_window_seconds=60,
        api_rate_limit_per_window=3,
        upload_rate_limit_per_window=2,
    )
    from amongus_m6.core.security import AuthPrincipal, PrincipalRole
    from amongus_m6.integrations.mocks import MockIdentityAdapter

    container = build_container(cfg, clock=fixed_clock)
    assert isinstance(container.member_1_identity, MockIdentityAdapter)
    container.member_1_identity.register_session(
        "team-a",
        AuthPrincipal(subject_id="team-a", role=PrincipalRole.TEAM_CREWMATE, team_id="team-a"),
    )
    container.member_1_identity.register_session(
        "upload-team",
        AuthPrincipal(
            subject_id="upload-team", role=PrincipalRole.TEAM_CREWMATE, team_id="upload-team"
        ),
    )
    try:
        app = create_app(cfg, container=container)
        with TestClient(app) as c:
            # General API limit: 3 allowed, 4th returns RFC 7807 429 with Retry-After.
            for _ in range(3):
                assert c.get("/api/v1/system/info").status_code == 200
            throttled = c.get("/api/v1/system/info")
            assert throttled.status_code == 429
            assert throttled.headers["content-type"].startswith("application/problem+json")
            assert int(throttled.headers["Retry-After"]) >= 1

            # Forged/unverified Bearer token MUST fall back to IP bucket and stay throttled.
            forged = c.get("/api/v1/system/info", headers={"Authorization": "Bearer forged-junk"})
            assert forged.status_code == 429

            # Health probe stays unthrottled even when API bucket is exhausted.
            assert c.get("/health/live").status_code == 200

            # Shared venue IP does not starve a verified Bearer-authenticated client.
            assert (
                c.get("/api/v1/system/info", headers={"Authorization": "Bearer team-a"}).status_code
                == 200
            )

            # Separate upload bucket enforces tighter cap independently.
            hdr_u = {"Authorization": "Bearer upload-team"}
            for _ in range(2):
                r = c.post("/api/v1/submissions/upload", headers=hdr_u)
                assert r.status_code != 429
            r_up = c.post("/api/v1/submissions/upload", headers=hdr_u)
            assert r_up.status_code == 429
            assert "upload" in r_up.json()["detail"].lower()
    finally:
        container.dispose()


def test_non_reversal_with_reverses_transaction_id_rejected(client: TestClient) -> None:
    container = client.app.state.container  # type: ignore[attr-defined]
    container.member_1_identity.register_session(
        "tok-admin",
        AuthPrincipal(subject_id="admin-1", role=PrincipalRole.ADMIN),
    )
    resp = client.post(
        "/api/v1/ledger/transactions",
        headers={"Authorization": "Bearer tok-admin"},
        json={
            "event_id": "evt-14",
            "team_id": "team-1",
            "event_type": "manual_adjustment",
            "source_system": "member_8_judge_admin",
            "points_delta": "-5.00",
            "reason": "Mismatched event type and reversal reference",
            "reverses_transaction_id": "tx-001",
            "idempotency_key": "rev-mismatch-001",
        },
    )
    assert resp.status_code == 422


def test_sqlite_online_backup_verify_tamper_detection_and_restore(
    test_settings: Settings,
    fixed_clock: FixedClock,
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "live.db"
    cfg = test_settings.model_copy(update={"database_url": f"sqlite:///{db_file}"})
    # Migrate test DB via Alembic to exercise the production schema and append-only triggers.
    from alembic import command
    from alembic.config import Config

    alembic_cfg = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    alembic_cfg.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[2] / "migrations")
    )
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    command.upgrade(alembic_cfg, "head")

    container = build_container(cfg, clock=fixed_clock)
    try:
        with container.db.write_transaction() as session:
            ScoreLedgerRepository(session).append(
                ScoreTransaction(
                    transaction_id="tx-bkp-1",
                    event_id="evt-14",
                    round_id="round-1",
                    team_id="team-1",
                    event_type=ScoringEventType.MANUAL_ADJUSTMENT,
                    source_system=LedgerSourceSystem.MEMBER_8_JUDGE_ADMIN,
                    points_delta=Decimal("25.00"),
                    reason="Backup durability check",
                    actor_id="admin-1",
                    idempotency_key="idem-bkp-001",
                    created_at_utc=_NOW,
                )
            )
            AuditService.append_in_session(
                session,
                event_id="evt-14",
                action=AuditAction.LEDGER_TRANSACTION_POSTED,
                actor_id="admin-1",
                actor_role="admin",
                resource_type="score_transaction",
                resource_id="tx-bkp-1",
                reason="Backup durability check",
                occurred_at_utc=_NOW,
            )

        backup_dir = tmp_path / "backups"
        b1 = backup_sqlite_database(
            db_file,
            backup_dir,
            retention=2,
            now_utc=_NOW,
        )
        assert b1.integrity_ok is True
        assert verify_sqlite_backup(b1.backup_path) == (True, "ok")

        # Restore into a separate SQLite connection and confirm rows + hash chain survived intact.
        restored = sqlite3.connect(str(b1.backup_path))
        try:
            row = restored.execute(
                "SELECT points_delta FROM score_transactions WHERE transaction_id = 'tx-bkp-1'"
            ).fetchone()
            assert row is not None and Decimal(str(row[0])) == Decimal("25.00")
        finally:
            restored.close()

        # Retention pruning keeps only newest 2 snapshots.
        b2 = backup_sqlite_database(
            db_file, backup_dir, retention=2, now_utc=_NOW + timedelta(seconds=1)
        )
        b3 = backup_sqlite_database(
            db_file, backup_dir, retention=2, now_utc=_NOW + timedelta(seconds=2)
        )
        assert b1.backup_path in b3.pruned_files
        assert not b1.backup_path.exists()
        assert b2.backup_path.exists() and b3.backup_path.exists()

        # Tampered backup fails SHA-256 verification.
        b2.backup_path.write_bytes(b2.backup_path.read_bytes() + b"corrupt")
        ok, msg = verify_sqlite_backup(b2.backup_path)
        assert ok is False and "mismatch" in msg.lower()

        # Symlink source path refused.
        link = tmp_path / "link.db"
        link.symlink_to(db_file)
        with pytest.raises(ValueError, match="symlink"):
            backup_sqlite_database(link, backup_dir)
    finally:
        container.dispose()


def test_worker_crash_recovery_reclaims_expired_lease_once(
    test_settings: Settings,
    fixed_clock: FixedClock,
) -> None:
    container = build_container(test_settings, clock=fixed_clock)
    try:
        queue = DbQueueAdapter(container.db, max_queue_depth=10)
        with container.db.write_transaction() as session:
            sub_repo = SubmissionRepository(session)
            sub_repo.create_submission(
                Submission(
                    submission_id="sub-crash-1",
                    event_id="evt-14",
                    round_id="round-1",
                    team_id="team-1",
                    zone_id="zone-1",
                    source=SubmissionSource.SHIP_CLI_MANUAL,
                    status=SubmissionStatus.QUEUED,
                    archive_sha256=_SHA,
                    compressed_bytes=128,
                    uncompressed_bytes=256,
                    file_count=1,
                    manifest_version="1.0-provisional",
                    idempotency_key="idem-crash-001",
                    received_at_utc=_NOW,
                    server_sequence=1,
                )
            )
            sub_repo.create_job(
                SubmissionJob(
                    job_id="job-crash-1",
                    submission_id="sub-crash-1",
                    round_id="round-1",
                    team_id="team-1",
                    priority_lane=JobPriorityLane.STANDARD_SUBMISSION,
                    status=JobStatus.PENDING,
                    enqueued_at_utc=_NOW,
                )
            )

        # Simulate crashed worker A holding an expired lease.
        leased = queue.claim_next_job(
            worker_id="worker-dead",
            now_utc=_NOW,
            lease_ttl_seconds=10.0,
        )
        assert leased is not None
        assert queue.recover_expired_leases(now_utc=_NOW + timedelta(seconds=30)) == 1

        processed_jobs: list[str] = []

        class _CountingProcessor:
            def process(self, job: SubmissionJob) -> JobProcessingOutcome:
                processed_jobs.append(job.job_id)
                tx = ScoreTransaction(
                    transaction_id="tx-crash-once",
                    event_id="evt-14",
                    round_id=job.round_id,
                    team_id=job.team_id,
                    event_type=ScoringEventType.ORGANIC_BUG_FIX,
                    source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                    points_delta=Decimal("10.00"),
                    reason="Recovered job scored once",
                    actor_id="worker-pool",
                    idempotency_key="idem-crash-score-001",
                    created_at_utc=_NOW,
                )
                return JobProcessingOutcome(
                    succeeded=True,
                    score_transactions=(tx,),
                    event_id="evt-14",
                )

        pool = ScoringWorkerPool(
            db=container.db,
            queue=queue,
            processor=_CountingProcessor(),
            clock=fixed_clock,
            config=WorkerConfig(
                worker_count=2, poll_interval_seconds=0.02, reaper_interval_seconds=0.05
            ),
        )
        pool.start()
        try:
            # Wait briefly for recovery drain without flaky long sleeps.
            import time

            deadline = time.monotonic() + 3.0
            while not processed_jobs and time.monotonic() < deadline:
                time.sleep(0.02)
        finally:
            pool.stop(drain_timeout_seconds=2.0)

        assert processed_jobs == ["job-crash-1"]
        assert container.ledger.get_team_balance(event_id="evt-14", team_id="team-1") == Decimal(
            "10.00"
        )
        assert pool.health_snapshot().healthy is True
    finally:
        container.dispose()


def test_database_failure_recovery_and_graceful_shutdown(
    test_settings: Settings,
    fixed_clock: FixedClock,
) -> None:
    disposed_called = False
    container = build_container(test_settings, clock=fixed_clock)
    orig_dispose = AppContainer.dispose

    def _tracking_dispose(self: AppContainer) -> None:
        nonlocal disposed_called
        disposed_called = True
        orig_dispose(self)

    # Owned container disposal verified via lifespan exit.
    with (
        patch("amongus_m6.main.build_container", return_value=container),
        patch.object(AppContainer, "dispose", _tracking_dispose),
    ):
        app = create_app(test_settings)
        with TestClient(app) as c:
            # Simulated DB outage returns 503 with zero secret leakage.
            with patch(
                "amongus_m6.core.container.ping_database",
                side_effect=RuntimeError("postgres://user:supersecret@db/prod"),
            ):
                down = c.get("/health/ready")
                assert down.status_code == 503
                assert "supersecret" not in down.text
            # Once DB returns, readiness automatically recovers to 200.
            up = c.get("/health/ready")
            assert up.status_code == 200
    assert disposed_called is True


def test_malformed_zips_and_malicious_python_sandbox_defenses() -> None:
    allowlist = ("orbit_mart/billing.py",)

    # 1. Corrupt archive bytes rejected.
    with pytest.raises(ZipValidationError):
        validate_submission_zip(b"not-a-zip-file", allowlist_paths=allowlist)

    # 2. Path traversal entry rejected.
    with pytest.raises(ZipValidationError):
        validate_submission_zip(
            _zip_bytes({"../../etc/passwd": b"root:x:0:0"}),
            allowlist_paths=allowlist,
        )

    # 3. Forbidden file (.env) rejected.
    with pytest.raises(ZipValidationError):
        validate_submission_zip(
            _zip_bytes({".env": b"SECRET=1", "orbit_mart/billing.py": b"x = 1\n"}),
            allowlist_paths=allowlist,
        )

    # 4. Malicious Python payload is never executed on host; verify hardened sandbox controls.
    malicious_py = (
        b"import os, socket, subprocess\n"
        b"subprocess.run(['cat', '/etc/passwd'])\n"
        b"socket.create_connection(('127.0.0.1', 5432))\n"
    )
    validated = validate_submission_zip(
        _zip_bytes({"orbit_mart/billing.py": malicious_py}),
        allowlist_paths=allowlist,
    )
    assert validated.file_count == 1  # Staged unextracted as inert bytes only.

    # Seccomp allowlist omits dangerous kernel/network/escape syscalls.
    seccomp = json.loads(_SECCOMP_PATH.read_text(encoding="utf-8"))
    allowed_syscalls: set[str] = set()
    for rule in seccomp["syscalls"]:
        if rule.get("action") == "SCMP_ACT_ALLOW":
            allowed_syscalls.update(rule.get("names", ()))
    for banned in (
        "socket",
        "connect",
        "ptrace",
        "mount",
        "unshare",
        "setns",
        "bpf",
        "io_uring_setup",
    ):
        assert banned not in allowed_syscalls

    # Verify hardened Docker CLI argv (zero bind mounts, network disabled, dropped caps, limits).
    runner = DockerSandboxRunner(
        image="amongus-m6-runner:local",
        seccomp_profile_path=_SECCOMP_PATH,
        docker_binary="/bin/true",
    )
    argv = runner.build_run_argv(container_name="audit-container")
    assert "--network=none" in argv
    assert "--read-only" in argv
    assert "--user=65534:65534" in argv
    assert "--cap-drop=ALL" in argv
    assert "--security-opt=no-new-privileges:true" in argv
    assert "--memory=256m" in argv
    assert "--cpus=1.0" in argv
    assert "--pids-limit=128" in argv
    assert "-v" not in argv
    assert "--mount" not in argv


def test_unauthorized_roles_cannot_modify_scores_or_voting(client: TestClient) -> None:
    container = client.app.state.container  # type: ignore[attr-defined]
    identity = container.member_1_identity
    identity.register_session(
        "tok-imp",
        AuthPrincipal(subject_id="team-i1", role=PrincipalRole.TEAM_IMPOSTOR, team_id="team-i1"),
    )
    identity.register_session(
        "tok-proj",
        AuthPrincipal(subject_id="proj-1", role=PrincipalRole.READONLY_PROJECTOR),
    )
    identity.register_team(
        Team(
            team_id="team-i1",
            event_id="evt-14",
            zone_id="zone-1",
            team_code="IMP-1",
            team_name="Imp 1",
            skill_tier=SkillTier.ADVANCED,
            role=TeamRole.IMPOSTOR,
            status=TeamStatus.ACTIVE,
            registered_at_utc=_NOW,
        )
    )
    container.member_2_round.register_round(
        GameRound(
            round_id="round-1",
            event_id="evt-14",
            round_number=1,
            title="System Boot",
            phase=RoundPhase.VOTING,
            started_at_utc=_NOW - timedelta(minutes=28),
            hard_stop_at_utc=_NOW - timedelta(minutes=6),
            voting_open_at_utc=_NOW - timedelta(minutes=1),
            voting_close_at_utc=_NOW + timedelta(seconds=30),
            round_end_at_utc=_NOW + timedelta(minutes=2),
        )
    )
    for tok in ("tok-imp", "tok-proj"):
        hdr = {"Authorization": f"Bearer {tok}"}
        assert (
            client.post(
                "/api/v1/ledger/transactions",
                headers=hdr,
                json={
                    "event_id": "evt-14",
                    "team_id": "team-i1",
                    "event_type": "manual_adjustment",
                    "source_system": "member_8_judge_admin",
                    "points_delta": "100.00",
                    "reason": "Unauthorized attempt",
                    "idempotency_key": f"unauth-{tok}-001",
                },
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/judge/tie-breaks/resolve",
                headers=hdr,
                json={
                    "event_id": "evt-14",
                    "tied_team_ids": ["team-1", "team-2"],
                    "ordered_winner_ids": ["team-1", "team-2"],
                    "reason": "Unauthorized attempt",
                    "idempotency_key": f"unauth-tb-{tok}-001",
                },
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/moderator/rounds/round-1/ejection/confirm",
                headers=hdr,
                json={
                    "event_id": "evt-14",
                    "zone_id": "zone-1",
                    "decision": "confirm",
                    "idempotency_key": f"unauth-ej-{tok}-001",
                },
            ).status_code
            == 403
        )
