"""Internal peer-integration schemas (Member 2 round triggers, Member 3 sabotages, audit)."""

from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from amongus_m6.api.v1.schemas.common import RequestSchema, ResponseSchema
from amongus_m6.domain.enums import (
    AuditAction,
    ChaosCard,
    DropWindow,
    OrbitMartModule,
    SabotageChangeType,
    SabotageTier,
)
from amongus_m6.domain.identifiers import (
    AuditId,
    EventId,
    IdempotencyKey,
    NonEmptyReason,
    NonEmptyText,
    RoundId,
    RoundNumber,
    SabotageId,
    StableId,
    TeamId,
    UtcDatetime,
    ZoneId,
)


class RoundStartRequest(RequestSchema):
    """PROVISIONAL Member 2 trigger declaring round start timestamps and chaos card."""

    event_id: EventId
    round_id: RoundId
    round_number: RoundNumber
    title: NonEmptyText
    chaos_card: ChaosCard = ChaosCard.NONE
    is_double_time: bool = False
    started_at_utc: UtcDatetime
    hard_stop_at_utc: UtcDatetime
    voting_open_at_utc: UtcDatetime
    voting_close_at_utc: UtcDatetime
    round_end_at_utc: UtcDatetime
    idempotency_key: IdempotencyKey

    @model_validator(mode="after")
    def _validate_timeline(self) -> RoundStartRequest:
        if not (
            self.started_at_utc
            < self.hard_stop_at_utc
            <= self.voting_open_at_utc
            < self.voting_close_at_utc
            <= self.round_end_at_utc
        ):
            raise ValueError(
                "Timestamps must satisfy start < hard_stop <= voting_open "
                "< voting_close <= round_end"
            )
        if self.is_double_time and self.round_number != 5:
            raise ValueError("Double Time is only valid in round 5")
        return self


class RoundEndTriggerRequest(RequestSchema):
    """PROVISIONAL Member 2 trigger fired at 22:00 hard stop or 29:00 vote tally."""

    event_id: EventId
    trigger_type: str = Field(pattern=r"^(hard_stop_score|vote_tally)$")
    triggered_at_utc: UtcDatetime
    idempotency_key: IdempotencyKey


class SabotageEventIngestRequest(RequestSchema):
    """PROVISIONAL Member 3 sabotage event payload."""

    sabotage_id: SabotageId
    event_id: EventId
    round_id: RoundId
    zone_id: ZoneId
    impostor_team_id: TeamId
    module_id: OrbitMartModule
    drop_window: DropWindow
    tier: SabotageTier
    change_type: SabotageChangeType
    heat: int = Field(ge=0, le=3)
    hidden_test_ids: tuple[NonEmptyText, ...] = ()
    is_cascade: bool = False
    cascade_pair_id: StableId | None = None
    is_red_herring: bool = False
    is_reactor: bool = False
    is_last_stand: bool = False
    dropped_at_utc: UtcDatetime
    idempotency_key: IdempotencyKey

    @model_validator(mode="after")
    def _validate_sabotage(self) -> SabotageEventIngestRequest:
        if self.is_cascade and self.cascade_pair_id is None:
            raise ValueError("cascade_pair_id is required when is_cascade=True")
        if not self.is_cascade and self.cascade_pair_id is not None:
            raise ValueError("cascade_pair_id must be omitted when is_cascade=False")
        if self.is_red_herring:
            if self.heat != 0 or self.is_reactor or self.is_cascade:
                raise ValueError("red_herring must have heat=0 and cannot be reactor or cascade")
            if self.hidden_test_ids:
                raise ValueError("red_herring must not carry failing hidden tests")
        if self.is_last_stand and (self.tier != SabotageTier.CRITICAL or self.heat != 0):
            raise ValueError("last_stand must be tier='critical' with heat=0")
        if self.is_reactor and self.tier != SabotageTier.CRITICAL:
            raise ValueError("reactor must be tier='critical'")
        return self


class AuditEventResponse(ResponseSchema):
    """Audit log entry returned to authorized admin/judge queries."""

    audit_id: AuditId
    event_id: EventId
    action: AuditAction
    actor_id: StableId
    actor_role: NonEmptyText
    resource_type: NonEmptyText
    resource_id: StableId
    reason: NonEmptyReason | None = None
    request_id: StableId | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at_utc: UtcDatetime
