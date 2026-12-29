"""Repository for submissions, durable scoring jobs, and test results."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from amongus_m6.core.errors import ConflictError, NotFoundError
from amongus_m6.db.models import SubmissionJobORM, SubmissionORM, TestResultORM
from amongus_m6.domain.contracts import Submission, SubmissionJob, TestResult
from amongus_m6.domain.enums import (
    JobPriorityLane,
    JobStatus,
    SubmissionSource,
    SubmissionStatus,
    TestOutcome,
    TestVisibility,
)

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.orm import Session


def _to_submission(row: SubmissionORM) -> Submission:
    return Submission(
        submission_id=row.submission_id,
        event_id=row.event_id,
        round_id=row.round_id,
        team_id=row.team_id,
        zone_id=row.zone_id,
        source=SubmissionSource(row.source),
        status=SubmissionStatus(row.status),
        archive_sha256=row.archive_sha256,
        compressed_bytes=row.compressed_bytes,
        uncompressed_bytes=row.uncompressed_bytes,
        file_count=row.file_count,
        manifest_version=row.manifest_version,
        is_reactor_check=row.is_reactor_check,
        idempotency_key=row.idempotency_key,
        client_commit_sha=row.client_commit_sha,
        received_at_utc=row.received_at_utc,
        server_sequence=row.server_sequence,
    )


def _to_job(row: SubmissionJobORM) -> SubmissionJob:
    return SubmissionJob(
        job_id=row.job_id,
        submission_id=row.submission_id,
        round_id=row.round_id,
        team_id=row.team_id,
        priority_lane=JobPriorityLane(row.priority_lane),
        status=JobStatus(row.status),
        attempt_count=row.attempt_count,
        max_attempts=row.max_attempts,
        runs_required=row.runs_required,
        worker_id=row.worker_id,
        lease_token=row.lease_token,
        lease_expires_at_utc=row.lease_expires_at_utc,
        enqueued_at_utc=row.enqueued_at_utc,
        started_at_utc=row.started_at_utc,
        completed_at_utc=row.completed_at_utc,
        last_error_code=row.last_error_code,
    )


def _to_test_result(row: TestResultORM) -> TestResult:
    return TestResult(
        submission_id=row.submission_id,
        test_id=row.test_id,
        visibility=TestVisibility(row.visibility),
        bug_id=row.bug_id,
        run_number=row.run_number,
        outcome=TestOutcome(row.outcome),
        duration_ms=row.duration_ms,
        is_median_selected=row.is_median_selected,
        is_double_time_marked=row.is_double_time_marked,
        overridden=row.overridden,
        override_outcome=TestOutcome(row.override_outcome) if row.override_outcome else None,
        override_reason=row.override_reason,
        overridden_by=row.overridden_by,
        overridden_at_utc=row.overridden_at_utc,
    )


class SubmissionRepository:
    """SQLAlchemy repository managing submissions, jobs, and per-test results."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def next_server_sequence(self, event_id: str, round_id: str) -> int:
        stmt = select(func.coalesce(func.max(SubmissionORM.server_sequence), 0)).where(
            SubmissionORM.event_id == event_id,
            SubmissionORM.round_id == round_id,
        )
        current = int(self._session.execute(stmt).scalar_one())
        return current + 1

    def create_submission(self, submission: Submission) -> Submission:
        row = SubmissionORM(
            submission_id=submission.submission_id,
            event_id=submission.event_id,
            round_id=submission.round_id,
            team_id=submission.team_id,
            zone_id=submission.zone_id,
            source=submission.source.value,
            status=submission.status.value,
            archive_sha256=submission.archive_sha256,
            compressed_bytes=submission.compressed_bytes,
            uncompressed_bytes=submission.uncompressed_bytes,
            file_count=submission.file_count,
            manifest_version=submission.manifest_version,
            is_reactor_check=submission.is_reactor_check,
            idempotency_key=submission.idempotency_key,
            client_commit_sha=submission.client_commit_sha,
            received_at_utc=submission.received_at_utc,
            server_sequence=submission.server_sequence,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError("Duplicate submission ID, sequence, or idempotency key.") from exc
        return _to_submission(row)

    def get_submission(self, submission_id: str) -> Submission | None:
        row = self._session.get(SubmissionORM, submission_id)
        return _to_submission(row) if row is not None else None

    def get_submission_by_idempotency(
        self,
        *,
        event_id: str,
        team_id: str,
        idempotency_key: str,
    ) -> Submission | None:
        stmt = select(SubmissionORM).where(
            SubmissionORM.event_id == event_id,
            SubmissionORM.team_id == team_id,
            SubmissionORM.idempotency_key == idempotency_key,
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        return _to_submission(row) if row is not None else None

    def get_submission_by_archive_sha256(
        self,
        *,
        event_id: str,
        round_id: str,
        team_id: str,
        archive_sha256: str,
    ) -> Submission | None:
        """Return an existing non-cancelled, non-failed submission with identical archive hash."""
        stmt = (
            select(SubmissionORM)
            .where(
                SubmissionORM.event_id == event_id,
                SubmissionORM.round_id == round_id,
                SubmissionORM.team_id == team_id,
                SubmissionORM.archive_sha256 == archive_sha256,
                SubmissionORM.status.notin_(
                    (SubmissionStatus.CANCELLED.value, SubmissionStatus.FAILED.value)
                ),
            )
            .order_by(SubmissionORM.server_sequence.desc())
            .limit(1)
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        return _to_submission(row) if row is not None else None

    def get_job_by_submission_id(self, submission_id: str) -> SubmissionJob | None:
        stmt = (
            select(SubmissionJobORM)
            .where(SubmissionJobORM.submission_id == submission_id)
            .order_by(SubmissionJobORM.enqueued_at_utc.desc())
            .limit(1)
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        return _to_job(row) if row is not None else None

    def cancel_job(self, job_id: str, *, completed_at_utc: datetime) -> SubmissionJob:
        row = self._session.get(SubmissionJobORM, job_id)
        if row is None:
            raise NotFoundError(f"Job '{job_id}' not found.")
        row.status = JobStatus.CANCELLED.value
        row.lease_expires_at_utc = None
        row.completed_at_utc = completed_at_utc
        self._session.flush()
        return _to_job(row)

    def list_team_submissions(
        self,
        *,
        event_id: str,
        round_id: str,
        team_id: str,
    ) -> tuple[Submission, ...]:
        stmt = (
            select(SubmissionORM)
            .where(
                SubmissionORM.event_id == event_id,
                SubmissionORM.round_id == round_id,
                SubmissionORM.team_id == team_id,
            )
            .order_by(SubmissionORM.server_sequence.asc())
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_submission(row) for row in rows)

    def update_submission_status(
        self,
        submission_id: str,
        new_status: SubmissionStatus,
    ) -> Submission:
        row = self._session.get(SubmissionORM, submission_id)
        if row is None:
            raise NotFoundError(f"Submission '{submission_id}' not found.")
        row.status = new_status.value
        self._session.flush()
        return _to_submission(row)

    def create_job(self, job: SubmissionJob) -> SubmissionJob:
        row = SubmissionJobORM(
            job_id=job.job_id,
            submission_id=job.submission_id,
            round_id=job.round_id,
            team_id=job.team_id,
            priority_lane=job.priority_lane.value,
            status=job.status.value,
            attempt_count=job.attempt_count,
            max_attempts=job.max_attempts,
            runs_required=job.runs_required,
            worker_id=job.worker_id,
            lease_token=job.lease_token,
            lease_expires_at_utc=job.lease_expires_at_utc,
            enqueued_at_utc=job.enqueued_at_utc,
            started_at_utc=job.started_at_utc,
            completed_at_utc=job.completed_at_utc,
            last_error_code=job.last_error_code,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError("Duplicate job ID or missing submission reference.") from exc
        return _to_job(row)

    def get_job(self, job_id: str) -> SubmissionJob | None:
        row = self._session.get(SubmissionJobORM, job_id)
        return _to_job(row) if row is not None else None

    def lease_job(
        self,
        job_id: str,
        *,
        worker_id: str,
        lease_token: str,
        lease_expires_at_utc: datetime,
        started_at_utc: datetime,
    ) -> SubmissionJob:
        row = self._session.get(SubmissionJobORM, job_id)
        if row is None:
            raise NotFoundError(f"Job '{job_id}' not found.")
        row.status = JobStatus.LEASED.value
        row.worker_id = worker_id
        row.lease_token = lease_token
        row.lease_expires_at_utc = lease_expires_at_utc
        row.started_at_utc = started_at_utc
        row.attempt_count += 1
        self._session.flush()
        return _to_job(row)

    def complete_job(self, job_id: str, *, completed_at_utc: datetime) -> SubmissionJob:
        row = self._session.get(SubmissionJobORM, job_id)
        if row is None:
            raise NotFoundError(f"Job '{job_id}' not found.")
        row.status = JobStatus.COMPLETED.value
        row.lease_expires_at_utc = None
        row.completed_at_utc = completed_at_utc
        self._session.flush()
        return _to_job(row)

    def count_pending_jobs(self) -> int:
        stmt = select(func.count(SubmissionJobORM.job_id)).where(
            SubmissionJobORM.status.in_(
                (
                    JobStatus.PENDING.value,
                    JobStatus.LEASED.value,
                    JobStatus.RUNNING.value,
                    JobStatus.RETRY_WAIT.value,
                )
            )
        )
        return int(self._session.execute(stmt).scalar_one())

    def add_test_result(self, result: TestResult) -> TestResult:
        row = TestResultORM(
            submission_id=result.submission_id,
            test_id=result.test_id,
            visibility=result.visibility.value,
            bug_id=result.bug_id,
            run_number=result.run_number,
            outcome=result.outcome.value,
            duration_ms=result.duration_ms,
            is_median_selected=result.is_median_selected,
            is_double_time_marked=result.is_double_time_marked,
            overridden=result.overridden,
            override_outcome=result.override_outcome.value if result.override_outcome else None,
            override_reason=result.override_reason,
            overridden_by=result.overridden_by,
            overridden_at_utc=result.overridden_at_utc,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError("Duplicate test result for (submission, test_id, run).") from exc
        return _to_test_result(row)

    def list_test_results(self, submission_id: str) -> tuple[TestResult, ...]:
        stmt = (
            select(TestResultORM)
            .where(TestResultORM.submission_id == submission_id)
            .order_by(TestResultORM.run_number.asc(), TestResultORM.test_id.asc())
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_test_result(row) for row in rows)

    def list_event_submission_rows(
        self,
        *,
        event_id: str,
    ) -> tuple[tuple[str, str, str, str, bool, datetime, int], ...]:
        """Fetch lightweight submission tuples for event-wide tie-break metric queries."""
        stmt = select(
            SubmissionORM.submission_id,
            SubmissionORM.round_id,
            SubmissionORM.team_id,
            SubmissionORM.status,
            SubmissionORM.is_reactor_check,
            SubmissionORM.received_at_utc,
            SubmissionORM.server_sequence,
        ).where(SubmissionORM.event_id == event_id)
        rows = self._session.execute(stmt).all()
        return tuple((r[0], r[1], r[2], r[3], bool(r[4]), r[5], int(r[6])) for r in rows)

    def list_test_results_for_submissions(
        self,
        submission_ids: tuple[str, ...],
    ) -> tuple[tuple[str, str, str, bool, str, bool, str | None], ...]:
        """Fetch lightweight test outcome tuples across specific submission IDs."""
        if not submission_ids:
            return ()
        stmt = select(
            TestResultORM.submission_id,
            TestResultORM.test_id,
            TestResultORM.visibility,
            TestResultORM.is_median_selected,
            TestResultORM.outcome,
            TestResultORM.overridden,
            TestResultORM.override_outcome,
        ).where(TestResultORM.submission_id.in_(submission_ids))
        rows = self._session.execute(stmt).all()
        return tuple((r[0], r[1], r[2], bool(r[3]), r[4], bool(r[5]), r[6]) for r in rows)

    def override_test_result(
        self,
        *,
        submission_id: str,
        test_id: str,
        override_outcome: TestOutcome,
        override_reason: str,
        overridden_by: str,
        overridden_at_utc: datetime,
    ) -> TestResult:
        """Apply a judge override to the median-selected (or latest) run of `(sub, test_id)`."""
        stmt = (
            select(TestResultORM)
            .where(
                TestResultORM.submission_id == submission_id,
                TestResultORM.test_id == test_id,
            )
            .order_by(TestResultORM.is_median_selected.desc(), TestResultORM.run_number.desc())
            .limit(1)
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        if row is None:
            raise NotFoundError(
                f"Test result '{test_id}' not found for submission '{submission_id}'."
            )
        row.overridden = True
        row.override_outcome = override_outcome.value
        row.override_reason = override_reason.strip()
        row.overridden_by = overridden_by
        row.overridden_at_utc = overridden_at_utc
        self._session.flush()
        return _to_test_result(row)
