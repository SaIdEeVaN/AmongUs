"""Integration tests for 4-worker pool, fencing, backoff, recovery, backpressure, and metrics."""

from __future__ import annotations

import io
import threading
import time
import zipfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.container import AppContainer, build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import GameRound, ScoreTransaction, Submission, SubmissionJob, Team
from amongus_m6.domain.enums import (
    JobPriorityLane,
    JobStatus,
    LedgerSourceSystem,
    OrbitMartModule,
    RoundPhase,
    ScoringEventType,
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
from amongus_m6.queue.db_queue import DbQueueAdapter, StaleLeaseError, calculate_backoff_seconds
from amongus_m6.repositories import ScoreLedgerRepository, SubmissionRepository
from amongus_m6.workers import JobProcessingOutcome, ScoringWorkerPool, WorkerConfig

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_T0 = datetime(2026, 12, 28, 9, 0, 0, tzinfo=UTC)
_SHA = "f" * 64


def _zip_bytes(code: bytes = b"x = 1\n") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("orbit_mart/billing.py", code)
    return buf.getvalue()


def _setup_container(tmp_path: Path, *, max_queue_depth: int = 50) -> AppContainer:
    db_url = f"sqlite:///{tmp_path / 'workers.db'}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="testing",
        database_url=db_url,
        staging_dir=str(tmp_path / "staging"),
        max_queue_depth=max_queue_depth,
        max_upload_bytes=32 * 1024,
        max_request_body_bytes=64 * 1024,
        max_uncompressed_bytes=128 * 1024,
        max_zip_file_bytes=64 * 1024,
        scoring_worker_count=4,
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
    built.member_1_identity.register_session(
        "tok-team-01",
        AuthPrincipal(subject_id="p-01", role=PrincipalRole.TEAM_CREWMATE, team_id="team-01"),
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
            modules=(OrbitMartModule.BILLING,),
            allowlist_paths=("orbit_mart/billing.py",),
        )
    )
    return built


def _enqueue_job(
    built: AppContainer,
    idx: int,
    *,
    lane: JobPriorityLane = JobPriorityLane.STANDARD_SUBMISSION,
    submission_id: str | None = None,
    enqueued_at: datetime | None = None,
    max_attempts: int = 3,
) -> tuple[str, str]:
    sub_id = submission_id or f"sub-w-{idx:03d}"
    job_id = f"job-w-{idx:03d}"
    ts = enqueued_at or (_T0 + timedelta(milliseconds=idx))
    with built.db.write_transaction() as session:
        repo = SubmissionRepository(session)
        if repo.get_submission(sub_id) is None:
            seq = repo.next_server_sequence("evt-2026", "round-1")
            repo.create_submission(
                Submission(
                    submission_id=sub_id,
                    event_id="evt-2026",
                    round_id="round-1",
                    team_id="team-01",
                    zone_id="zone-1",
                    source=SubmissionSource.SHIP_CLI_MANUAL,
                    status=SubmissionStatus.QUEUED,
                    archive_sha256=_SHA,
                    compressed_bytes=128,
                    uncompressed_bytes=256,
                    file_count=1,
                    manifest_version="r1-v1",
                    idempotency_key=f"idem-w-{idx:03d}",
                    received_at_utc=ts,
                    server_sequence=seq,
                )
            )
        repo.create_job(
            SubmissionJob(
                job_id=job_id,
                submission_id=sub_id,
                round_id="round-1",
                team_id="team-01",
                priority_lane=lane,
                status=JobStatus.PENDING,
                max_attempts=max_attempts,
                enqueued_at_utc=ts,
            )
        )
    return sub_id, job_id


def test_four_workers_process_concurrently_and_dedupe_scores(tmp_path: Path) -> None:
    built = _setup_container(tmp_path)
    assert isinstance(built.queue, DbQueueAdapter)
    try:
        # Enqueue 4 distinct jobs (plus 2 referencing the exact same deterministic tx key!).
        for i in range(4):
            _enqueue_job(built, i)

        barrier = threading.Barrier(4, timeout=5.0)
        peak_lock = threading.Lock()
        current_active = 0
        peak_active = 0
        processed_jobs: list[str] = []

        class _ParallelProcessor:
            def process(self, job: SubmissionJob) -> JobProcessingOutcome:
                nonlocal current_active, peak_active
                with peak_lock:
                    current_active += 1
                    peak_active = max(peak_active, current_active)
                try:
                    # Wait until all 4 workers are executing simultaneously!
                    barrier.wait()
                    time.sleep(0.05)
                    with peak_lock:
                        processed_jobs.append(job.job_id)
                    shared_tx = ScoreTransaction(
                        transaction_id=f"tx-{job.job_id}",
                        event_id="evt-2026",
                        round_id="round-1",
                        team_id="team-01",
                        event_type=ScoringEventType.ORGANIC_BUG_FIX,
                        source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                        points_delta=Decimal("10.00"),
                        reason="Duplicate-safe deterministic fix score",
                        actor_id="worker-pool",
                        # Same deterministic idempotency key across duplicate deliveries:
                        idempotency_key="sc-shared-dedupe-key-001",
                        created_at_utc=_T0,
                    )
                    return JobProcessingOutcome(
                        succeeded=True,
                        score_transactions=(shared_tx,),
                    )
                finally:
                    with peak_lock:
                        current_active -= 1

        pool = ScoringWorkerPool(
            queue=built.queue,
            db=built.db,
            clock=built.clock,
            processor=_ParallelProcessor(),
            config=WorkerConfig(
                worker_count=4,
                poll_interval_seconds=0.02,
                heartbeat_interval_seconds=1.0,
                reaper_interval_seconds=1.0,
            ),
        )
        pool.start()
        deadline = time.monotonic() + 5.0
        while len(processed_jobs) < 4 and time.monotonic() < deadline:
            time.sleep(0.02)

        snap_running = pool.health_snapshot()
        assert snap_running.healthy is True
        assert snap_running.configured_workers == 4

        pool.stop(drain_timeout_seconds=5.0)
        snap_stopped = pool.health_snapshot()
        assert snap_stopped.active_workers == 0
        assert sum(w.jobs_processed for w in snap_stopped.workers) == 4
        assert peak_active == 4

        # Duplicate idempotency keys across 4 jobs MUST credit +10.00 ONLY ONCE.
        with built.db.read_session() as session:
            balance = ScoreLedgerRepository(session).sum_team_points(
                event_id="evt-2026", team_id="team-01"
            )
            assert balance == Decimal("10.00")
    finally:
        built.dispose()


def test_priority_lanes_fencing_backoff_crash_recovery_and_dead_letter(tmp_path: Path) -> None:
    assert calculate_backoff_seconds(1, base_seconds=2.0, max_seconds=60.0) == 2.0
    assert calculate_backoff_seconds(2, base_seconds=2.0, max_seconds=60.0) == 4.0
    assert calculate_backoff_seconds(10, base_seconds=2.0, max_seconds=60.0) == 60.0

    built = _setup_container(tmp_path)
    assert isinstance(built.queue, DbQueueAdapter)
    try:
        _, j_batch = _enqueue_job(built, 1, lane=JobPriorityLane.ROUND_END_BATCH)
        _, j_std = _enqueue_job(built, 2, lane=JobPriorityLane.STANDARD_SUBMISSION)
        _, j_rx = _enqueue_job(built, 3, lane=JobPriorityLane.REACTOR_FIX)

        claimed1 = built.queue.claim_next_job(worker_id="w1", lease_ttl_seconds=30, now_utc=_T0)
        claimed2 = built.queue.claim_next_job(worker_id="w2", lease_ttl_seconds=30, now_utc=_T0)
        claimed3 = built.queue.claim_next_job(worker_id="w3", lease_ttl_seconds=30, now_utc=_T0)
        assert [c.job_id for c in (claimed1, claimed2, claimed3) if c] == [j_rx, j_std, j_batch]
        assert claimed1 is not None and claimed1.lease_token is not None

        # Simulate worker crash past lease expiry -> reaper recovers job to PENDING.
        recovered = built.queue.recover_expired_leases(now_utc=_T0 + timedelta(seconds=60))
        assert recovered == 3

        reclaimed = built.queue.claim_next_job(
            worker_id="w4", lease_ttl_seconds=30, now_utc=_T0 + timedelta(seconds=61)
        )
        assert reclaimed is not None and reclaimed.job_id == j_rx
        assert reclaimed.lease_token is not None

        # Old stale worker's fencing token MUST be rejected.
        with pytest.raises(StaleLeaseError):
            built.queue.complete_job(
                job_id=j_rx,
                lease_token=claimed1.lease_token,
                now_utc=_T0 + timedelta(seconds=62),
            )

        # Retryable failure puts job into RETRY_WAIT with exponential backoff (attempt 2 -> 4s).
        retried = built.queue.fail_or_retry_job(
            job_id=j_rx,
            lease_token=reclaimed.lease_token,
            error_code="DOCKER_TRANSIENT",
            retryable=True,
            now_utc=_T0 + timedelta(seconds=62),
            base_backoff_seconds=2.0,
            max_backoff_seconds=60.0,
        )
        assert retried.status == JobStatus.RETRY_WAIT

        # Claiming immediately skips RETRY_WAIT until backoff elapses; after 4s it reclaims!
        next_now = built.queue.claim_next_job(
            worker_id="w4", lease_ttl_seconds=30, now_utc=_T0 + timedelta(seconds=63)
        )
        assert next_now is not None and next_now.job_id == j_std
        assert next_now.lease_token is not None
        built.queue.complete_job(
            job_id=j_std,
            lease_token=next_now.lease_token,
            now_utc=_T0 + timedelta(seconds=64),
        )

        batch_claim = built.queue.claim_next_job(
            worker_id="w4", lease_ttl_seconds=30, now_utc=_T0 + timedelta(seconds=64)
        )
        assert batch_claim is not None and batch_claim.job_id == j_batch
        assert batch_claim.lease_token is not None
        # Release cleanly (graceful shutdown path).
        released = built.queue.release_lease(
            job_id=j_batch,
            lease_token=batch_claim.lease_token,
            now_utc=_T0 + timedelta(seconds=65),
        )
        assert released.status == JobStatus.PENDING

        # Final attempt on j_rx after backoff fails -> DEAD_LETTER + submission FAILED.
        final_rx = built.queue.claim_next_job(
            worker_id="w4", lease_ttl_seconds=30, now_utc=_T0 + timedelta(seconds=70)
        )
        assert final_rx is not None and final_rx.job_id == j_rx
        assert final_rx.attempt_count == 3 and final_rx.lease_token is not None
        dead = built.queue.fail_or_retry_job(
            job_id=j_rx,
            lease_token=final_rx.lease_token,
            error_code="DOCKER_CRASH",
            retryable=True,
            now_utc=_T0 + timedelta(seconds=71),
        )
        assert dead.status == JobStatus.DEAD_LETTER
        with built.db.read_session() as session:
            sub = SubmissionRepository(session).get_submission("sub-w-003")
            assert sub is not None and sub.status == SubmissionStatus.FAILED
    finally:
        built.dispose()


def test_backpressure_non_blocking_upload_and_admin_metrics(tmp_path: Path) -> None:
    built = _setup_container(tmp_path, max_queue_depth=10)
    assert isinstance(built.queue, DbQueueAdapter)
    for i in range(10):
        _enqueue_job(built, i)

    app = create_app(container=built)
    try:
        with TestClient(app) as client:
            # Queue full (10/10) -> 429 with Retry-After header!
            full = client.post(
                "/api/v1/submissions/upload",
                headers={
                    "Authorization": "Bearer tok-team-01",
                    "Idempotency-Key": "bp-full-001",
                },
                data={"round_id": "round-1", "source": "ship_cli_manual"},
                files={"file": ("s.zip", _zip_bytes(b"a = 1\n"), "application/zip")},
            )
            assert full.status_code == 429
            assert full.headers["Retry-After"] == "5"

            # Metrics endpoint auth guards: 401 unauth, 403 team, 200 admin.
            assert client.get("/api/v1/admin/queue/metrics").status_code == 401
            assert (
                client.get(
                    "/api/v1/admin/queue/metrics",
                    headers={"Authorization": "Bearer tok-team-01"},
                ).status_code
                == 403
            )
            metrics = client.get(
                "/api/v1/admin/queue/metrics",
                headers={"Authorization": "Bearer tok-admin"},
            )
            assert metrics.status_code == 200
            body = metrics.json()
            assert body["active_depth"] == 10
            assert body["max_queue_depth"] == 10
            assert body["utilization_ratio"] == 1.0
    finally:
        built.dispose()
