"""Team and participant API schemas (anti-spoiler separation)."""

from __future__ import annotations

from amongus_m6.api.v1.schemas.common import ResponseSchema
from amongus_m6.domain.enums import SkillTier, TeamRole, TeamStatus
from amongus_m6.domain.identifiers import EventId, NonEmptyText, RoundNumber, TeamId, ZoneId


class TeamPublicSummary(ResponseSchema):
    """Public/team-portal safe view — structurally contains NO secret role field."""

    team_id: TeamId
    event_id: EventId
    zone_id: ZoneId
    team_name: NonEmptyText
    status: TeamStatus


class TeamAdminResponse(ResponseSchema):
    """Admin/judge-only team view including secret role (never served to portal/projector)."""

    team_id: TeamId
    event_id: EventId
    zone_id: ZoneId
    team_code: NonEmptyText
    team_name: NonEmptyText
    skill_tier: SkillTier
    role: TeamRole
    status: TeamStatus
    hint_tokens_used: int
    revert_token_used: bool
    ejected_in_round: RoundNumber | None = None
