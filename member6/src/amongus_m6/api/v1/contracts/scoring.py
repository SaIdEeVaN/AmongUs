"""Scoring, centralized ledger, strategy score, override, and role-leak void endpoints."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import TYPE_CHECKING, Annotated, Any, cast

from fastapi import APIRouter, Header, Path, Query, Request, status

from amongus_m6.api.v1.schemas.common import ProblemDetailsResponse
from amongus_m6.api.v1.schemas.scoring import (
    RoleLeakVoidRequest,
    ScoreTransactionCreateRequest,
    ScoreTransactionResponse,
    StrategyScoreRequest,
    TeamScorePublicResponse,
)
from amongus_m6.api.v1.schemas.submissions import FlakyTestOverrideRequest, TestResultJudgeResponse
from amongus_m6.core.errors import (
    ForbiddenError,
    UnauthorizedError,
    ValidationFailedError,
)
from amongus_m6.core.logging import request_id_var
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.enums import ScoringEventType

if TYPE_CHECKING:
    from amongus_m6.domain.contracts import ScoreTransaction

router = APIRouter(tags=["admin-ledger-scoring"])

_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,63}$"
_ROUND_NUM_RE = re.compile(r"([1-5])$")
_LIVE_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ProblemDetailsResponse, "description": "Authentication required"},
    403: {"model": ProblemDetailsResponse, "description": "Forbidden"},
    404: {"model": ProblemDetailsResponse, "description": "Resource not found"},
    409: {"model": ProblemDetailsResponse, "description": "Conflict"},
    422: {"model": ProblemDetailsResponse, "description": "Validation failed"},
}

_LEDGER_CALLER_ROLES = frozenset(
    {PrincipalRole.ADMIN, PrincipalRole.JUDGE, PrincipalRole.SERVICE_INTERNAL}
)
_ADMIN_OR_JUDGE = frozenset({PrincipalRole.ADMIN, PrincipalRole.JUDGE})
_ADMIN_ONLY = frozenset({PrincipalRole.ADMIN})
_TEAM_SCORE_ROLES = frozenset(
    {
        PrincipalRole.ADMIN,
        PrincipalRole.JUDGE,
        PrincipalRole.TEAM_CREWMATE,
        PrincipalRole.TEAM_DETECTIVE,
        PrincipalRole.TEAM_IMPOSTOR,
    }
)


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise UnauthorizedError("Authorization header must use Bearer scheme.")
    return parts[1].strip() or None


def _authenticate(
    request: Request,
    authorization: str | None,
    *,
    allowed_roles: frozenset[PrincipalRole],
    action: str,
) -> AuthPrincipal:
    return cast(
        "AuthPrincipal",
        request.app.state.container.admin.authenticate_staff(
            _extract_bearer(authorization),
            allowed_roles=allowed_roles,
            action=action,
        ),
    )


def _to_tx_response(tx: ScoreTransaction) -> ScoreTransactionResponse:
    return ScoreTransactionResponse(
        transaction_id=tx.transaction_id,
        event_id=tx.event_id,
        round_id=tx.round_id,
        team_id=tx.team_id,
        event_type=tx.event_type,
        source_system=tx.source_system,
        points_delta=tx.points_delta,
        reason=tx.reason,
        reference_id=tx.reference_id,
        reverses_transaction_id=tx.reverses_transaction_id,
        created_at_utc=tx.created_at_utc,
    )


@router.post(
    "/ledger/transactions",
    status_code=status.HTTP_201_CREATED,
    response_model=ScoreTransactionResponse,
    responses=_LIVE_RESPONSES,
    summary="Post centralized points ledger transaction (mandatory reason, RBAC enforced)",
)
async def post_ledger_transaction(
    request: Request,
    payload: ScoreTransactionCreateRequest,
    authorization: Annotated[str | None, Header()] = None,
) -> ScoreTransactionResponse:
    """Post an immutable adjustment/reversal transaction through the centralized ledger."""
    principal = _authenticate(
        request,
        authorization,
        allowed_roles=_LEDGER_CALLER_ROLES,
        action="post_ledger_transaction",
    )
    ledger = request.app.state.container.ledger
    req_id = request_id_var.get()
    if payload.reverses_transaction_id is not None:
        if payload.event_type != ScoringEventType.REVERSAL:
            raise ValidationFailedError(
                "reverses_transaction_id is only allowed when event_type='reversal'."
            )
        tx = ledger.reverse_transaction(
            principal=principal,
            event_id=payload.event_id,
            target_transaction_id=payload.reverses_transaction_id,
            reason=payload.reason,
            idempotency_key=payload.idempotency_key,
            request_id=req_id,
        )
    else:
        tx = ledger.post_transaction(
            principal=principal,
            event_id=payload.event_id,
            team_id=payload.team_id,
            round_id=payload.round_id,
            event_type=payload.event_type,
            source_system=payload.source_system,
            points_delta=payload.points_delta,
            reason=payload.reason,
            idempotency_key=payload.idempotency_key,
            reference_id=payload.reference_id,
            request_id=req_id,
        )
    return _to_tx_response(tx)


@router.post(
    "/judge/overrides/tests",
    response_model=TestResultJudgeResponse,
    responses=_LIVE_RESPONSES,
    summary="Override flaky test outcome (Judge/Admin only, mandatory reason)",
)
async def override_flaky_test(
    request: Request,
    payload: FlakyTestOverrideRequest,
    authorization: Annotated[str | None, Header()] = None,
) -> TestResultJudgeResponse:
    """Apply an audited, idempotent judge override to a submission's test result."""
    updated = request.app.state.container.admin.override_flaky_test(
        session_token=_extract_bearer(authorization),
        submission_id=payload.submission_id,
        test_id=payload.test_id,
        override_outcome=payload.override_outcome,
        reason=payload.reason,
        idempotency_key=payload.idempotency_key,
        request_id=request_id_var.get(),
    )
    return TestResultJudgeResponse(
        submission_id=updated.submission_id,
        test_id=updated.test_id,
        visibility=updated.visibility,
        bug_id=updated.bug_id,
        run_number=updated.run_number,
        outcome=updated.outcome,
        duration_ms=updated.duration_ms,
        is_median_selected=updated.is_median_selected,
        is_double_time_marked=updated.is_double_time_marked,
        overridden=updated.overridden,
        override_outcome=updated.override_outcome,
        override_reason=updated.override_reason,
    )


@router.post(
    "/judge/strategy-scores",
    status_code=status.HTTP_201_CREATED,
    response_model=ScoreTransactionResponse,
    responses=_LIVE_RESPONSES,
    summary="Award judge strategy score (max 10 per game, Judge/Admin only)",
)
async def award_strategy_score(
    request: Request,
    payload: StrategyScoreRequest,
    authorization: Annotated[str | None, Header()] = None,
) -> ScoreTransactionResponse:
    """Award strategy points enforcing the cumulative 10.00/team/game cap."""
    principal = _authenticate(
        request,
        authorization,
        allowed_roles=_ADMIN_OR_JUDGE,
        action="award_strategy_score",
    )
    tx = request.app.state.container.ledger.award_strategy_score(
        principal=principal,
        event_id=payload.event_id,
        team_id=payload.team_id,
        points=payload.points,
        reason=payload.reason,
        idempotency_key=payload.idempotency_key,
        request_id=request_id_var.get(),
    )
    return _to_tx_response(tx)


@router.post(
    "/admin/ledger/role-leak-void",
    status_code=status.HTTP_201_CREATED,
    response_model=list[ScoreTransactionResponse],
    responses=_LIVE_RESPONSES,
    summary="Void role-based points after role leak (Admin only)",
)
async def void_role_leak_points(
    request: Request,
    payload: RoleLeakVoidRequest,
    authorization: Annotated[str | None, Header()] = None,
) -> list[ScoreTransactionResponse]:
    """Create compensating ROLE_LEAK_VOID transactions for role-based points (Admin only)."""
    principal = _authenticate(
        request,
        authorization,
        allowed_roles=_ADMIN_ONLY,
        action="void_role_leak_points",
    )
    txs = request.app.state.container.ledger.void_role_leak_points(
        principal=principal,
        event_id=payload.event_id,
        team_id=payload.team_id,
        scope=payload.scope,
        round_id=payload.round_id,
        transaction_ids=payload.transaction_ids,
        reason=payload.reason,
        idempotency_key=payload.idempotency_key,
        request_id=request_id_var.get(),
    )
    return [_to_tx_response(tx) for tx in txs]


@router.get(
    "/teams/{team_id}/score",
    response_model=TeamScorePublicResponse,
    responses=_LIVE_RESPONSES,
    summary="Get authenticated team score breakdown (owner team or Admin/Judge)",
)
async def get_team_score(
    request: Request,
    team_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> TeamScorePublicResponse:
    """Return exact-Decimal own-score breakdown omitting secret role multipliers."""
    principal = _authenticate(
        request,
        authorization,
        allowed_roles=_TEAM_SCORE_ROLES,
        action="get_team_score",
    )
    if principal.role not in _ADMIN_OR_JUDGE and principal.team_id != team_id:
        raise ForbiddenError("Teams may only read their own score breakdown.")
    container = request.app.state.container
    rec = container.ledger.reconcile_team_balance(event_id=event_id, team_id=team_id)
    round_breakdown: dict[int, Decimal] = {}
    for round_key, delta in rec.round_totals.items():
        if round_key is None:
            continue
        match = _ROUND_NUM_RE.search(round_key)
        if match:
            rnum = int(match.group(1))
            round_breakdown[rnum] = round_breakdown.get(rnum, Decimal("0.00")) + delta
    return TeamScorePublicResponse(
        team_id=team_id,
        event_id=event_id,
        total_points=rec.total_points,
        round_breakdown=round_breakdown,
        category_breakdown=rec.category_totals,
        computed_at_utc=container.clock.now_utc(),
    )
