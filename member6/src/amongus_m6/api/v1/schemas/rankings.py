"""Request/response schemas for anti-spoiler leaderboards, prizes, certificates, and ties."""

from __future__ import annotations

from pydantic import Field, model_validator

from amongus_m6.api.v1.schemas.common import RequestSchema, ResponseSchema
from amongus_m6.domain.contracts import PrizeWinnerSlot
from amongus_m6.domain.enums import (
    CertificateKind,
    PrizeBracket,
    TeamRole,
    TieBreakStatus,
)
from amongus_m6.domain.identifiers import (
    EventId,
    IdempotencyKey,
    NonEmptyReason,
    NonEmptyText,
    PointsDecimal,
    Sha256Hex,
    ShareDecimal,
    TeamId,
    UtcDatetime,
    ZoneId,
)


class LeaderboardEntryPublic(ResponseSchema):
    """Public/projector/team-portal leaderboard row — structurally omits `role`."""

    rank: int = Field(ge=1)
    team_id: TeamId
    team_name: NonEmptyText
    zone_id: ZoneId
    total_points: PointsDecimal
    tie_break_status: TieBreakStatus


class LeaderboardEntryRevealed(ResponseSchema):
    """Finale-only revealed leaderboard row including team role and tie-break details."""

    rank: int = Field(ge=1)
    team_id: TeamId
    team_name: NonEmptyText
    zone_id: ZoneId
    total_points: PointsDecimal
    revealed_role: TeamRole
    tie_break_status: TieBreakStatus
    tie_break_reason: NonEmptyReason | None = None
    round_5_hidden_tests_passed: int | None = Field(default=None, ge=0)
    hint_tokens_used: int | None = Field(default=None, ge=0, le=5)
    rounds_survived: int | None = Field(default=None, ge=0, le=5)


class ZoneLeaderboardEntry(ResponseSchema):
    """Zone leaderboard row (aggregation formula pending committee sign-off in Phase 5)."""

    rank: int = Field(ge=1)
    zone_id: ZoneId
    team_count: int = Field(ge=0)
    aggregate_points: PointsDecimal
    aggregation_method: str


class PrizeResultResponse(ResponseSchema):
    """Post-round-5 prize evaluation response."""

    event_id: EventId
    active_impostor_count: int = Field(ge=0)
    total_impostor_count: int = Field(ge=1)
    surviving_impostor_share: ShareDecimal
    bracket: PrizeBracket
    winners: tuple[PrizeWinnerSlot, ...]
    tied_candidates_by_place: dict[int, tuple[TeamId, ...]] = Field(default_factory=dict)
    calculation_sha256: Sha256Hex | None = None
    evaluated_at_utc: UtcDatetime


class CertificateEntryResponse(ResponseSchema):
    """Certificate list entry (top team per zone and best Detective)."""

    certificate_kind: CertificateKind
    team_id: TeamId
    team_name: NonEmptyText
    zone_id: ZoneId | None = None
    tie_break_status: TieBreakStatus
    total_points: PointsDecimal | None = None


class TieBreakResolutionRequest(RequestSchema):
    """Judge ruling resolving a tie remaining after automated tie-break rules."""

    event_id: EventId
    tied_team_ids: tuple[TeamId, ...] = Field(min_length=2)
    ordered_winner_ids: tuple[TeamId, ...] = Field(min_length=2)
    reason: NonEmptyReason
    idempotency_key: IdempotencyKey

    @model_validator(mode="after")
    def _validate_ordering(self) -> TieBreakResolutionRequest:
        if len(set(self.tied_team_ids)) != len(self.tied_team_ids):
            raise ValueError("tied_team_ids must not contain duplicates")
        if len(set(self.ordered_winner_ids)) != len(self.ordered_winner_ids):
            raise ValueError("ordered_winner_ids must not contain duplicates")
        if set(self.tied_team_ids) != set(self.ordered_winner_ids):
            raise ValueError("ordered_winner_ids must contain exactly the tied_team_ids")
        return self


class PaginatedLeaderboardPublicResponse(ResponseSchema):
    """Paginated anti-spoiler team leaderboard (zero role fields)."""

    items: tuple[LeaderboardEntryPublic, ...]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    has_next: bool


class PaginatedLeaderboardRevealedResponse(ResponseSchema):
    """Paginated finale-only revealed leaderboard."""

    items: tuple[LeaderboardEntryRevealed, ...]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    has_next: bool


class PaginatedZoneLeaderboardResponse(ResponseSchema):
    """Paginated zone leaderboard."""

    items: tuple[ZoneLeaderboardEntry, ...]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    has_next: bool
