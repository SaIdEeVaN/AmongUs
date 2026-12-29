"""Voting service coordinating ballots, tally, bonuses, moderator confirmation, and Member 2."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from amongus_m6.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationFailedError,
)
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import Ballot, Ejection, VoteResult
from amongus_m6.domain.enums import (
    AuditAction,
    DropWindow,
    EjectionConfirmationStatus,
    EjectionOutcome,
    OrbitMartModule,
    TeamRole,
    TeamStatus,
)
from amongus_m6.domain.voting import (
    VotingBonusPolicy,
    calculate_voting_bonuses,
    is_voting_window_open,
    tally_ballots,
)
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.repositories.voting_repo import VotingRepository
from amongus_m6.services.audit_service import AuditService

if TYPE_CHECKING:
    from amongus_m6.core.clock import Clock
    from amongus_m6.db.session import DatabaseManager
    from amongus_m6.integrations.ports import (
        IdentityAndTeamPort,
        RoundLifecyclePort,
        SabotageEventsPort,
    )

_TEAM_ROLES = frozenset(
    {PrincipalRole.TEAM_CREWMATE, PrincipalRole.TEAM_DETECTIVE, PrincipalRole.TEAM_IMPOSTOR}
)
_STAFF_TALLY_ROLES = frozenset(
    {
        PrincipalRole.MODERATOR,
        PrincipalRole.JUDGE,
        PrincipalRole.ADMIN,
        PrincipalRole.SERVICE_INTERNAL,
    }
)
_CONFIRM_ROLES = frozenset({PrincipalRole.MODERATOR, PrincipalRole.ADMIN})


@dataclass(frozen=True, slots=True)
class TallyExecutionResult:
    """Outcome of tallying a zone's ballots and creating the ejection record."""

    vote_result: VoteResult
    ejection: Ejection
    bonus_transactions_posted: int


class VotingService:
    """Orchestrates ballots, window/eligibility checks, tally, bonuses, and ejection hand-off."""

    def __init__(
        self,
        *,
        db: DatabaseManager,
        clock: Clock,
        identity_port: IdentityAndTeamPort,
        round_port: RoundLifecyclePort,
        sabotage_port: SabotageEventsPort,
        bonus_policy: VotingBonusPolicy | None = None,
    ) -> None:
        self._db = db
        self._clock = clock
        self._identity = identity_port
        self._rounds = round_port
        self._sabotages = sabotage_port
        self._bonus_policy = bonus_policy or VotingBonusPolicy()

    def _authenticate(self, session_token: str | None) -> AuthPrincipal:
        if not session_token:
            raise UnauthorizedError("Authentication token is required.")
        principal = self._identity.verify_session(session_token)
        if principal is None:
            raise UnauthorizedError("Invalid or expired session token.")
        return principal

    def cast_ballot(
        self,
        *,
        session_token: str | None,
        event_id: str,
        round_id: str,
        suspect_team_id: str | None,
        is_skip: bool,
        module_id: OrbitMartModule | None,
        drop_window: DropWindow | None,
        idempotency_key: str,
        request_id: str | None = None,
    ) -> Ballot:
        """Validate team eligibility, voting window, uniqueness, and persist one ballot."""
        principal = self._authenticate(session_token)
        if principal.role not in _TEAM_ROLES or principal.team_id is None:
            raise ForbiddenError("Only active team sessions may cast ballots.")

        voter = self._identity.get_team(principal.team_id)
        if voter is None:
            raise NotFoundError(f"Team '{principal.team_id}' not found.")
        if voter.event_id != event_id:
            raise ForbiddenError("Team does not belong to this event.")
        if voter.status != TeamStatus.ACTIVE:
            raise ForbiddenError(f"Teams with status '{voter.status.value}' cannot vote.")

        game_round = self._rounds.get_round(round_id)
        if game_round is None:
            raise NotFoundError(f"Round '{round_id}' not found.")
        if game_round.event_id != event_id:
            raise ForbiddenError("Round does not belong to this event.")

        now = self._clock.now_utc()
        if now < game_round.voting_open_at_utc:
            raise ConflictError("Voting window has not opened yet.")
        if not is_voting_window_open(
            now_utc=now,
            voting_open_at_utc=game_round.voting_open_at_utc,
            voting_close_at_utc=game_round.voting_close_at_utc,
        ):
            raise ConflictError("Voting window has closed.")

        if not is_skip:
            if suspect_team_id is None:
                raise ValidationFailedError("suspect_team_id is required for non-skip ballots.")
            if suspect_team_id == voter.team_id:
                raise ValidationFailedError("A team cannot vote for itself.")
            suspect = self._identity.get_team(suspect_team_id)
            if suspect is None or suspect.event_id != event_id or suspect.zone_id != voter.zone_id:
                raise ValidationFailedError("Suspect team must be a valid team in the same zone.")
            if suspect.status != TeamStatus.ACTIVE:
                raise ConflictError("Cannot vote for a team that is no longer active.")
        elif suspect_team_id is not None:
            raise ValidationFailedError("Skip ballot must not include suspect_team_id.")

        ballot = Ballot(
            ballot_id=f"bal-{uuid.uuid4().hex[:24]}",
            event_id=event_id,
            round_id=round_id,
            zone_id=voter.zone_id,
            voter_team_id=voter.team_id,
            suspect_team_id=suspect_team_id,
            is_skip=is_skip,
            module_id=module_id,
            drop_window=drop_window,
            idempotency_key=idempotency_key,
            cast_at_utc=now,
        )

        with self._db.write_transaction() as session:
            repo = VotingRepository(session)
            existing = [
                b
                for b in repo.list_zone_ballots(
                    event_id=event_id,
                    round_id=round_id,
                    zone_id=voter.zone_id,
                )
                if b.voter_team_id == voter.team_id
            ]
            if existing:
                prior = existing[0]
                if (
                    prior.idempotency_key == idempotency_key
                    and prior.is_skip == is_skip
                    and prior.suspect_team_id == suspect_team_id
                    and prior.module_id == module_id
                    and prior.drop_window == drop_window
                ):
                    return prior
                raise ConflictError("Team has already cast a ballot for this round.")

            saved = repo.save_ballot(ballot)
            AuditService.append_in_session(
                session,
                event_id=event_id,
                action=AuditAction.BALLOT_CAST,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="ballot",
                resource_id=saved.ballot_id,
                occurred_at_utc=now,
                request_id=request_id,
                metadata={
                    "round_id": round_id,
                    "zone_id": voter.zone_id,
                    "is_skip": is_skip,
                },
            )
            return saved

    def _post_voting_bonuses_in_session(
        self,
        session: object,
        *,
        principal: AuthPrincipal,
        event_id: str,
        round_id: str,
        zone_id: str,
        ejected_team_id: str | None,
        occurred_at_utc: object,
        request_id: str | None,
    ) -> int:
        vrepo = VotingRepository(session)  # type: ignore[arg-type]
        lrepo = ScoreLedgerRepository(session)  # type: ignore[arg-type]
        zone_teams = self._identity.list_zone_teams(zone_id)
        team_roles: dict[str, TeamRole] = {t.team_id: t.role for t in zone_teams}
        sabotages = self._sabotages.list_round_sabotages(round_id, zone_id=zone_id)
        ballots = vrepo.list_zone_ballots(
            event_id=event_id,
            round_id=round_id,
            zone_id=zone_id,
        )
        bonus_txs = calculate_voting_bonuses(
            event_id=event_id,
            round_id=round_id,
            ballots=ballots,
            team_roles=team_roles,
            round_sabotages=sabotages,
            ejected_team_id=ejected_team_id,
            created_at_utc=occurred_at_utc,  # type: ignore[arg-type]
            policy=self._bonus_policy,
        )
        posted = 0
        for tx in bonus_txs:
            if (
                lrepo.get_by_idempotency_key(
                    event_id=tx.event_id,
                    idempotency_key=tx.idempotency_key,
                )
                is not None
            ):
                continue
            saved_tx = lrepo.append(tx)
            posted += 1
            AuditService.append_in_session(
                session,  # type: ignore[arg-type]
                event_id=event_id,
                action=AuditAction.LEDGER_TRANSACTION_POSTED,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="score_transaction",
                resource_id=saved_tx.transaction_id,
                occurred_at_utc=occurred_at_utc,  # type: ignore[arg-type]
                reason=saved_tx.reason,
                request_id=request_id,
                metadata={
                    "team_id": saved_tx.team_id,
                    "event_type": saved_tx.event_type.value,
                    "points_delta": format(saved_tx.points_delta, "f"),
                },
            )
        return posted

    def tally_zone_votes(
        self,
        *,
        session_token: str | None,
        event_id: str,
        round_id: str,
        zone_id: str,
        request_id: str | None = None,
    ) -> TallyExecutionResult:
        """Tally ballots, create pending ejection (if selected), and defer bonuses until confirmed."""
        principal = self._authenticate(session_token)
        if principal.role not in _STAFF_TALLY_ROLES:
            raise ForbiddenError("Staff or internal service role required to tally votes.")
        if (
            principal.role == PrincipalRole.MODERATOR
            and principal.zone_id is not None
            and principal.zone_id != zone_id
        ):
            raise ForbiddenError("Moderators may only tally votes in their assigned zone.")

        game_round = self._rounds.get_round(round_id)
        if game_round is None:
            raise NotFoundError(f"Round '{round_id}' not found.")
        if game_round.event_id != event_id:
            raise ForbiddenError("Round does not belong to this event.")

        now = self._clock.now_utc()
        if now < game_round.voting_close_at_utc:
            raise ConflictError("Cannot tally votes before the voting window has closed.")

        with self._db.write_transaction() as session:
            vrepo = VotingRepository(session)

            existing_result = vrepo.get_vote_result(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
            )
            existing_ejection = vrepo.get_ejection(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
            )
            if existing_result is not None and existing_ejection is not None:
                return TallyExecutionResult(
                    vote_result=existing_result,
                    ejection=existing_ejection,
                    bonus_transactions_posted=0,
                )

            ballots = vrepo.list_zone_ballots(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
            )
            vote_result = tally_ballots(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
                ballots=ballots,
                tallied_at_utc=now,
            )
            saved_result = vrepo.save_vote_result(vote_result)

            confirmation_status = (
                EjectionConfirmationStatus.PENDING_CONFIRMATION
                if vote_result.outcome == EjectionOutcome.CANDIDATE_SELECTED
                else EjectionConfirmationStatus.NOT_APPLICABLE
            )
            ejection = Ejection(
                ejection_id=f"ej-{uuid.uuid4().hex[:24]}",
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
                target_team_id=vote_result.selected_team_id,
                vote_outcome=vote_result.outcome,
                confirmation_status=confirmation_status,
                revealed_role=None,  # NEVER revealed until moderator confirms.
            )
            saved_ejection = vrepo.upsert_ejection(ejection)

            # Defer bonus ledger posting until moderator confirms a pending ejection.
            posted = 0
            if confirmation_status != EjectionConfirmationStatus.PENDING_CONFIRMATION:
                posted = self._post_voting_bonuses_in_session(
                    session,
                    principal=principal,
                    event_id=event_id,
                    round_id=round_id,
                    zone_id=zone_id,
                    ejected_team_id=vote_result.selected_team_id,
                    occurred_at_utc=now,
                    request_id=request_id,
                )

            AuditService.append_in_session(
                session,
                event_id=event_id,
                action=AuditAction.VOTE_TALLIED,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="vote_result",
                resource_id=saved_ejection.ejection_id,
                occurred_at_utc=now,
                request_id=request_id,
                metadata={
                    "round_id": round_id,
                    "zone_id": zone_id,
                    "outcome": saved_result.outcome.value,
                    "total_valid_votes": saved_result.total_valid_votes,
                    "skip_votes": saved_result.skip_votes,
                    "one_third_threshold_met": saved_result.one_third_threshold_met,
                },
            )
            return TallyExecutionResult(
                vote_result=saved_result,
                ejection=saved_ejection,
                bonus_transactions_posted=posted,
            )

    def get_vote_result(
        self,
        *,
        session_token: str | None,
        event_id: str,
        round_id: str,
        zone_id: str,
    ) -> VoteResult:
        principal = self._authenticate(session_token)
        if principal.role not in _STAFF_TALLY_ROLES:
            raise ForbiddenError("Staff role required to inspect vote tally.")
        with self._db.read_session() as session:
            res = VotingRepository(session).get_vote_result(
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
            )
        if res is None:
            raise NotFoundError("Vote result has not been tallied for this round/zone yet.")
        return res

    def confirm_or_reject_ejection(
        self,
        *,
        session_token: str | None,
        event_id: str,
        round_id: str,
        zone_id: str,
        decision: Literal["confirm", "reject"],
        reason: str | None = None,
        request_id: str | None = None,
    ) -> Ejection:
        """Moderator confirms (reveals role + notifies Member 2) or rejects a pending ejection."""
        principal = self._authenticate(session_token)
        if principal.role not in _CONFIRM_ROLES:
            raise ForbiddenError("Moderator or Admin role required to confirm ejections.")
        if (
            principal.role == PrincipalRole.MODERATOR
            and principal.zone_id is not None
            and principal.zone_id != zone_id
        ):
            raise ForbiddenError("Moderators may only confirm ejections in their assigned zone.")

        if decision == "reject" and (reason is None or len(reason.strip()) < 3):
            raise ValidationFailedError("Mandatory reason (3+ chars) is required to reject.")

        now = self._clock.now_utc()
        should_notify_m2 = False
        with self._db.write_transaction() as session:
            repo = VotingRepository(session)
            current = repo.get_ejection(event_id=event_id, round_id=round_id, zone_id=zone_id)
            if current is None:
                raise NotFoundError("No pending ejection record found for this round/zone.")
            if current.confirmation_status != EjectionConfirmationStatus.PENDING_CONFIRMATION:
                raise ConflictError(
                    f"Ejection is not pending confirmation "
                    f"(current status: '{current.confirmation_status.value}')."
                )
            if current.target_team_id is None:
                raise ConflictError("Pending ejection is missing target_team_id.")

            if decision == "confirm":
                target_team = self._identity.get_team(current.target_team_id)
                if target_team is None:
                    raise NotFoundError(f"Target team '{current.target_team_id}' not found.")
                updated = Ejection(
                    ejection_id=current.ejection_id,
                    event_id=current.event_id,
                    round_id=current.round_id,
                    zone_id=current.zone_id,
                    target_team_id=current.target_team_id,
                    vote_outcome=current.vote_outcome,
                    confirmation_status=EjectionConfirmationStatus.CONFIRMED,
                    confirmed_by=principal.subject_id,
                    confirmed_at_utc=now,
                    rejection_reason=None,
                    revealed_role=target_team.role,
                )
                saved = repo.upsert_ejection(updated)
                self._post_voting_bonuses_in_session(
                    session,
                    principal=principal,
                    event_id=event_id,
                    round_id=round_id,
                    zone_id=zone_id,
                    ejected_team_id=saved.target_team_id,
                    occurred_at_utc=now,
                    request_id=request_id,
                )
                AuditService.append_in_session(
                    session,
                    event_id=event_id,
                    action=AuditAction.EJECTION_CONFIRMED,
                    actor_id=principal.subject_id,
                    actor_role=principal.role.value,
                    resource_type="ejection",
                    resource_id=saved.ejection_id,
                    occurred_at_utc=now,
                    reason=reason or "Moderator confirmed tallied ejection",
                    request_id=request_id,
                    metadata={
                        "round_id": round_id,
                        "zone_id": zone_id,
                        "target_team_id": saved.target_team_id,
                    },
                )
                should_notify_m2 = True
            else:
                updated = Ejection(
                    ejection_id=current.ejection_id,
                    event_id=current.event_id,
                    round_id=current.round_id,
                    zone_id=current.zone_id,
                    target_team_id=current.target_team_id,
                    vote_outcome=current.vote_outcome,
                    confirmation_status=EjectionConfirmationStatus.REJECTED,
                    confirmed_by=principal.subject_id,
                    confirmed_at_utc=now,
                    rejection_reason=reason,
                    revealed_role=None,
                )
                saved = repo.upsert_ejection(updated)
                AuditService.append_in_session(
                    session,
                    event_id=event_id,
                    action=AuditAction.EJECTION_REJECTED,
                    actor_id=principal.subject_id,
                    actor_role=principal.role.value,
                    resource_type="ejection",
                    resource_id=saved.ejection_id,
                    occurred_at_utc=now,
                    reason=reason,
                    request_id=request_id,
                    metadata={
                        "round_id": round_id,
                        "zone_id": zone_id,
                        "target_team_id": saved.target_team_id,
                    },
                )

        # Notify Member 2 strictly AFTER DB commit so downstream never reacts to rolled-back state.
        if should_notify_m2:
            self._rounds.notify_ejection_confirmed(saved)
        return saved
