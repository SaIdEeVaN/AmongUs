"""Internal peer-trigger contracts, live admin audit log, queue metrics, and voting fallbacks."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Header, Path, Query, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from amongus_m6.api.v1.schemas.common import ProblemDetailsResponse, RequestSchema, ResponseSchema
from amongus_m6.api.v1.schemas.internal import (
    AuditEventResponse,
    RoundEndTriggerRequest,
    RoundStartRequest,
    SabotageEventIngestRequest,
)
from amongus_m6.core.errors import ForbiddenError, NotImplementedContractError, UnauthorizedError
from amongus_m6.core.logging import request_id_var
from amongus_m6.core.security import PrincipalRole
from amongus_m6.domain.identifiers import EventId, RoundId, ZoneId
from amongus_m6.domain.manual_fallbacks import MAX_FORMS_CSV_BYTES
from amongus_m6.queue.db_queue import DbQueueAdapter

router = APIRouter(tags=["admin-and-fallbacks"])

_STAFF_MONITOR_ROLES = frozenset(
    {PrincipalRole.ADMIN, PrincipalRole.JUDGE, PrincipalRole.MODERATOR}
)


class QueueMetricsResponse(BaseModel):
    """Live durable scoring queue monitoring snapshot (staff only)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    counts_by_status: dict[str, int]
    counts_by_lane_active: dict[str, int]
    active_depth: int
    max_queue_depth: int
    utilization_ratio: float
    oldest_pending_age_seconds: float | None


class GoogleFormsVoteImportRequest(RequestSchema):
    """Staff request importing a Google Forms fallback vote CSV for one zone/round."""

    event_id: EventId
    round_id: RoundId
    zone_id: ZoneId
    csv_text: str = Field(min_length=1, max_length=MAX_FORMS_CSV_BYTES)
    dry_run: bool = False


class GoogleFormsVoteImportResponse(ResponseSchema):
    """Summary returned after validating or importing a Google Forms fallback CSV."""

    event_id: EventId
    round_id: RoundId
    zone_id: ZoneId
    imported_count: int = Field(ge=0)
    skipped_existing_count: int = Field(ge=0)
    dry_run: bool
    ballot_ids: tuple[str, ...]


_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,63}$"
_LIVE_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ProblemDetailsResponse, "description": "Authentication required"},
    403: {"model": ProblemDetailsResponse, "description": "Forbidden"},
    404: {"model": ProblemDetailsResponse, "description": "Resource not found"},
    409: {"model": ProblemDetailsResponse, "description": "Conflict"},
    422: {"model": ProblemDetailsResponse, "description": "Validation failed"},
}
_COMMON_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ProblemDetailsResponse, "description": "Validation failed"},
    501: {"model": ProblemDetailsResponse, "description": "Contract defined; pending integration"},
}


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise UnauthorizedError("Authorization header must use Bearer scheme.")
    return parts[1].strip() or None


@router.post(
    "/internal/rounds/start",
    status_code=status.HTTP_202_ACCEPTED,
    responses=_COMMON_RESPONSES,
    summary="[PROVISIONAL] Member 2 round-start trigger",
)
async def trigger_round_start(payload: RoundStartRequest) -> dict[str, str]:
    """PROVISIONAL internal webhook announcing round schedule and chaos card."""
    _ = payload
    raise NotImplementedContractError("Round-start ingestion is deferred beyond Phase 2.")


@router.post(
    "/internal/rounds/{round_id}/end",
    status_code=status.HTTP_202_ACCEPTED,
    responses=_COMMON_RESPONSES,
    summary="[PROVISIONAL] Member 2 hard-stop (22:00) / vote-tally (29:00) trigger",
)
async def trigger_round_end(
    payload: RoundEndTriggerRequest,
    round_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
) -> dict[str, str]:
    """PROVISIONAL internal webhook triggering 22:00 scoring or 29:00 vote tally."""
    _ = (round_id, payload)
    raise NotImplementedContractError("Round-end orchestration is deferred beyond Phase 2.")


@router.post(
    "/internal/sabotages",
    status_code=status.HTTP_202_ACCEPTED,
    responses=_COMMON_RESPONSES,
    summary="[PROVISIONAL] Member 3 sabotage event ingest",
)
async def ingest_sabotage_event(payload: SabotageEventIngestRequest) -> dict[str, str]:
    """PROVISIONAL internal webhook recording sabotage events for scoring and evidence checks."""
    _ = payload
    raise NotImplementedContractError("Sabotage ingestion is deferred beyond Phase 2.")


@router.get(
    "/admin/audit-events",
    response_model=list[AuditEventResponse],
    responses=_LIVE_RESPONSES,
    summary="Query append-only hash-chained audit log (Admin/Judge only)",
)
async def list_audit_events(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    limit: int = Query(default=50, ge=1, le=500),
    authorization: Annotated[str | None, Header()] = None,
) -> list[AuditEventResponse]:
    """Return recent append-only audit log entries guarded strictly by Admin/Judge RBAC."""
    events = request.app.state.container.admin.list_audit_events(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        limit=limit,
    )
    return [
        AuditEventResponse(
            audit_id=ev.audit_id,
            event_id=ev.event_id,
            action=ev.action,
            actor_id=ev.actor_id,
            actor_role=ev.actor_role,
            resource_type=ev.resource_type,
            resource_id=ev.resource_id,
            reason=ev.reason,
            request_id=ev.request_id,
            metadata=ev.metadata,
            occurred_at_utc=ev.occurred_at_utc,
        )
        for ev in events
    ]


@router.post(
    "/admin/votes/import-forms-csv",
    status_code=status.HTTP_201_CREATED,
    response_model=GoogleFormsVoteImportResponse,
    responses=_LIVE_RESPONSES,
    summary="Import Google Forms fallback voting CSV (Admin/Judge/zone Moderator)",
)
async def import_google_forms_votes(
    request: Request,
    payload: GoogleFormsVoteImportRequest,
    authorization: Annotated[str | None, Header()] = None,
) -> GoogleFormsVoteImportResponse:
    """Validate and atomically import a Google Forms fallback vote CSV."""
    summary = request.app.state.container.admin.import_google_forms_csv(
        session_token=_extract_bearer(authorization),
        event_id=payload.event_id,
        round_id=payload.round_id,
        zone_id=payload.zone_id,
        csv_text=payload.csv_text,
        dry_run=payload.dry_run,
        request_id=request_id_var.get(),
    )
    return GoogleFormsVoteImportResponse(
        event_id=summary.event_id,
        round_id=summary.round_id,
        zone_id=summary.zone_id,
        imported_count=summary.imported_count,
        skipped_existing_count=summary.skipped_existing_count,
        dry_run=summary.dry_run,
        ballot_ids=summary.ballot_ids,
    )


@router.get(
    "/admin/votes/export.csv",
    response_class=PlainTextResponse,
    responses=_LIVE_RESPONSES,
    summary="Export Google Sheets-compatible vote tally CSV (Admin/Judge/zone Moderator)",
)
async def export_votes_sheets_csv(
    request: Request,
    event_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    round_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    zone_id: str = Query(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> PlainTextResponse:
    """Download formula-safe Google Sheets-compatible CSV with tally and one-third floor."""
    csv_text, _ = request.app.state.container.admin.export_votes_sheets_csv(
        session_token=_extract_bearer(authorization),
        event_id=event_id,
        round_id=round_id,
        zone_id=zone_id,
        request_id=request_id_var.get(),
    )
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="votes-{event_id}-{round_id}-{zone_id}.csv"'
            ),
        },
    )


@router.get(
    "/admin/queue/metrics",
    response_model=QueueMetricsResponse,
    responses={
        401: {"model": ProblemDetailsResponse, "description": "Authentication required"},
        403: {"model": ProblemDetailsResponse, "description": "Staff role required"},
    },
    summary="Get live durable queue metrics and backpressure utilization",
)
async def get_queue_metrics(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> QueueMetricsResponse:
    """Return live queue counts by status/lane and utilization for Member 8 monitoring."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError("Bearer authentication token is required.")
    token = authorization.split(" ", 1)[1].strip()
    container = request.app.state.container
    principal = container.member_1_identity.verify_session(token)
    if principal is None:
        raise UnauthorizedError("Invalid or expired session token.")
    if principal.role not in _STAFF_MONITOR_ROLES:
        raise ForbiddenError("Staff role is required to inspect queue metrics.")
    if not isinstance(container.queue, DbQueueAdapter):
        raise NotImplementedContractError("Queue metrics unavailable for configured adapter.")
    metrics = container.queue.get_metrics(now_utc=container.clock.now_utc())
    return QueueMetricsResponse(
        counts_by_status=metrics.counts_by_status,
        counts_by_lane_active=metrics.counts_by_lane_active,
        active_depth=metrics.active_depth,
        max_queue_depth=metrics.max_queue_depth,
        utilization_ratio=metrics.utilization_ratio,
        oldest_pending_age_seconds=metrics.oldest_pending_age_seconds,
    )
