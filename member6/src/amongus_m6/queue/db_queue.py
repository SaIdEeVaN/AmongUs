"""Authoritative DB-backed durable queue adapter with fenced leases and backoff retries."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from sqlalchemy import and_, case, func, or_, select

from amongus_m6.db.models import SubmissionJobORM, SubmissionORM
from amongus_m6.domain.enums import JobPriorityLane, JobStatus, SubmissionStatus
from amongus_m6.queue.port import QueueHealth
from amongus_m6.repositories.submission_repo import SubmissionRepository, _to_job

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.orm import Session

    from amongus_m6.db.session import DatabaseManager
    from amongus_m6.domain.contracts import SubmissionJob


class StaleLeaseError(RuntimeError):
    """Raised when a worker attempts to mutate a job whose lease token is no longer active."""


@dataclass(frozen=True, slots=True)
class QueueMetrics:
    """Point-in-time queue observability snapshot for backpressure & admin dashboards."""

    counts_by_status: dict[str, int]
    counts_by_lane_active: dict[str, int]
    active_depth: int
    max_queue_depth: int
    utilization_ratio: float
    oldest_pending_age_seconds: float | None


def calculate_backoff_seconds(
    attempt_count: int,
    *,
    base_seconds: float = 2.0,
    max_seconds: float = 60.0,
) -> float:
    """Compute bounded exponential backoff (base * 2^(attempt-1), capped at max_seconds)."""
    exponent = max(0, attempt_count - 1)
    delay: float = base_seconds * float(2**exponent)
    return min(delay, max_seconds)


class DbQueueAdapter:
    """Durable queue backed by `submission_jobs` (SQLite WAL & PostgreSQL SKIP LOCKED)."""

    def __init__(
        self,
        db: DatabaseManager,
        *,
        backend_name: str = "db",
        max_queue_depth: int = 500,
    ) -> None:
        self._db = db
        self._backend_name = backend_name
        self._max_queue_depth = max_queue_depth

    def health_check(self) -> QueueHealth:
        try:
            with self._db.read_session() as session:
                depth = SubmissionRepository(session).count_pending_jobs()
            return QueueHealth(backend=self._backend_name, reachable=True, pending_depth=depth)
        except Exception:
            return QueueHealth(backend=self._backend_name, reachable=False, pending_depth=None)

    def get_metrics(self, *, now_utc: datetime) -> QueueMetrics:
        """Compute live queue counts, lane breakdown, utilization, and oldest pending age."""
        active_statuses = (
            JobStatus.PENDING.value,
            JobStatus.LEASED.value,
            JobStatus.RUNNING.value,
            JobStatus.RETRY_WAIT.value,
        )
        with self._db.read_session() as session:
            status_rows = session.execute(
                select(SubmissionJobORM.status, func.count(SubmissionJobORM.job_id)).group_by(
                    SubmissionJobORM.status
                )
            ).all()
            counts_by_status = {str(status): int(count) for status, count in status_rows}

            lane_rows = session.execute(
                select(SubmissionJobORM.priority_lane, func.count(SubmissionJobORM.job_id))
                .where(SubmissionJobORM.status.in_(active_statuses))
                .group_by(SubmissionJobORM.priority_lane)
            ).all()
            counts_by_lane = {str(lane): int(count) for lane, count in lane_rows}

            oldest = session.execute(
                select(func.min(SubmissionJobORM.enqueued_at_utc)).where(
                    SubmissionJobORM.status.in_(
                        (JobStatus.PENDING.value, JobStatus.RETRY_WAIT.value)
                    )
                )
            ).scalar_one_or_none()

        active_depth = sum(counts_by_status.get(st, 0) for st in active_statuses)
        utilization = (
            round(active_depth / self._max_queue_depth, 4) if self._max_queue_depth > 0 else 0.0
        )
        oldest_age = (
            max(0.0, round((now_utc - oldest).total_seconds(), 2)) if oldest is not None else None
        )
        return QueueMetrics(
            counts_by_status=counts_by_status,
            counts_by_lane_active=counts_by_lane,
            active_depth=active_depth,
            max_queue_depth=self._max_queue_depth,
            utilization_ratio=utilization,
            oldest_pending_age_seconds=oldest_age,
        )

    def claim_next_job(
        self,
        *,
        worker_id: str,
        lease_ttl_seconds: float,
        now_utc: datetime,
    ) -> SubmissionJob | None:
        """Atomically lease the highest-priority ready job (skipping locked rows on Postgres)."""
        lane_rank = case(
            (SubmissionJobORM.priority_lane == JobPriorityLane.REACTOR_FIX.value, 0),
            (SubmissionJobORM.priority_lane == JobPriorityLane.STANDARD_SUBMISSION.value, 1),
            (SubmissionJobORM.priority_lane == JobPriorityLane.ROUND_END_BATCH.value, 2),
            (SubmissionJobORM.priority_lane == JobPriorityLane.REJUDGE.value, 3),
            else_=9,
        )
        ready_condition = or_(
            SubmissionJobORM.status == JobStatus.PENDING.value,
            and_(
                SubmissionJobORM.status == JobStatus.RETRY_WAIT.value,
                or_(
                    SubmissionJobORM.next_attempt_at_utc.is_(None),
                    SubmissionJobORM.next_attempt_at_utc <= now_utc,
                ),
            ),
        )

        with self._db.write_transaction() as session:
            stmt = (
                select(SubmissionJobORM)
                .where(ready_condition)
                .order_by(lane_rank.asc(), SubmissionJobORM.enqueued_at_utc.asc())
                .limit(1)
            )
            if not self._db.is_sqlite:
                stmt = stmt.with_for_update(skip_locked=True)

            row = session.execute(stmt).scalar_one_or_none()
            if row is None:
                return None

            row.status = JobStatus.LEASED.value
            row.worker_id = worker_id
            row.lease_token = f"lease-{uuid.uuid4().hex[:20]}"
            row.lease_expires_at_utc = now_utc + timedelta(seconds=lease_ttl_seconds)
            row.next_attempt_at_utc = None
            row.started_at_utc = now_utc
            row.attempt_count += 1
            session.flush()
            return _to_job(row)

    def _get_fenced_row(
        self,
        session: Session,
        *,
        job_id: str,
        lease_token: str,
    ) -> SubmissionJobORM:
        row = session.get(SubmissionJobORM, job_id)
        if (
            row is None
            or row.lease_token != lease_token
            or row.status not in (JobStatus.LEASED.value, JobStatus.RUNNING.value)
        ):
            raise StaleLeaseError(f"Lease token is no longer active for job '{job_id}'.")
        return row

    def mark_running(
        self,
        *,
        job_id: str,
        lease_token: str,
        lease_ttl_seconds: float,
        now_utc: datetime,
    ) -> SubmissionJob:
        """Transition a fenced LEASED job to RUNNING and move its submission to RUNNING."""
        with self._db.write_transaction() as session:
            row = self._get_fenced_row(session, job_id=job_id, lease_token=lease_token)
            row.status = JobStatus.RUNNING.value
            row.lease_expires_at_utc = now_utc + timedelta(seconds=lease_ttl_seconds)
            sub = session.get(SubmissionORM, row.submission_id)
            if sub is not None and sub.status == SubmissionStatus.QUEUED.value:
                sub.status = SubmissionStatus.RUNNING.value
            session.flush()
            return _to_job(row)

    def renew_lease(
        self,
        *,
        job_id: str,
        lease_token: str,
        lease_ttl_seconds: float,
        now_utc: datetime,
    ) -> SubmissionJob:
        """Extend lease TTL for an active in-flight job (heartbeat)."""
        with self._db.write_transaction() as session:
            row = self._get_fenced_row(session, job_id=job_id, lease_token=lease_token)
            row.lease_expires_at_utc = now_utc + timedelta(seconds=lease_ttl_seconds)
            session.flush()
            return _to_job(row)

    def complete_job(
        self,
        *,
        job_id: str,
        lease_token: str,
        now_utc: datetime,
        submission_status: SubmissionStatus = SubmissionStatus.COMPLETED,
    ) -> SubmissionJob:
        """Finalize a fenced job as COMPLETED and update its submission status atomically."""
        with self._db.write_transaction() as session:
            row = self._get_fenced_row(session, job_id=job_id, lease_token=lease_token)
            row.status = JobStatus.COMPLETED.value
            row.lease_expires_at_utc = None
            row.completed_at_utc = now_utc
            row.last_error_code = None
            sub = session.get(SubmissionORM, row.submission_id)
            if sub is not None and sub.status in (
                SubmissionStatus.QUEUED.value,
                SubmissionStatus.RUNNING.value,
            ):
                sub.status = submission_status.value
            session.flush()
            return _to_job(row)

    def fail_or_retry_job(
        self,
        *,
        job_id: str,
        lease_token: str,
        error_code: str,
        retryable: bool,
        now_utc: datetime,
        base_backoff_seconds: float = 2.0,
        max_backoff_seconds: float = 60.0,
    ) -> SubmissionJob:
        """Schedule bounded exponential retry or transition cleanly to terminal failure."""
        with self._db.write_transaction() as session:
            row = self._get_fenced_row(session, job_id=job_id, lease_token=lease_token)
            row.last_error_code = error_code[:64]
            row.worker_id = None
            row.lease_token = None
            row.lease_expires_at_utc = None

            if retryable and row.attempt_count < row.max_attempts:
                delay_s = calculate_backoff_seconds(
                    row.attempt_count,
                    base_seconds=base_backoff_seconds,
                    max_seconds=max_backoff_seconds,
                )
                row.status = JobStatus.RETRY_WAIT.value
                row.next_attempt_at_utc = now_utc + timedelta(seconds=delay_s)
            else:
                row.status = (
                    JobStatus.DEAD_LETTER.value if retryable else JobStatus.FAILED_FINAL.value
                )
                row.next_attempt_at_utc = None
                row.completed_at_utc = now_utc
                sub = session.get(SubmissionORM, row.submission_id)
                if sub is not None and sub.status in (
                    SubmissionStatus.QUEUED.value,
                    SubmissionStatus.RUNNING.value,
                ):
                    sub.status = SubmissionStatus.FAILED.value

            session.flush()
            return _to_job(row)

    def release_lease(
        self,
        *,
        job_id: str,
        lease_token: str,
        now_utc: datetime,
    ) -> SubmissionJob:
        """Return an unfinished job cleanly to PENDING during graceful shutdown."""
        _ = now_utc
        with self._db.write_transaction() as session:
            row = self._get_fenced_row(session, job_id=job_id, lease_token=lease_token)
            row.status = JobStatus.PENDING.value
            row.worker_id = None
            row.lease_token = None
            row.lease_expires_at_utc = None
            row.next_attempt_at_utc = None
            sub = session.get(SubmissionORM, row.submission_id)
            if sub is not None and sub.status == SubmissionStatus.RUNNING.value:
                sub.status = SubmissionStatus.QUEUED.value
            session.flush()
            return _to_job(row)

    def recover_expired_leases(self, *, now_utc: datetime) -> int:
        """Recover abandoned LEASED/RUNNING jobs past lease expiry (or dead-letter if maxed)."""
        with self._db.write_transaction() as session:
            stmt = select(SubmissionJobORM).where(
                SubmissionJobORM.status.in_((JobStatus.LEASED.value, JobStatus.RUNNING.value)),
                SubmissionJobORM.lease_expires_at_utc.is_not(None),
                SubmissionJobORM.lease_expires_at_utc < now_utc,
            )
            if not self._db.is_sqlite:
                # Prevent multi-worker reaper processes from double-recovering expired leases.
                stmt = stmt.with_for_update(skip_locked=True)
            expired = session.execute(stmt).scalars().all()
            recovered = 0
            for row in expired:
                if row.attempt_count >= row.max_attempts:
                    row.status = JobStatus.DEAD_LETTER.value
                    row.completed_at_utc = now_utc
                    row.last_error_code = row.last_error_code or "LEASE_EXPIRED_MAX_ATTEMPTS"
                    sub = session.get(SubmissionORM, row.submission_id)
                    if sub is not None and sub.status in (
                        SubmissionStatus.QUEUED.value,
                        SubmissionStatus.RUNNING.value,
                    ):
                        sub.status = SubmissionStatus.FAILED.value
                else:
                    row.status = JobStatus.PENDING.value
                    row.next_attempt_at_utc = None
                    sub = session.get(SubmissionORM, row.submission_id)
                    if sub is not None and sub.status == SubmissionStatus.RUNNING.value:
                        sub.status = SubmissionStatus.QUEUED.value
                row.worker_id = None
                row.lease_token = None
                row.lease_expires_at_utc = None
                recovered += 1
            session.flush()
            return recovered
