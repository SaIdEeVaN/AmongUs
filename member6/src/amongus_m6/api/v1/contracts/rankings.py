"""Leaderboard, tie-break, prize, certificate, and CSV export endpoints (Phase 12 live)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import PlainTextResponse

from amongus_m6.api.v1.schemas.common import ProblemDetailsResponse
from amongus_m6.api.v1.schemas.rankings import (
    CertificateEntryResponse,
    LeaderboardEntryPublic,
    LeaderboardEntryRevealed,
    PaginatedLeaderboardPublicResponse,
    PaginatedLeaderboardRevealedResponse,
    PaginatedZoneLeaderboardResponse,
    PrizeResultResponse,
    TieBreakResolutionRequest,
    ZoneLeaderboardEntry,
)
from amongus_m6.core.errors import UnauthorizedError
from amongus_m6.core.logging import request_id_var
from amongus_m6.domain.rankings import ZoneAggregationMethod  # noqa: TC001 — FastAPI Query type

router = APIRouter(tags=["rankings"])

_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,63}$"
_LIVE_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ProblemDetailsResponse, "description": "Authentication required"},
    403: {"model": ProblemDetailsResponse, "description": "Forbidden"},
    404: {"model": ProblemDetailsResponse, "description": "Resource not found"},
    409: {"model": ProblemDetailsResponse, "description": "Conflict"},
    422: {"model": ProblemDetailsResponse, "description": "Validation failed"},
}


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise UnauthorizedError("Authorization header must use Bearer scheme.")
    return parts[1].strip() or None


@router.get(
    "/leaderboards/teams",
    response_model=PaginatedLeaderboardPublicResponse,
    responses=_LIVE_RESPONSES,
    summary="Public anti-spoiler team leaderboard (paginated, zero role fields)",
)
async def get_public_team_leaderboard(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    zone_id: str | None = Query(default=None, min_length=2, max_length=64, pattern=_ID_PATTERN),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> PaginatedLeaderboardPublicResponse:
    """Compute live global or zone team leaderboard strictly omitting team roles."""
    container = request.app.state.container
    teams = container.member_1_identity.list_event_teams(event_id)
    rows, meta = container.rankings.compute_team_leaderboard(
        event_id=event_id,
        teams=teams,
        zone_id=zone_id,
        page=page,
        page_size=page_size,
    )
    return PaginatedLeaderboardPublicResponse(
        items=tuple(
            LeaderboardEntryPublic(
                rank=r.rank,
                team_id=r.team_id,
                team_name=r.team_name,
                zone_id=r.zone_id,
                total_points=r.total_points,
                tie_break_status=r.tie_break_status,
            )
            for r in rows
        ),
        total=meta.total,
        page=meta.page,
        page_size=meta.page_size,
        has_next=meta.has_next,
    )


@router.get(
    "/leaderboards/teams/revealed",
    response_model=PaginatedLeaderboardRevealedResponse,
    responses=_LIVE_RESPONSES,
    summary="Finale-only revealed team leaderboard (Admin/Judge only, paginated)",
)
async def get_revealed_team_leaderboard(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    zone_id: str | None = Query(default=None, min_length=2, max_length=64, pattern=_ID_PATTERN),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    authorization: Annotated[str | None, Header()] = None,
) -> PaginatedLeaderboardRevealedResponse:
    """Revealed leaderboard including roles and tie-break metadata (Admin/Judge only)."""
    container = request.app.state.container
    teams = container.member_1_identity.list_event_teams(event_id)
    rows, meta = container.rankings.get_revealed_team_leaderboard(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        teams=teams,
        zone_id=zone_id,
        page=page,
        page_size=page_size,
    )
    return PaginatedLeaderboardRevealedResponse(
        items=tuple(
            LeaderboardEntryRevealed(
                rank=r.rank,
                team_id=r.team_id,
                team_name=r.team_name,
                zone_id=r.zone_id,
                total_points=r.total_points,
                revealed_role=r.role,
                tie_break_status=r.tie_break_status,
                tie_break_reason=r.tie_break_reason,
                round_5_hidden_tests_passed=r.round_5_hidden_tests_passed,
                hint_tokens_used=r.hint_tokens_used,
                rounds_survived=r.rounds_survived,
            )
            for r in rows
        ),
        total=meta.total,
        page=meta.page,
        page_size=meta.page_size,
        has_next=meta.has_next,
    )


@router.get(
    "/leaderboards/zones",
    response_model=PaginatedZoneLeaderboardResponse,
    responses=_LIVE_RESPONSES,
    summary="Zone leaderboard (paginated, configurable sum/average aggregation)",
)
async def get_zone_leaderboard(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    aggregation: Annotated[ZoneAggregationMethod, Query()] = "sum",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> PaginatedZoneLeaderboardResponse:
    """Compute live zone standings dynamically from immutable ledger transactions."""
    container = request.app.state.container
    teams = container.member_1_identity.list_event_teams(event_id)
    rows, meta = container.rankings.compute_zone_leaderboard(
        event_id=event_id,
        teams=teams,
        aggregation_method=aggregation,
        page=page,
        page_size=page_size,
    )
    return PaginatedZoneLeaderboardResponse(
        items=tuple(
            ZoneLeaderboardEntry(
                rank=r.rank,
                zone_id=r.zone_id,
                team_count=r.team_count,
                aggregate_points=r.aggregate_points,
                aggregation_method=r.aggregation_method,
            )
            for r in rows
        ),
        total=meta.total,
        page=meta.page,
        page_size=meta.page_size,
        has_next=meta.has_next,
    )


@router.get(
    "/prizes",
    response_model=PrizeResultResponse,
    responses=_LIVE_RESPONSES,
    summary="Evaluate reproducible post-round-5 prize rules (Admin/Judge only)",
)
async def get_prize_results(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> PrizeResultResponse:
    """Evaluate prize bracket and eligible winners without revealing roles to non-staff."""
    container = request.app.state.container
    teams = container.member_1_identity.list_event_teams(event_id)
    evaluation = container.prizes.evaluate_event_prizes(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        teams=teams,
    )
    res = evaluation.result
    return PrizeResultResponse(
        event_id=res.event_id,
        active_impostor_count=res.active_impostor_count,
        total_impostor_count=res.total_impostor_count,
        surviving_impostor_share=res.surviving_impostor_share,
        bracket=res.bracket,
        winners=res.winners,
        tied_candidates_by_place=evaluation.tied_candidates_by_place,
        calculation_sha256=evaluation.calculation_sha256,
        evaluated_at_utc=res.evaluated_at_utc,
    )


@router.get(
    "/prizes/export.csv",
    response_class=PlainTextResponse,
    responses=_LIVE_RESPONSES,
    summary="Export reproducible prize allocation as formula-safe CSV (Admin/Judge only)",
)
async def export_prizes_csv(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> PlainTextResponse:
    """Download formula-injection-safe CSV of post-round-5 prize allocation."""
    container = request.app.state.container
    teams = container.member_1_identity.list_event_teams(event_id)
    csv_text, digest = container.prizes.export_prizes_csv(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        teams=teams,
        request_id=request_id_var.get(),
    )
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="prizes-{event_id}.csv"',
            "X-Calculation-SHA256": digest,
        },
    )


@router.get(
    "/certificates",
    response_model=list[CertificateEntryResponse],
    responses=_LIVE_RESPONSES,
    summary="List certificate eligibility (top per zone + best Detective, Admin/Judge only)",
)
async def get_certificates(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> list[CertificateEntryResponse]:
    """Compute reproducible certificate eligibility list guarded by Admin/Judge RBAC."""
    container = request.app.state.container
    teams = container.member_1_identity.list_event_teams(event_id)
    evaluation = container.prizes.get_certificate_list(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        teams=teams,
    )
    return [
        CertificateEntryResponse(
            certificate_kind=award.certificate_kind,
            team_id=award.team_id,
            team_name=award.team_name,
            zone_id=award.zone_id,
            tie_break_status=award.tie_break_status,
            total_points=award.total_points,
        )
        for award in evaluation.certificates
    ]


@router.get(
    "/certificates/export.csv",
    response_class=PlainTextResponse,
    responses=_LIVE_RESPONSES,
    summary="Export certificate eligibility list as formula-safe CSV (Admin/Judge only)",
)
async def export_certificates_csv(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> PlainTextResponse:
    """Download formula-injection-safe CSV of certificate-eligible teams."""
    container = request.app.state.container
    teams = container.member_1_identity.list_event_teams(event_id)
    csv_text, digest = container.prizes.export_certificates_csv(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        teams=teams,
        request_id=request_id_var.get(),
    )
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="certificates-{event_id}.csv"',
            "X-Calculation-SHA256": digest,
        },
    )


@router.post(
    "/judge/tie-breaks/resolve",
    response_model=LeaderboardEntryRevealed,
    responses=_LIVE_RESPONSES,
    summary="Persist judge tie-break ruling and return resolved winner (Admin/Judge only)",
)
async def resolve_tie_break(
    request: Request,
    payload: TieBreakResolutionRequest,
    authorization: Annotated[str | None, Header()] = None,
) -> LeaderboardEntryRevealed:
    """Persist an auditable judge ruling resolving an equal-points tie."""
    container = request.app.state.container
    teams = container.member_1_identity.list_event_teams(payload.event_id)
    winner = container.prizes.resolve_tie_break(
        session_token=_extract_bearer(authorization),
        event_id=payload.event_id,
        tied_team_ids=payload.tied_team_ids,
        ordered_winner_ids=payload.ordered_winner_ids,
        reason=payload.reason,
        idempotency_key=payload.idempotency_key,
        teams=teams,
        request_id=request_id_var.get(),
    )
    return LeaderboardEntryRevealed(
        rank=winner.rank,
        team_id=winner.team_id,
        team_name=winner.team_name,
        zone_id=winner.zone_id,
        total_points=winner.total_points,
        revealed_role=winner.role,
        tie_break_status=winner.tie_break_status,
        tie_break_reason=winner.tie_break_reason,
        round_5_hidden_tests_passed=winner.round_5_hidden_tests_passed,
        hint_tokens_used=winner.hint_tokens_used,
        rounds_survived=winner.rounds_survived,
    )
