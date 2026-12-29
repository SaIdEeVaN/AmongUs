"""Liveness and readiness probe endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from amongus_m6.api.v1.schemas.health import (
    DependencyStatus,
    LivenessResponse,
    ReadinessResponse,
)

router = APIRouter(tags=["health"])


def _build_liveness(request: Request) -> LivenessResponse:
    container = request.app.state.container
    settings = container.settings
    return LivenessResponse(
        status="ok",
        service=settings.service_name,
        version=settings.service_version,
        environment=settings.app_env,
        timestamp_utc=container.clock.now_utc().isoformat(),
    )


@router.get("/health", response_model=LivenessResponse, summary="Basic service health check")
async def health(request: Request) -> LivenessResponse:
    """Convenience health check confirming the API process is running."""
    return _build_liveness(request)


@router.get("/health/live", response_model=LivenessResponse, summary="Liveness probe")
async def health_live(request: Request) -> LivenessResponse:
    """Reports whether the HTTP process is alive (does not probe external dependencies)."""
    return _build_liveness(request)


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse, "description": "Required dependency unavailable"}},
    summary="Readiness probe",
)
async def health_ready(request: Request, response: Response) -> ReadinessResponse:
    """Reports whether required dependencies (database, queue, enabled sandbox) are ready."""
    container = request.app.state.container
    settings = container.settings
    ready, checks = container.check_readiness()
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        service=settings.service_name,
        version=settings.service_version,
        timestamp_utc=container.clock.now_utc().isoformat(),
        checks=[
            DependencyStatus(name=c.name, status=c.status, required=c.required) for c in checks
        ],
    )
