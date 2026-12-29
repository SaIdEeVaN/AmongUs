"""Configurable background scoring worker pool with leases, heartbeats, retries, and shutdown.

Default: 4 concurrent workers draining the durable DB-backed queue (`DbQueueAdapter`).
Zero untrusted code executes in the FastAPI HTTP process.
"""

from __future__ import annotations

import contextlib
import threading
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Protocol

from amongus_m6.core.logging import get_logger
from amongus_m6.domain.enums import AuditAction, SubmissionStatus
from amongus_m6.queue.db_queue import DbQueueAdapter, StaleLeaseError
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.services.audit_service import AuditService

if TYPE_CHECKING:
    from amongus_m6.core.clock import Clock
    from amongus_m6.db.session import DatabaseManager
    from amongus_m6.domain.contracts import ScoreTransaction, SubmissionJob

logger = get_logger(__name__)

WorkerState = Literal["idle", "busy", "stopping", "stopped", "crashed"]


@dataclass(frozen=True, slots=True)
class WorkerConfig:
    """Concurrency, lease, retry, backoff, and shutdown settings for the worker pool."""

    worker_count: int = 4
    lease_ttl_seconds: float = 90.0
    heartbeat_interval_seconds: float = 20.0
    poll_interval_seconds: float = 0.05
    reaper_interval_seconds: float = 10.0
    base_backoff_seconds: float = 2.0
    max_backoff_seconds: float = 60.0
    drain_timeout_seconds: float = 15.0

    def __post_init__(self) -> None:
        if not (1 <= self.worker_count <= 64):
            raise ValueError("worker_count must be between 1 and 64")
        if self.lease_ttl_seconds <= 0:
            raise ValueError("lease_ttl_seconds must be positive")
        if self.heartbeat_interval_seconds <= 0:
            raise ValueError("heartbeat_interval_seconds must be positive")
        if self.base_backoff_seconds < 0 or self.max_backoff_seconds < self.base_backoff_seconds:
            raise ValueError("Invalid exponential backoff bounds")


@dataclass(frozen=True, slots=True)
class JobProcessingOutcome:
    """Result returned by a JobProcessor after running a claimed submission job."""

    succeeded: bool
    submission_status: SubmissionStatus = SubmissionStatus.COMPLETED
    retryable: bool = False
    error_code: str | None = None
    score_transactions: tuple[ScoreTransaction, ...] = ()
    event_id: str | None = None


class JobProcessor(Protocol):
    """Strategy interface executing one leased job (sandbox + scoring calculation)."""

    def process(self, job: SubmissionJob) -> JobProcessingOutcome:
        """Execute the claimed job and return its outcome and idempotent ledger entries."""
        ...


@dataclass(frozen=True, slots=True)
class WorkerHealthSnapshot:
    """Per-worker live health status."""

    worker_id: str
    state: WorkerState
    current_job_id: str | None
    jobs_processed: int
    jobs_failed: int
    last_heartbeat_utc: str
    last_error_code: str | None


@dataclass(frozen=True, slots=True)
class PoolHealthSnapshot:
    """Aggregate health report for the scoring worker pool."""

    healthy: bool
    configured_workers: int
    active_workers: int
    busy_workers: int
    crashed_workers: int
    workers: tuple[WorkerHealthSnapshot, ...]


class _WorkerStatus:
    """Thread-safe mutable status tracker for a single worker thread."""

    def __init__(self, worker_id: str, initial_ts: str) -> None:
        self._lock = threading.Lock()
        self.worker_id = worker_id
        self.state: WorkerState = "idle"
        self.current_job_id: str | None = None
        self.jobs_processed = 0
        self.jobs_failed = 0
        self.last_heartbeat_utc = initial_ts
        self.last_error_code: str | None = None

    def update(
        self,
        *,
        state: WorkerState | None = None,
        current_job_id: str | None = "__KEEP__",
        inc_processed: bool = False,
        inc_failed: bool = False,
        heartbeat_utc: str | None = None,
        last_error_code: str | None = "__KEEP__",
    ) -> None:
        with self._lock:
            if state is not None:
                self.state = state
            if current_job_id != "__KEEP__":
                self.current_job_id = current_job_id
            if inc_processed:
                self.jobs_processed += 1
            if inc_failed:
                self.jobs_failed += 1
            if heartbeat_utc is not None:
                self.last_heartbeat_utc = heartbeat_utc
            if last_error_code != "__KEEP__":
                self.last_error_code = last_error_code

    def snapshot(self) -> WorkerHealthSnapshot:
        with self._lock:
            return WorkerHealthSnapshot(
                worker_id=self.worker_id,
                state=self.state,
                current_job_id=self.current_job_id,
                jobs_processed=self.jobs_processed,
                jobs_failed=self.jobs_failed,
                last_heartbeat_utc=self.last_heartbeat_utc,
                last_error_code=self.last_error_code,
            )


class ScoringWorkerPool:
    """Manages N concurrent scoring workers, lease heartbeats, reaper, and graceful drain."""

    def __init__(
        self,
        *,
        queue: DbQueueAdapter,
        db: DatabaseManager,
        clock: Clock,
        processor: JobProcessor,
        config: WorkerConfig | None = None,
        pool_name: str = "worker",
    ) -> None:
        self._queue = queue
        self._db = db
        self._clock = clock
        self._processor = processor
        self._config = config or WorkerConfig()
        self._pool_name = pool_name
        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._reaper_thread: threading.Thread | None = None
        self._concurrency_gate = threading.BoundedSemaphore(self._config.worker_count)
        now_iso = clock.now_utc().isoformat()
        self._statuses = [
            _WorkerStatus(f"{pool_name}-{idx + 1}", now_iso)
            for idx in range(self._config.worker_count)
        ]

    @property
    def worker_count(self) -> int:
        return self._config.worker_count

    def start(self) -> None:
        """Start all configured worker threads and the expired-lease reaper thread."""
        if self._threads:
            raise RuntimeError("ScoringWorkerPool is already started")
        self._stop_event.clear()

        for status in self._statuses:
            status.update(state="idle", heartbeat_utc=self._clock.now_utc().isoformat())
            thread = threading.Thread(
                target=self._worker_loop,
                args=(status,),
                name=status.worker_id,
                daemon=True,
            )
            self._threads.append(thread)
            thread.start()

        self._reaper_thread = threading.Thread(
            target=self._reaper_loop,
            name=f"{self._pool_name}-reaper",
            daemon=True,
        )
        self._reaper_thread.start()
        logger.info("worker_pool_started", worker_count=self._config.worker_count)

    def stop(self, *, drain_timeout_seconds: float | None = None) -> None:
        """Signal workers to stop claiming new jobs and wait cleanly for in-flight drain."""
        timeout = (
            self._config.drain_timeout_seconds
            if drain_timeout_seconds is None
            else drain_timeout_seconds
        )
        self._stop_event.set()
        for status in self._statuses:
            if status.snapshot().state != "stopped":
                status.update(state="stopping")

        for thread in self._threads:
            thread.join(timeout=timeout)
        if self._reaper_thread is not None:
            self._reaper_thread.join(timeout=max(1.0, min(timeout, 5.0)))

        self._threads.clear()
        self._reaper_thread = None
        logger.info("worker_pool_stopped")

    def health_snapshot(self) -> PoolHealthSnapshot:
        """Return non-sensitive health report across all configured workers."""
        snaps = tuple(status.snapshot() for status in self._statuses)
        active = sum(1 for s in snaps if s.state in ("idle", "busy", "stopping"))
        busy = sum(1 for s in snaps if s.state == "busy")
        crashed = sum(1 for s in snaps if s.state == "crashed")
        healthy = crashed == 0 and (active == self._config.worker_count or not self._threads)
        return PoolHealthSnapshot(
            healthy=healthy,
            configured_workers=self._config.worker_count,
            active_workers=active,
            busy_workers=busy,
            crashed_workers=crashed,
            workers=snaps,
        )

    def _reaper_loop(self) -> None:
        while not self._stop_event.wait(self._config.reaper_interval_seconds):
            try:
                recovered = self._queue.recover_expired_leases(now_utc=self._clock.now_utc())
                if recovered > 0:
                    logger.warning("expired_leases_recovered", count=recovered)
            except Exception as exc:
                logger.error("reaper_cycle_failed", error_class=type(exc).__name__)

    def _persist_idempotent_scores(
        self,
        *,
        worker_id: str,
        job: SubmissionJob,
        outcome: JobProcessingOutcome,
    ) -> None:
        if not outcome.score_transactions:
            return
        with self._db.write_transaction() as session:
            ledger_repo = ScoreLedgerRepository(session)
            for tx in outcome.score_transactions:
                existing = ledger_repo.get_by_idempotency_key(
                    event_id=tx.event_id,
                    idempotency_key=tx.idempotency_key,
                )
                if existing is not None:
                    # Duplicate delivery never awards duplicate points.
                    continue
                saved = ledger_repo.append(tx)
                AuditService.append_in_session(
                    session,
                    event_id=saved.event_id,
                    action=AuditAction.LEDGER_TRANSACTION_POSTED,
                    actor_id=worker_id,
                    actor_role="service_internal",
                    resource_type="score_transaction",
                    resource_id=saved.transaction_id,
                    occurred_at_utc=self._clock.now_utc(),
                    reason=saved.reason,
                    metadata={
                        "job_id": job.job_id,
                        "submission_id": job.submission_id,
                        "team_id": saved.team_id,
                        "points_delta": format(saved.points_delta, "f"),
                    },
                )

    def _execute_one_job(self, status: _WorkerStatus, job: SubmissionJob) -> None:
        lease_token = job.lease_token
        if lease_token is None:
            return

        hb_stop = threading.Event()

        def _heartbeat() -> None:
            while not hb_stop.wait(self._config.heartbeat_interval_seconds):
                try:
                    self._queue.renew_lease(
                        job_id=job.job_id,
                        lease_token=lease_token,
                        lease_ttl_seconds=self._config.lease_ttl_seconds,
                        now_utc=self._clock.now_utc(),
                    )
                    status.update(heartbeat_utc=self._clock.now_utc().isoformat())
                except StaleLeaseError:
                    return
                except Exception as exc:
                    logger.warning(
                        "lease_heartbeat_failed",
                        worker_id=status.worker_id,
                        job_id=job.job_id,
                        error_class=type(exc).__name__,
                    )

        hb_thread = threading.Thread(
            target=_heartbeat,
            name=f"{status.worker_id}-hb",
            daemon=True,
        )
        hb_thread.start()

        try:
            self._queue.mark_running(
                job_id=job.job_id,
                lease_token=lease_token,
                lease_ttl_seconds=self._config.lease_ttl_seconds,
                now_utc=self._clock.now_utc(),
            )
            outcome = self._processor.process(job)

            if outcome.succeeded:
                self._persist_idempotent_scores(
                    worker_id=status.worker_id,
                    job=job,
                    outcome=outcome,
                )
                self._queue.complete_job(
                    job_id=job.job_id,
                    lease_token=lease_token,
                    now_utc=self._clock.now_utc(),
                    submission_status=outcome.submission_status,
                )
                status.update(
                    inc_processed=True,
                    last_error_code=None,
                    heartbeat_utc=self._clock.now_utc().isoformat(),
                )
            else:
                self._queue.fail_or_retry_job(
                    job_id=job.job_id,
                    lease_token=lease_token,
                    error_code=outcome.error_code or "PROCESSING_FAILED",
                    retryable=outcome.retryable,
                    now_utc=self._clock.now_utc(),
                    base_backoff_seconds=self._config.base_backoff_seconds,
                    max_backoff_seconds=self._config.max_backoff_seconds,
                )
                status.update(
                    inc_failed=True,
                    last_error_code=outcome.error_code or "PROCESSING_FAILED",
                    heartbeat_utc=self._clock.now_utc().isoformat(),
                )
        except StaleLeaseError:
            logger.warning(
                "stale_lease_aborted",
                worker_id=status.worker_id,
                job_id=job.job_id,
            )
            status.update(inc_failed=True, last_error_code="STALE_LEASE")
        except Exception as exc:
            error_code = type(exc).__name__
            logger.exception(
                "worker_job_exception",
                worker_id=status.worker_id,
                job_id=job.job_id,
                error_class=error_code,
            )
            with contextlib.suppress(StaleLeaseError):
                self._queue.fail_or_retry_job(
                    job_id=job.job_id,
                    lease_token=lease_token,
                    error_code=error_code,
                    retryable=True,
                    now_utc=self._clock.now_utc(),
                    base_backoff_seconds=self._config.base_backoff_seconds,
                    max_backoff_seconds=self._config.max_backoff_seconds,
                )
            status.update(
                inc_failed=True,
                last_error_code=error_code,
                heartbeat_utc=self._clock.now_utc().isoformat(),
            )
        finally:
            hb_stop.set()
            hb_thread.join(timeout=2.0)

    def _worker_loop(self, status: _WorkerStatus) -> None:
        try:
            while not self._stop_event.is_set():
                if not self._concurrency_gate.acquire(timeout=self._config.poll_interval_seconds):
                    continue
                try:
                    job = self._queue.claim_next_job(
                        worker_id=status.worker_id,
                        lease_ttl_seconds=self._config.lease_ttl_seconds,
                        now_utc=self._clock.now_utc(),
                    )
                    if job is None:
                        status.update(
                            state="idle",
                            current_job_id=None,
                            heartbeat_utc=self._clock.now_utc().isoformat(),
                        )
                        self._stop_event.wait(self._config.poll_interval_seconds)
                        continue

                    status.update(
                        state="busy",
                        current_job_id=job.job_id,
                        heartbeat_utc=self._clock.now_utc().isoformat(),
                    )
                    self._execute_one_job(status, job)
                    status.update(current_job_id=None, state="idle")
                finally:
                    self._concurrency_gate.release()
            status.update(state="stopped", current_job_id=None)
        except Exception as exc:
            logger.exception(
                "worker_thread_crashed",
                worker_id=status.worker_id,
                error_class=type(exc).__name__,
            )
            status.update(
                state="crashed",
                current_job_id=None,
                last_error_code=type(exc).__name__,
            )
