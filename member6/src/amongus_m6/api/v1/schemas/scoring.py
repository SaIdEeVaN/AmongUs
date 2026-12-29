"""Request/response schemas for the centralized ledger, strategy score, and voids."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from amongus_m6.api.v1.schemas.common import RequestSchema, ResponseSchema
from amongus_m6.domain.enums import (
    LedgerSourceSystem,
    ScoringEventType,
)
from amongus_m6.domain.identifiers import (
    EventId,
    IdempotencyKey,
    NonEmptyReason,
    PointsDecimal,
    RoundId,
    RoundNumber,
    StableId,
    TeamId,
    TransactionId,
    UtcDatetime,
)


class ScoreTransactionCreateRequest(RequestSchema):
    """Centralized ledger posting request (used by Members 1, 2, 3, and 8)."""

    event_id: EventId
    round_id: RoundId | None = None
    team_id: TeamId
    event_type: ScoringEventType
    source_system: LedgerSourceSystem
    points_delta: PointsDecimal
    reason: NonEmptyReason
    reference_id: StableId | None = None
    reverses_transaction_id: TransactionId | None = None
    idempotency_key: IdempotencyKey

    @model_validator(mode="after")
    def _check_reversal(self) -> ScoreTransactionCreateRequest:
        if self.event_type == ScoringEventType.REVERSAL and self.reverses_transaction_id is None:
            raise ValueError("reverses_transaction_id is required for reversal transactions")
        if self.event_type == ScoringEventType.JUDGE_STRATEGY_SCORE and not (
            Decimal("0") <= self.points_delta <= Decimal("10")
        ):
            raise ValueError("judge_strategy_score points_delta must be within 0..10")
        return self


class ScoreTransactionResponse(ResponseSchema):
    """Immutable ledger entry response."""

    transaction_id: TransactionId
    event_id: EventId
    round_id: RoundId | None = None
    team_id: TeamId
    event_type: ScoringEventType
    source_system: LedgerSourceSystem
    points_delta: PointsDecimal
    reason: NonEmptyReason
    reference_id: StableId | None = None
    reverses_transaction_id: TransactionId | None = None
    created_at_utc: UtcDatetime


class StrategyScoreRequest(RequestSchema):
    """Judge strategy score award request (cumulative cap of 10 per team per game)."""

    event_id: EventId
    team_id: TeamId
    points: PointsDecimal = Field(gt=Decimal("0"), le=Decimal("10"))
    reason: NonEmptyReason
    idempotency_key: IdempotencyKey


class RoleLeakVoidRequest(RequestSchema):
    """Admin request to void role-based points after a role leak."""

    event_id: EventId
    team_id: TeamId
    scope: Literal["round", "game", "selected_transactions"]
    round_id: RoundId | None = None
    transaction_ids: tuple[TransactionId, ...] = ()
    reason: NonEmptyReason
    idempotency_key: IdempotencyKey

    @model_validator(mode="after")
    def _validate_scope(self) -> RoleLeakVoidRequest:
        if self.scope == "round" and self.round_id is None:
            raise ValueError("round_id is required when scope='round'")
        if self.scope == "game" and self.round_id is not None:
            raise ValueError("round_id must be omitted when scope='game'")
        if self.scope == "selected_transactions" and len(self.transaction_ids) == 0:
            raise ValueError("transaction_ids must be non-empty when scope='selected_transactions'")
        if self.scope != "selected_transactions" and len(self.transaction_ids) > 0:
            raise ValueError("transaction_ids are only valid when scope='selected_transactions'")
        return self


class TeamScorePublicResponse(ResponseSchema):
    """Team-safe own-score summary (does not expose secret role multipliers)."""

    team_id: TeamId
    event_id: EventId
    total_points: PointsDecimal
    round_breakdown: dict[RoundNumber, PointsDecimal]
    category_breakdown: dict[ScoringEventType, PointsDecimal]
    computed_at_utc: UtcDatetime
