"""Admin, Judge, Moderator staff API service and manual Google Forms/Sheets fallbacks."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from amongus_m6.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationFailedError,
)
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.enums import AuditAction, TeamStatus, TestOutcome
from amongus_m6.domain.manual_fallbacks import (
    parse_google_forms_votes_csv,
    render_votes_sheets_csv,
)
from amongus_m6.domain.voting import tally_ballots
from amongus_m6.repositories.audit_repo import AuditEventRepository
from amongus_m6.repositories.idempotency_repo import IdempotencyReceipt, IdempotencyRepository
from amongus_m6.repositories.submission_repo import SubmissionRepository
from amongus_m6.repositories.voting_repo import VotingRepository
from amongus_m6.services.audit_service import AuditService

if TYPE_CHECKING:
    from amongus_m6.core.clock import Clock
    from amongus_m6.db.session import DatabaseManager
    from amongus_m6.domain.contracts import AuditEvent, TestResult, VoteResult
    from amongus_m6.integrations.ports import IdentityAndTeamPort, RoundLifecyclePort

_ADMIN_OR_JUDGE = frozenset({PrincipalRole.ADMIN, PrincipalRole.JUDGE})
_VOTE_FALLBACK_ROLES = frozenset(
    {PrincipalRole.ADMIN, PrincipalRole.JUDGE, PrincipalRole.MODERATOR}
)


@dataclass(frozen=True, slots=True)
class FormsImportSummary:
    """Outcome summary returned after importing a Google Forms fallback CSV."""

    event_id: str
    round_id: str
    zone_id: str
    imported_count: int
    skipped_existing_count: int
    dry_run: bool
    ballot_ids: tuple[str, ...]


class AdminService:
    """Handles privileged staff operations: overrides, audit reads, and voting CSV fallbacks."""

    def __init__(
        self,
        *,
        db: DatabaseManager,
        clock: Clock,
        identity_port: IdentityAndTeamPort,
        round_port: RoundLifecyclePort,
    ) -> None:
        self._db = db
        self._clock = clock
        self._identity = identity_port
        self._rounds = round_port

    def authenticate_staff(
        self,
        session_token: str | None,
        *,
        allowed_roles: frozenset[PrincipalRole],
        action: str,
    ) -> AuthPrincipal:
        """Verify Member 1 session token and enforce required staff role (fail closed)."""
        if not session_token:
            raise UnauthorizedError("Authentication token is required.")
        principal = self._identity.verify_session(session_token)
        if principal is None:
            raise UnauthorizedError("Invalid or expired session token.")
        if principal.role not in allowed_roles:
            raise ForbiddenError(
                f"Role '{principal.role.value}' is not authorized to perform '{action}'."
            )
        return principal

    def _require_zone_access(self, principal: AuthPrincipal, zone_id: str) -> None:
        if principal.role == PrincipalRole.MODERATOR and principal.zone_id != zone_id:
            raise ForbiddenError(f"Moderator is not authorized to operate on zone '{zone_id}'.")

    def override_flaky_test(
        self,
        *,
        session_token: str | None,
        submission_id: str,
        test_id: str,
        override_outcome: TestOutcome,
        reason: str,
        idempotency_key: str,
        request_id: str | None = None,
    ) -> TestResult:
        """Apply an audited, idempotent Judge/Admin flaky-test override with mandatory reason."""
        principal = self.authenticate_staff(
            session_token,
            allowed_roles=_ADMIN_OR_JUDGE,
            action="override_flaky_test",
        )
        clean_reason = reason.strip()
        if len(clean_reason) < 3:
            raise ValidationFailedError("Flaky-test override requires a mandatory reason.")

        req_digest = hashlib.sha256(
            json.dumps(
                {
                    "submission_id": submission_id,
                    "test_id": test_id,
                    "override_outcome": override_outcome.value,
                    "reason": clean_reason,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        now = self._clock.now_utc()

        with self._db.write_transaction() as session:
            idem_repo = IdempotencyRepository(session)
            sub_repo = SubmissionRepository(session)

            existing = idem_repo.get(
                scope="flaky_test_override",
                idempotency_key=idempotency_key,
            )
            if existing is not None:
                if existing.request_sha256 != req_digest:
                    raise ConflictError(
                        "Idempotency key was already used for a different flaky-test override."
                    )
                for row in sub_repo.list_test_results(submission_id):
                    if row.test_id == test_id and row.overridden:
                        return row
                raise NotFoundError(
                    f"Overridden test result '{test_id}' not found for '{submission_id}'."
                )

            submission = sub_repo.get_submission(submission_id)
            if submission is None:
                raise NotFoundError(f"Submission '{submission_id}' not found.")

            updated = sub_repo.override_test_result(
                submission_id=submission_id,
                test_id=test_id,
                override_outcome=override_outcome,
                override_reason=clean_reason,
                overridden_by=principal.subject_id,
                overridden_at_utc=now,
            )
            idem_repo.record(
                IdempotencyReceipt(
                    scope="flaky_test_override",
                    idempotency_key=idempotency_key,
                    request_sha256=req_digest,
                    resource_id=f"{submission_id}:{test_id}",
                    status_code=200,
                    created_at_utc=now,
                )
            )
            AuditService.append_in_session(
                session,
                event_id=submission.event_id,
                action=AuditAction.FLAKY_TEST_OVERRIDDEN,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="test_result",
                resource_id=submission_id,
                reason=clean_reason,
                request_id=request_id,
                metadata={
                    "submission_id": submission_id,
                    "test_id": test_id,
                    "original_outcome": updated.outcome.value,
                    "override_outcome": override_outcome.value,
                    "run_number": updated.run_number,
                },
                occurred_at_utc=now,
            )
            return updated

    def list_audit_events(
        self,
        *,
        session_token: str | None,
        event_id: str,
        limit: int = 50,
    ) -> tuple[AuditEvent, ...]:
        """Return recent append-only audit log records (Admin/Judge only)."""
        self.authenticate_staff(
            session_token,
            allowed_roles=_ADMIN_OR_JUDGE,
            action="list_audit_events",
        )
        with self._db.read_session() as session:
            return AuditEventRepository(session).list_events(event_id=event_id, limit=limit)

    def import_google_forms_csv(
        self,
        *,
        session_token: str | None,
        event_id: str,
        round_id: str,
        zone_id: str,
        csv_text: str,
        dry_run: bool = False,
        request_id: str | None = None,
    ) -> FormsImportSummary:
        """Validate and atomically import a Google Forms fallback vote CSV."""
        principal = self.authenticate_staff(
            session_token,
            allowed_roles=_VOTE_FALLBACK_ROLES,
            action="import_google_forms_csv",
        )
        self._require_zone_access(principal, zone_id)

        game_round = self._rounds.get_round(round_id)
        if game_round is None or game_round.event_id != event_id:
            raise NotFoundError(f"Round '{round_id}' not found for event '{event_id}'.")

        zone_teams = tuple(
            t for t in self._identity.list_zone_teams(zone_id) if t.event_id == event_id
        )
        zone_team_ids = {t.team_id for t in zone_teams}
        active_voter_ids = {t.team_id for t in zone_teams if t.status == TeamStatus.ACTIVE}
        now = self._clock.now_utc()

        parsed = parse_google_forms_votes_csv(
            csv_text,
            event_id=event_id,
            round_id=round_id,
            zone_id=zone_id,
            default_cast_at_utc=now,
            active_voter_team_ids=active_voter_ids,
            zone_team_ids=zone_team_ids,
        )
        if parsed.errors:
            raise ValidationFailedError(
                "Google Forms CSV failed validation.",
                extra={
                    "errors": [
                        {"row": err.row_number, "code": err.code, "message": err.message}
                        for err in parsed.errors
                    ]
                },
            )

        if dry_run:
            return FormsImportSummary(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
                imported_count=len(parsed.ballots),
                skipped_existing_count=0,
                dry_run=True,
                ballot_ids=tuple(b.ballot_id for b in parsed.ballots),
            )

        imported_ids: list[str] = []
        skipped_existing = 0
        with self._db.write_transaction() as session:
            voting_repo = VotingRepository(session)
            if voting_repo.get_vote_result(event_id=event_id, round_id=round_id, zone_id=zone_id):
                raise ConflictError(
                    "Cannot import fallback ballots after the zone round has already been tallied."
                )
            existing_ballots = voting_repo.list_zone_ballots(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
            )
            by_voter = {b.voter_team_id: b for b in existing_ballots}
            for ballot in parsed.ballots:
                prior = by_voter.get(ballot.voter_team_id)
                if prior is not None:
                    if prior.ballot_id == ballot.ballot_id:
                        skipped_existing += 1
                        continue
                    raise ConflictError(
                        f"Team '{ballot.voter_team_id}' already has a different ballot recorded."
                    )
                voting_repo.save_ballot(ballot)
                imported_ids.append(ballot.ballot_id)

            AuditService.append_in_session(
                session,
                event_id=event_id,
                action=AuditAction.MANUAL_FALLBACK_IMPORTED,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="google_forms_vote_import",
                resource_id=f"{round_id}:{zone_id}",
                reason="Imported Google Forms fallback voting CSV",
                request_id=request_id,
                metadata={
                    "round_id": round_id,
                    "zone_id": zone_id,
                    "imported_count": len(imported_ids),
                    "skipped_existing_count": skipped_existing,
                },
                occurred_at_utc=now,
            )

        return FormsImportSummary(
            event_id=event_id,
            round_id=round_id,
            zone_id=zone_id,
            imported_count=len(imported_ids),
            skipped_existing_count=skipped_existing,
            dry_run=False,
            ballot_ids=tuple(imported_ids),
        )

    def export_votes_sheets_csv(
        self,
        *,
        session_token: str | None,
        event_id: str,
        round_id: str,
        zone_id: str,
        request_id: str | None = None,
    ) -> tuple[str, VoteResult]:
        """Export Google Sheets-compatible vote CSV (tallying preview if not yet finalized)."""
        principal = self.authenticate_staff(
            session_token,
            allowed_roles=_VOTE_FALLBACK_ROLES,
            action="export_votes_sheets_csv",
        )
        self._require_zone_access(principal, zone_id)
        now = self._clock.now_utc()

        with self._db.write_transaction() as session:
            voting_repo = VotingRepository(session)
            ballots = voting_repo.list_zone_ballots(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
            )
            vote_result = voting_repo.get_vote_result(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
            )
            if vote_result is None:
                vote_result = tally_ballots(
                    event_id=event_id,
                    round_id=round_id,
                    zone_id=zone_id,
                    ballots=ballots,
                    tallied_at_utc=now,
                )
            AuditService.append_in_session(
                session,
                event_id=event_id,
                action=AuditAction.EXPORT_GENERATED,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="votes_sheets_export",
                resource_id=f"{round_id}:{zone_id}",
                reason="Authorized Google Sheets-compatible vote CSV export",
                request_id=request_id,
                metadata={
                    "round_id": round_id,
                    "zone_id": zone_id,
                    "ballot_count": len(ballots),
                    "outcome": vote_result.outcome.value,
                },
                occurred_at_utc=now,
            )

        csv_text = render_votes_sheets_csv(
            event_id=event_id,
            round_id=round_id,
            zone_id=zone_id,
            ballots=ballots,
            vote_result=vote_result,
        )
        return csv_text, vote_result
