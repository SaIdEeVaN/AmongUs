"""Submission management service: auth, validation, dedupe, safe staging, durable queue."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from amongus_m6.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    RateLimitExceededError,
    UnauthorizedError,
    ValidationFailedError,
)
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import Submission, SubmissionJob
from amongus_m6.domain.enums import (
    AuditAction,
    JobPriorityLane,
    JobStatus,
    RoundPhase,
    SubmissionSource,
    SubmissionStatus,
    TeamStatus,
)
from amongus_m6.repositories.submission_repo import SubmissionRepository
from amongus_m6.sandbox.zip_validator import (
    ZipValidationError,
    ZipValidationLimits,
    validate_submission_zip,
)
from amongus_m6.services.audit_service import AuditService

if TYPE_CHECKING:
    from amongus_m6.core.clock import Clock
    from amongus_m6.core.config import Settings
    from amongus_m6.db.session import DatabaseManager
    from amongus_m6.integrations.ports import (
        IdentityAndTeamPort,
        RoundLifecyclePort,
        TestManifestPort,
    )
    from amongus_m6.sandbox.staging import SubmissionArchiveStore

_TEAM_ROLES = frozenset(
    {PrincipalRole.TEAM_CREWMATE, PrincipalRole.TEAM_DETECTIVE, PrincipalRole.TEAM_IMPOSTOR}
)
_STAFF_READ_ROLES = frozenset({PrincipalRole.ADMIN, PrincipalRole.JUDGE, PrincipalRole.MODERATOR})

# Explicit finite state machine for submission lifecycle (all 7 Phase 6 states).
ALLOWED_SUBMISSION_TRANSITIONS: dict[SubmissionStatus, frozenset[SubmissionStatus]] = {
    SubmissionStatus.RECEIVED: frozenset({SubmissionStatus.VALIDATING, SubmissionStatus.CANCELLED}),
    SubmissionStatus.VALIDATING: frozenset(
        {SubmissionStatus.QUEUED, SubmissionStatus.FAILED, SubmissionStatus.CANCELLED}
    ),
    SubmissionStatus.QUEUED: frozenset({SubmissionStatus.RUNNING, SubmissionStatus.CANCELLED}),
    SubmissionStatus.RUNNING: frozenset(
        {SubmissionStatus.COMPLETED, SubmissionStatus.FAILED, SubmissionStatus.CANCELLED}
    ),
    SubmissionStatus.COMPLETED: frozenset(),
    SubmissionStatus.FAILED: frozenset(),
    SubmissionStatus.CANCELLED: frozenset(),
}


@dataclass(frozen=True, slots=True)
class SubmissionIntakeResult:
    """Result returned after accepting (or idempotently replaying) a submission upload."""

    submission: Submission
    job: SubmissionJob
    duplicate_reused: bool


class SubmissionService:
    """Coordinates authenticated ZIP validation, staging, durable queueing, and status tracking."""

    def __init__(
        self,
        *,
        settings: Settings,
        db: DatabaseManager,
        clock: Clock,
        archive_store: SubmissionArchiveStore,
        identity_port: IdentityAndTeamPort,
        round_port: RoundLifecyclePort,
        manifest_port: TestManifestPort,
    ) -> None:
        self._settings = settings
        self._db = db
        self._clock = clock
        self._archive_store = archive_store
        self._identity = identity_port
        self._rounds = round_port
        self._manifests = manifest_port

    def authenticate_caller(self, session_token: str | None) -> AuthPrincipal:
        """Authenticate via Member 1 adapter (fail-closed)."""
        if not session_token:
            raise UnauthorizedError("Authentication token is required.")
        principal = self._identity.verify_session(session_token)
        if principal is None:
            raise UnauthorizedError("Invalid or expired session token.")
        return principal

    def _audit_rejection(
        self,
        *,
        event_id: str,
        principal: AuthPrincipal,
        resource_id: str,
        code: str,
        reason: str,
        request_id: str | None,
    ) -> None:
        with self._db.write_transaction() as session:
            AuditService.append_in_session(
                session,
                event_id=event_id,
                action=AuditAction.SUBMISSION_REJECTED,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="submission",
                resource_id=resource_id,
                occurred_at_utc=self._clock.now_utc(),
                reason=reason[:500],
                request_id=request_id,
                metadata={"rejection_code": code},
            )

    def submit_archive(
        self,
        *,
        session_token: str | None,
        round_id: str,
        source: SubmissionSource,
        idempotency_key: str,
        archive_bytes: bytes,
        is_reactor_check: bool = False,
        client_commit_sha: str | None = None,
        request_id: str | None = None,
    ) -> SubmissionIntakeResult:
        """Authenticate, validate, stage safely, deduplicate, and durably queue a ZIP upload."""
        principal = self.authenticate_caller(session_token)
        if principal.role not in _TEAM_ROLES or principal.team_id is None:
            raise ForbiddenError("Only authenticated team sessions may submit code.")

        team = self._identity.get_team(principal.team_id)
        if team is None:
            raise NotFoundError(f"Team '{principal.team_id}' not found.")
        if team.status == TeamStatus.DISQUALIFIED:
            raise ForbiddenError("Disqualified teams cannot submit code.")

        game_round = self._rounds.get_round(round_id)
        if game_round is None:
            raise NotFoundError(f"Round '{round_id}' not found.")
        if game_round.event_id != team.event_id:
            raise ForbiddenError("Team does not belong to this round's event.")

        allowed_phases = (
            {RoundPhase.ACTIVE_CODING, RoundPhase.CLUE_REVEAL}
            if source == SubmissionSource.SHIP_CLI_AUTO_HARD_STOP
            else {RoundPhase.ACTIVE_CODING}
        )
        if game_round.phase not in allowed_phases:
            raise ConflictError(
                f"Round '{round_id}' is not accepting '{source.value}' submissions "
                f"(phase: '{game_round.phase.value}')."
            )

        manifest = self._manifests.get_manifest(round_id)
        if manifest is None:
            raise NotFoundError(f"Test manifest for round '{round_id}' is unavailable.")

        submission_id = f"sub-{uuid.uuid4().hex[:24]}"
        job_id = f"job-{uuid.uuid4().hex[:24]}"

        limits = ZipValidationLimits(
            max_compressed_bytes=self._settings.max_upload_bytes,
            max_uncompressed_bytes=self._settings.max_uncompressed_bytes,
            max_file_bytes=self._settings.max_zip_file_bytes,
            max_entries=self._settings.max_zip_entries,
            max_compression_ratio=self._settings.max_zip_compression_ratio,
        )
        try:
            validated = validate_submission_zip(
                archive_bytes,
                allowlist_paths=manifest.allowlist_paths,
                limits=limits,
            )
        except ZipValidationError as exc:
            self._audit_rejection(
                event_id=team.event_id,
                principal=principal,
                resource_id=submission_id,
                code=exc.code,
                reason=str(exc),
                request_id=request_id,
            )
            raise ValidationFailedError(str(exc), extra={"code": exc.code}) from exc

        priority_lane = (
            JobPriorityLane.REACTOR_FIX
            if is_reactor_check
            else JobPriorityLane.ROUND_END_BATCH
            if source == SubmissionSource.SHIP_CLI_AUTO_HARD_STOP
            else JobPriorityLane.STANDARD_SUBMISSION
        )

        # Deduplicate by idempotency_key and archive SHA-256 BEFORE staging bytes.
        staged = False
        try:
            with self._db.write_transaction() as session:
                repo = SubmissionRepository(session)
                existing_by_idem = repo.get_submission_by_idempotency(
                    event_id=team.event_id,
                    team_id=team.team_id,
                    idempotency_key=idempotency_key,
                )
                if existing_by_idem is not None:
                    if (
                        existing_by_idem.round_id != round_id
                        or existing_by_idem.archive_sha256 != validated.archive_sha256
                    ):
                        raise ConflictError(
                            f"Idempotency key '{idempotency_key}' was already used for a "
                            "different submission."
                        )
                    existing_job = repo.get_job_by_submission_id(existing_by_idem.submission_id)
                    if existing_job is None:
                        raise ConflictError("Existing submission is missing its queue job.")
                    return SubmissionIntakeResult(
                        submission=existing_by_idem,
                        job=existing_job,
                        duplicate_reused=True,
                    )

                existing_by_hash = repo.get_submission_by_archive_sha256(
                    event_id=team.event_id,
                    round_id=round_id,
                    team_id=team.team_id,
                    archive_sha256=validated.archive_sha256,
                )
                if existing_by_hash is not None:
                    existing_job = repo.get_job_by_submission_id(existing_by_hash.submission_id)
                    if existing_job is not None:
                        return SubmissionIntakeResult(
                            submission=existing_by_hash,
                            job=existing_job,
                            duplicate_reused=True,
                        )

                pending_depth = repo.count_pending_jobs()
                if pending_depth >= self._settings.max_queue_depth:
                    raise RateLimitExceededError(
                        "Scoring queue is currently full; please retry shortly.",
                        headers={"Retry-After": "5"},
                    )

                self._archive_store.save_archive(
                    event_id=team.event_id,
                    round_id=round_id,
                    submission_id=submission_id,
                    archive_bytes=archive_bytes,
                )
                staged = True

                now = self._clock.now_utc()
                seq = repo.next_server_sequence(team.event_id, round_id)
                submission = Submission(
                    submission_id=submission_id,
                    event_id=team.event_id,
                    round_id=round_id,
                    team_id=team.team_id,
                    zone_id=team.zone_id,
                    source=source,
                    status=SubmissionStatus.QUEUED,
                    archive_sha256=validated.archive_sha256,
                    compressed_bytes=validated.compressed_bytes,
                    uncompressed_bytes=validated.uncompressed_bytes,
                    file_count=validated.file_count,
                    manifest_version=manifest.manifest_version,
                    is_reactor_check=is_reactor_check,
                    idempotency_key=idempotency_key,
                    client_commit_sha=client_commit_sha,
                    received_at_utc=now,
                    server_sequence=seq,
                )
                job = SubmissionJob(
                    job_id=job_id,
                    submission_id=submission_id,
                    round_id=round_id,
                    team_id=team.team_id,
                    priority_lane=priority_lane,
                    status=JobStatus.PENDING,
                    runs_required=self._settings.sandbox_runs_per_submission,
                    enqueued_at_utc=now,
                )
                saved_sub = repo.create_submission(submission)
                saved_job = repo.create_job(job)
                AuditService.append_in_session(
                    session,
                    event_id=team.event_id,
                    action=(
                        AuditAction.REACTOR_CHECK_REQUESTED
                        if is_reactor_check
                        else AuditAction.SUBMISSION_RECEIVED
                    ),
                    actor_id=principal.subject_id,
                    actor_role=principal.role.value,
                    resource_type="submission",
                    resource_id=saved_sub.submission_id,
                    occurred_at_utc=now,
                    reason=f"Accepted {source.value} submission ({validated.file_count} files)",
                    request_id=request_id,
                    metadata={
                        "round_id": round_id,
                        "team_id": team.team_id,
                        "job_id": saved_job.job_id,
                        "archive_sha256": validated.archive_sha256,
                        "priority_lane": priority_lane.value,
                        "allowlisted_files": list(validated.allowlisted_files),
                    },
                )
                return SubmissionIntakeResult(
                    submission=saved_sub,
                    job=saved_job,
                    duplicate_reused=False,
                )
        except Exception:
            if staged:
                self._archive_store.delete_archive(
                    event_id=team.event_id,
                    round_id=round_id,
                    submission_id=submission_id,
                )
            raise

    def get_submission(self, *, session_token: str | None, submission_id: str) -> Submission:
        principal = self.authenticate_caller(session_token)
        with self._db.read_session() as session:
            sub = SubmissionRepository(session).get_submission(submission_id)
        if sub is None:
            raise NotFoundError(f"Submission '{submission_id}' not found.")
        if principal.role not in _STAFF_READ_ROLES and principal.team_id != sub.team_id:
            raise ForbiddenError("You may only view your own team's submissions.")
        return sub

    def get_job(self, *, session_token: str | None, job_id: str) -> SubmissionJob:
        principal = self.authenticate_caller(session_token)
        with self._db.read_session() as session:
            job = SubmissionRepository(session).get_job(job_id)
        if job is None:
            raise NotFoundError(f"Job '{job_id}' not found.")
        if principal.role not in _STAFF_READ_ROLES and principal.team_id != job.team_id:
            raise ForbiddenError("You may only view your own team's jobs.")
        return job

    def transition_status(
        self,
        *,
        submission_id: str,
        new_status: SubmissionStatus,
        actor_id: str,
        actor_role: str,
        reason: str,
        request_id: str | None = None,
    ) -> Submission:
        """Advance submission status respecting the explicit Phase 6 state machine."""
        with self._db.write_transaction() as session:
            repo = SubmissionRepository(session)
            current = repo.get_submission(submission_id)
            if current is None:
                raise NotFoundError(f"Submission '{submission_id}' not found.")
            allowed = ALLOWED_SUBMISSION_TRANSITIONS[current.status]
            if new_status not in allowed:
                raise ConflictError(
                    f"Illegal submission status transition: "
                    f"'{current.status.value}' -> '{new_status.value}'."
                )
            updated = repo.update_submission_status(submission_id, new_status)
            AuditService.append_in_session(
                session,
                event_id=updated.event_id,
                action=(
                    AuditAction.SUBMISSION_CANCELLED
                    if new_status == SubmissionStatus.CANCELLED
                    else AuditAction.SUBMISSION_STATUS_CHANGED
                ),
                actor_id=actor_id,
                actor_role=actor_role,
                resource_type="submission",
                resource_id=updated.submission_id,
                occurred_at_utc=self._clock.now_utc(),
                reason=reason,
                request_id=request_id,
                metadata={
                    "from_status": current.status.value,
                    "to_status": new_status.value,
                },
            )
            return updated

    def cancel_submission(
        self,
        *,
        session_token: str | None,
        submission_id: str,
        reason: str,
        request_id: str | None = None,
    ) -> Submission:
        """Cancel a queued (unstarted) submission and its pending queue job atomically."""
        principal = self.authenticate_caller(session_token)
        with self._db.write_transaction() as session:
            repo = SubmissionRepository(session)
            current = repo.get_submission(submission_id)
            if current is None:
                raise NotFoundError(f"Submission '{submission_id}' not found.")
            if principal.role != PrincipalRole.ADMIN and principal.team_id != current.team_id:
                raise ForbiddenError("Only the owning team or an admin may cancel a submission.")
            if current.status not in (
                SubmissionStatus.RECEIVED,
                SubmissionStatus.VALIDATING,
                SubmissionStatus.QUEUED,
            ):
                raise ConflictError(f"Cannot cancel submission in status '{current.status.value}'.")
            now = self._clock.now_utc()
            updated = repo.update_submission_status(submission_id, SubmissionStatus.CANCELLED)
            job = repo.get_job_by_submission_id(submission_id)
            if job is not None and job.status == JobStatus.PENDING:
                repo.cancel_job(job.job_id, completed_at_utc=now)
            AuditService.append_in_session(
                session,
                event_id=updated.event_id,
                action=AuditAction.SUBMISSION_CANCELLED,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="submission",
                resource_id=updated.submission_id,
                occurred_at_utc=now,
                reason=reason,
                request_id=request_id,
                metadata={"previous_status": current.status.value},
            )
            return updated
