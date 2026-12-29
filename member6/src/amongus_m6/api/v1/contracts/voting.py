"""Authenticated voting, tally, and moderator ejection confirmation endpoints (Phase 10)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Header, Path, Query, Request, status

from amongus_m6.api.v1.schemas.common import ProblemDetailsResponse
from amongus_m6.api.v1.schemas.voting import (
    BallotCreateRequest,
    BallotReceiptResponse,
    EjectionConfirmRequest,
    EjectionResponse,
    VoteResultResponse,
)
from amongus_m6.core.errors import UnauthorizedError
from amongus_m6.core.logging import request_id_var

router = APIRouter(tags=["voting"])

_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,63}$"
_COMMON_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ProblemDetailsResponse, "description": "Authentication required"},
    403: {"model": ProblemDetailsResponse, "description": "Forbidden"},
    404: {"model": ProblemDetailsResponse, "description": "Resource not found"},
    409: {"model": ProblemDetailsResponse, "description": "Conflict or window closed"},
    422: {"model": ProblemDetailsResponse, "description": "Validation failed"},
}


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise UnauthorizedError("Authorization header must use Bearer scheme.")
    return parts[1].strip() or None


@router.post(
    "/rounds/{round_id}/ballots",
    status_code=status.HTTP_201_CREATED,
    response_model=BallotReceiptResponse,
    responses=_COMMON_RESPONSES,
    summary="Cast team ballot (27:30-29:00 server UTC window)",
)
async def cast_ballot(
    request: Request,
    payload: BallotCreateRequest,
    round_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> BallotReceiptResponse:
    """Validate team eligibility & window, enforce one vote per team, and persist ballot."""
    container = request.app.state.container
    ballot = container.voting.cast_ballot(
        session_token=_extract_bearer(authorization),
        event_id=payload.event_id,
        round_id=round_id,
        suspect_team_id=payload.suspect_team_id,
        is_skip=payload.is_skip,
        module_id=payload.module_id,
        drop_window=payload.drop_window,
        idempotency_key=payload.idempotency_key,
        request_id=request_id_var.get(),
    )
    return BallotReceiptResponse(
        ballot_id=ballot.ballot_id,
        round_id=ballot.round_id,
        zone_id=ballot.zone_id,
        is_skip=ballot.is_skip,
        suspect_team_id=ballot.suspect_team_id,
        module_id=ballot.module_id,
        drop_window=ballot.drop_window,
        cast_at_utc=ballot.cast_at_utc,
    )


@router.post(
    "/rounds/{round_id}/tally",
    response_model=VoteResultResponse,
    responses=_COMMON_RESPONSES,
    summary="Tally zone ballots and create pending ejection (staff / Member 2 trigger)",
)
async def tally_zone_votes(
    request: Request,
    round_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    zone_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> VoteResultResponse:
    """Tally votes with exact one-third floor, post idempotent bonuses, and stage ejection."""
    container = request.app.state.container
    outcome = container.voting.tally_zone_votes(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        round_id=round_id,
        zone_id=zone_id,
        request_id=request_id_var.get(),
    )
    res = outcome.vote_result
    return VoteResultResponse(
        event_id=res.event_id,
        round_id=res.round_id,
        zone_id=res.zone_id,
        total_valid_votes=res.total_valid_votes,
        skip_votes=res.skip_votes,
        vote_counts_by_team=res.vote_counts_by_team,
        one_third_threshold_met=res.one_third_threshold_met,
        outcome=res.outcome,
        selected_team_id=res.selected_team_id,
        tallied_at_utc=res.tallied_at_utc,
    )


@router.get(
    "/rounds/{round_id}/vote-result",
    response_model=VoteResultResponse,
    responses=_COMMON_RESPONSES,
    summary="Get zone vote tally",
)
async def get_vote_result(
    request: Request,
    round_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    zone_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> VoteResultResponse:
    """Fetch persisted zone tally (staff only)."""
    container = request.app.state.container
    res = container.voting.get_vote_result(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        round_id=round_id,
        zone_id=zone_id,
    )
    return VoteResultResponse(
        event_id=res.event_id,
        round_id=res.round_id,
        zone_id=res.zone_id,
        total_valid_votes=res.total_valid_votes,
        skip_votes=res.skip_votes,
        vote_counts_by_team=res.vote_counts_by_team,
        one_third_threshold_met=res.one_third_threshold_met,
        outcome=res.outcome,
        selected_team_id=res.selected_team_id,
        tallied_at_utc=res.tallied_at_utc,
    )


@router.post(
    "/moderator/rounds/{round_id}/ejection/confirm",
    response_model=EjectionResponse,
    responses=_COMMON_RESPONSES,
    summary="Confirm or reject tallied ejection (Moderator/Admin only)",
)
async def confirm_ejection(
    request: Request,
    payload: EjectionConfirmRequest,
    round_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> EjectionResponse:
    """Confirm (reveals role + notifies Member 2) or reject with mandatory reason."""
    container = request.app.state.container
    ej = container.voting.confirm_or_reject_ejection(
        session_token=_extract_bearer(authorization),
        event_id=payload.event_id,
        round_id=round_id,
        zone_id=payload.zone_id,
        decision=payload.decision,
        reason=payload.reason,
        request_id=request_id_var.get(),
    )
    return EjectionResponse(
        ejection_id=ej.ejection_id,
        round_id=ej.round_id,
        zone_id=ej.zone_id,
        target_team_id=ej.target_team_id,
        vote_outcome=ej.vote_outcome,
        confirmation_status=ej.confirmation_status,
        confirmed_at_utc=ej.confirmed_at_utc,
        revealed_role=ej.revealed_role,
    )
