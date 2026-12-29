"""Authenticated submission upload, status, job polling, and cancellation endpoints (Phase 6)."""

from __future__ import annotations

from typing import Annotated, Any

import anyio
from fastapi import APIRouter, File, Form, Header, Path, Query, Request, UploadFile, status

from amongus_m6.api.v1.schemas.common import ProblemDetailsResponse, RequestSchema
from amongus_m6.api.v1.schemas.submissions import (
    ReactorCheckRequest,
    SubmissionAcceptedResponse,
    SubmissionIntakeRequest,
    SubmissionJobResponse,
    SubmissionResponse,
)
from amongus_m6.core.errors import NotImplementedContractError, UnauthorizedError
from amongus_m6.core.logging import request_id_var
from amongus_m6.domain.enums import SubmissionSource  # noqa: TC001 — FastAPI runtime Form() type
from amongus_m6.domain.identifiers import NonEmptyReason

router = APIRouter(tags=["submissions"])

_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,63}$"
_COMMON_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ProblemDetailsResponse, "description": "Authentication required"},
    403: {"model": ProblemDetailsResponse, "description": "Forbidden"},
    404: {"model": ProblemDetailsResponse, "description": "Resource not found"},
    409: {"model": ProblemDetailsResponse, "description": "Conflict or illegal state"},
    422: {"model": ProblemDetailsResponse, "description": "Validation failed"},
}
_PROVISIONAL_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_COMMON_RESPONSES,
    501: {"model": ProblemDetailsResponse, "description": "Contract defined; pending Phase 7"},
}


class SubmissionCancelRequest(RequestSchema):
    """Mandatory reason for cancelling an unstarted queued submission."""

    reason: NonEmptyReason


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise UnauthorizedError("Authorization header must use Bearer scheme.")
    token = parts[1].strip()
    return token or None


async def _read_upload_bounded(upload: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded bytes incrementally with a hard cap (defends spoofed Content-Length)."""
    chunks: list[bytes] = []
    total = 0
    limit = max_bytes + 1
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            # Stop buffering immediately; validator rejects exact size cleanly.
            chunks.append(chunk[: max(0, limit - (total - len(chunk)))])
            break
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/submissions/upload",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=SubmissionAcceptedResponse,
    responses=_COMMON_RESPONSES,
    summary="Upload a team submission ZIP into the durable scoring queue",
)
async def upload_submission_zip(
    request: Request,
    file: Annotated[UploadFile, File(description="ZIP archive of allowlisted source files")],
    round_id: Annotated[str, Form(min_length=2, max_length=64, pattern=_ID_PATTERN)],
    source: Annotated[SubmissionSource, Form()],
    is_reactor_check: Annotated[bool, Form()] = False,
    client_commit_sha: Annotated[str | None, Form(pattern=r"^[0-9a-f]{7,40}$")] = None,
    authorization: Annotated[str | None, Header()] = None,
    idempotency_key: Annotated[
        str, Header(alias="Idempotency-Key", min_length=8, max_length=128)
    ] = ...,  # type: ignore[assignment]
) -> SubmissionAcceptedResponse:
    """Authenticate, validate ZIP safely (no host extraction), stage, and enqueue durably."""
    container = request.app.state.container
    token = _extract_bearer_token(authorization)
    raw_bytes = await _read_upload_bounded(file, container.settings.max_upload_bytes)
    req_id = request_id_var.get()
    result = await anyio.to_thread.run_sync(
        lambda: container.submissions.submit_archive(
            session_token=token,
            round_id=round_id,
            source=source,
            idempotency_key=idempotency_key,
            archive_bytes=raw_bytes,
            is_reactor_check=is_reactor_check,
            client_commit_sha=client_commit_sha,
            request_id=req_id,
        )
    )
    prefix = container.settings.api_v1_prefix
    return SubmissionAcceptedResponse(
        submission_id=result.submission.submission_id,
        job_id=result.job.job_id,
        status=result.submission.status,
        priority_lane=result.job.priority_lane,
        status_url=f"{prefix}/jobs/{result.job.job_id}",
        received_at_utc=result.submission.received_at_utc,
    )


@router.get(
    "/submissions/{submission_id}",
    response_model=SubmissionResponse,
    responses=_COMMON_RESPONSES,
    summary="Get authenticated team/staff submission status",
)
async def get_submission(
    request: Request,
    submission_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> SubmissionResponse:
    """Fetch submission status (teams may view only their own submissions)."""
    container = request.app.state.container
    token = _extract_bearer_token(authorization)
    sub = container.submissions.get_submission(session_token=token, submission_id=submission_id)
    return SubmissionResponse(
        submission_id=sub.submission_id,
        event_id=sub.event_id,
        round_id=sub.round_id,
        team_id=sub.team_id,
        zone_id=sub.zone_id,
        source=sub.source,
        status=sub.status,
        archive_sha256=sub.archive_sha256,
        is_reactor_check=sub.is_reactor_check,
        received_at_utc=sub.received_at_utc,
    )


@router.get(
    "/jobs/{job_id}",
    response_model=SubmissionJobResponse,
    responses=_COMMON_RESPONSES,
    summary="Get durable scoring job status",
)
async def get_job(
    request: Request,
    job_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> SubmissionJobResponse:
    """Fetch durable queue job status (teams may view only their own jobs)."""
    container = request.app.state.container
    token = _extract_bearer_token(authorization)
    job = container.submissions.get_job(session_token=token, job_id=job_id)
    return SubmissionJobResponse(
        job_id=job.job_id,
        submission_id=job.submission_id,
        round_id=job.round_id,
        priority_lane=job.priority_lane,
        status=job.status,
        attempt_count=job.attempt_count,
        max_attempts=job.max_attempts,
        enqueued_at_utc=job.enqueued_at_utc,
        started_at_utc=job.started_at_utc,
        completed_at_utc=job.completed_at_utc,
    )


@router.post(
    "/submissions/{submission_id}/cancel",
    response_model=SubmissionResponse,
    responses=_COMMON_RESPONSES,
    summary="Cancel an unstarted queued submission",
)
async def cancel_submission(
    request: Request,
    payload: SubmissionCancelRequest,
    submission_id: str = Path(min_length=2, max_length=64, pattern=_ID_PATTERN),
    authorization: Annotated[str | None, Header()] = None,
) -> SubmissionResponse:
    """Cancel a queued submission and its pending scoring job atomically."""
    container = request.app.state.container
    token = _extract_bearer_token(authorization)
    sub = container.submissions.cancel_submission(
        session_token=token,
        submission_id=submission_id,
        reason=payload.reason,
        request_id=request_id_var.get(),
    )
    return SubmissionResponse(
        submission_id=sub.submission_id,
        event_id=sub.event_id,
        round_id=sub.round_id,
        team_id=sub.team_id,
        zone_id=sub.zone_id,
        source=sub.source,
        status=sub.status,
        archive_sha256=sub.archive_sha256,
        is_reactor_check=sub.is_reactor_check,
        received_at_utc=sub.received_at_utc,
    )


@router.post(
    "/submissions",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=SubmissionAcceptedResponse,
    responses=_PROVISIONAL_RESPONSES,
    summary="[PROVISIONAL] Submit team code metadata",
)
async def submit_code_metadata(payload: SubmissionIntakeRequest) -> SubmissionAcceptedResponse:
    """PROVISIONAL metadata-only contract; use /submissions/upload for ZIP uploads."""
    _ = payload
    raise NotImplementedContractError(
        "Metadata-only submission contract is provisional; use POST /api/v1/submissions/upload."
    )


@router.post(
    "/reactor-checks",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=SubmissionAcceptedResponse,
    responses=_PROVISIONAL_RESPONSES,
    summary="[PROVISIONAL] Request on-demand Reactor fix check",
)
async def request_reactor_check(
    payload: ReactorCheckRequest,
    _dry_run: bool = Query(default=False),
) -> SubmissionAcceptedResponse:
    """PROVISIONAL Member 2/7 on-demand Reactor Meltdown sandbox execution contract."""
    _ = payload
    raise NotImplementedContractError("Reactor sandbox execution arrives with the Docker worker.")
