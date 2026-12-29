"""Repository for voting ballots, zone vote tallies, and moderator ejection records."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from amongus_m6.core.errors import ConflictError
from amongus_m6.db.models import BallotORM, EjectionORM, VoteResultORM
from amongus_m6.domain.contracts import Ballot, Ejection, VoteResult
from amongus_m6.domain.enums import (
    DropWindow,
    EjectionConfirmationStatus,
    EjectionOutcome,
    OrbitMartModule,
    TeamRole,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _to_ballot(row: BallotORM) -> Ballot:
    return Ballot(
        ballot_id=row.ballot_id,
        event_id=row.event_id,
        round_id=row.round_id,
        zone_id=row.zone_id,
        voter_team_id=row.voter_team_id,
        suspect_team_id=row.suspect_team_id,
        is_skip=row.is_skip,
        module_id=OrbitMartModule(row.module_id) if row.module_id else None,
        drop_window=DropWindow(row.drop_window) if row.drop_window else None,
        idempotency_key=row.idempotency_key,
        cast_at_utc=row.cast_at_utc,
    )


def _to_vote_result(row: VoteResultORM) -> VoteResult:
    return VoteResult(
        event_id=row.event_id,
        round_id=row.round_id,
        zone_id=row.zone_id,
        total_valid_votes=row.total_valid_votes,
        skip_votes=row.skip_votes,
        vote_counts_by_team=dict(row.vote_counts_json),
        one_third_threshold_met=row.one_third_threshold_met,
        outcome=EjectionOutcome(row.outcome),
        selected_team_id=row.selected_team_id,
        tallied_at_utc=row.tallied_at_utc,
    )


def _to_ejection(row: EjectionORM) -> Ejection:
    return Ejection(
        ejection_id=row.ejection_id,
        event_id=row.event_id,
        round_id=row.round_id,
        zone_id=row.zone_id,
        target_team_id=row.target_team_id,
        vote_outcome=EjectionOutcome(row.vote_outcome),
        confirmation_status=EjectionConfirmationStatus(row.confirmation_status),
        confirmed_by=row.confirmed_by,
        confirmed_at_utc=row.confirmed_at_utc,
        rejection_reason=row.rejection_reason,
        revealed_role=TeamRole(row.revealed_role) if row.revealed_role else None,
    )


class VotingRepository:
    """SQLAlchemy repository for ballots, tallies, and ejections."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def save_ballot(self, ballot: Ballot) -> Ballot:
        row = BallotORM(
            ballot_id=ballot.ballot_id,
            event_id=ballot.event_id,
            round_id=ballot.round_id,
            zone_id=ballot.zone_id,
            voter_team_id=ballot.voter_team_id,
            suspect_team_id=ballot.suspect_team_id,
            is_skip=ballot.is_skip,
            module_id=ballot.module_id.value if ballot.module_id else None,
            drop_window=ballot.drop_window.value if ballot.drop_window else None,
            idempotency_key=ballot.idempotency_key,
            cast_at_utc=ballot.cast_at_utc,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "Duplicate ballot for team/round or duplicate idempotency key."
            ) from exc
        return _to_ballot(row)

    def list_zone_ballots(
        self,
        *,
        event_id: str,
        round_id: str,
        zone_id: str,
    ) -> tuple[Ballot, ...]:
        stmt = (
            select(BallotORM)
            .where(
                BallotORM.event_id == event_id,
                BallotORM.round_id == round_id,
                BallotORM.zone_id == zone_id,
            )
            .order_by(BallotORM.cast_at_utc.asc(), BallotORM.ballot_id.asc())
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_ballot(row) for row in rows)

    def save_vote_result(self, result: VoteResult) -> VoteResult:
        row = VoteResultORM(
            event_id=result.event_id,
            round_id=result.round_id,
            zone_id=result.zone_id,
            total_valid_votes=result.total_valid_votes,
            skip_votes=result.skip_votes,
            vote_counts_json=dict(result.vote_counts_by_team),
            one_third_threshold_met=result.one_third_threshold_met,
            outcome=result.outcome.value,
            selected_team_id=result.selected_team_id,
            tallied_at_utc=result.tallied_at_utc,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError("Vote result already exists for this event/round/zone.") from exc
        return _to_vote_result(row)

    def get_vote_result(
        self,
        *,
        event_id: str,
        round_id: str,
        zone_id: str,
    ) -> VoteResult | None:
        stmt = select(VoteResultORM).where(
            VoteResultORM.event_id == event_id,
            VoteResultORM.round_id == round_id,
            VoteResultORM.zone_id == zone_id,
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        return _to_vote_result(row) if row is not None else None

    def upsert_ejection(self, ejection: Ejection) -> Ejection:
        stmt = select(EjectionORM).where(
            EjectionORM.event_id == ejection.event_id,
            EjectionORM.round_id == ejection.round_id,
            EjectionORM.zone_id == ejection.zone_id,
        )
        existing = self._session.execute(stmt).scalar_one_or_none()
        if existing is None:
            row = EjectionORM(
                ejection_id=ejection.ejection_id,
                event_id=ejection.event_id,
                round_id=ejection.round_id,
                zone_id=ejection.zone_id,
                target_team_id=ejection.target_team_id,
                vote_outcome=ejection.vote_outcome.value,
                confirmation_status=ejection.confirmation_status.value,
                confirmed_by=ejection.confirmed_by,
                confirmed_at_utc=ejection.confirmed_at_utc,
                rejection_reason=ejection.rejection_reason,
                revealed_role=ejection.revealed_role.value if ejection.revealed_role else None,
            )
            self._session.add(row)
            self._session.flush()
            return _to_ejection(row)

        existing.target_team_id = ejection.target_team_id
        existing.vote_outcome = ejection.vote_outcome.value
        existing.confirmation_status = ejection.confirmation_status.value
        existing.confirmed_by = ejection.confirmed_by
        existing.confirmed_at_utc = ejection.confirmed_at_utc
        existing.rejection_reason = ejection.rejection_reason
        existing.revealed_role = ejection.revealed_role.value if ejection.revealed_role else None
        self._session.flush()
        return _to_ejection(existing)

    def get_ejection(
        self,
        *,
        event_id: str,
        round_id: str,
        zone_id: str,
    ) -> Ejection | None:
        stmt = select(EjectionORM).where(
            EjectionORM.event_id == event_id,
            EjectionORM.round_id == round_id,
            EjectionORM.zone_id == zone_id,
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        return _to_ejection(row) if row is not None else None
