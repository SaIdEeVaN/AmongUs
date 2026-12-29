"""Request/response schemas for voting ballots, tallies, and moderator ejection confirmation."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from amongus_m6.api.v1.schemas.common import RequestSchema, ResponseSchema
from amongus_m6.domain.enums import (
    DropWindow,
    EjectionConfirmationStatus,
    EjectionOutcome,
    OrbitMartModule,
    TeamRole,
)
from amongus_m6.domain.identifiers import (
    BallotId,
    EventId,
    IdempotencyKey,
    NonEmptyReason,
    RoundId,
    StableId,
    TeamId,
    UtcDatetime,
    ZoneId,
)


class BallotCreateRequest(RequestSchema):
    """Team ballot submission payload (27:30-29:00 window)."""

    event_id: EventId
    suspect_team_id: TeamId | None = None
    is_skip: bool = False
    module_id: OrbitMartModule | None = None
    drop_window: DropWindow | None = None
    idempotency_key: IdempotencyKey

    @model_validator(mode="after")
    def _validate_choice(self) -> BallotCreateRequest:
        if self.is_skip and self.suspect_team_id is not None:
            raise ValueError("Skip ballot must not specify suspect_team_id")
        if not self.is_skip and self.suspect_team_id is None:
            raise ValueError("Non-skip ballot must specify suspect_team_id")
        return self


class BallotReceiptResponse(ResponseSchema):
    """Receipt returned after a ballot is accepted (does not reveal other teams' votes)."""

    ballot_id: BallotId
    round_id: RoundId
    zone_id: ZoneId
    is_skip: bool
    suspect_team_id: TeamId | None = None
    module_id: OrbitMartModule | None = None
    drop_window: DropWindow | None = None
    cast_at_utc: UtcDatetime


class VoteResultResponse(ResponseSchema):
    """Computed zone tally with one-third threshold indicator."""

    event_id: EventId
    round_id: RoundId
    zone_id: ZoneId
    total_valid_votes: int = Field(ge=0)
    skip_votes: int = Field(ge=0)
    vote_counts_by_team: dict[TeamId, int]
    one_third_threshold_met: bool
    outcome: EjectionOutcome
    selected_team_id: TeamId | None = None
    tallied_at_utc: UtcDatetime


class EjectionConfirmRequest(RequestSchema):
    """Moderator decision confirming or rejecting the tallied ejection."""

    event_id: EventId
    zone_id: ZoneId
    decision: Literal["confirm", "reject"]
    reason: NonEmptyReason | None = None
    idempotency_key: IdempotencyKey

    @model_validator(mode="after")
    def _require_reason_on_reject(self) -> EjectionConfirmRequest:
        if self.decision == "reject" and self.reason is None:
            raise ValueError("reason is mandatory when rejecting a tallied ejection")
        return self


class EjectionResponse(ResponseSchema):
    """Ejection confirmation status response (role revealed only once confirmed)."""

    ejection_id: StableId
    round_id: RoundId
    zone_id: ZoneId
    target_team_id: TeamId | None = None
    vote_outcome: EjectionOutcome
    confirmation_status: EjectionConfirmationStatus
    confirmed_at_utc: UtcDatetime | None = None
    revealed_role: TeamRole | None = None
