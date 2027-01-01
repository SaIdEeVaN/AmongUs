"""Aggregated /api/v1 router (Phase 1 foundation endpoints only)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from amongus_m6.api.v1.contracts.internal import router as internal_contracts_router
from amongus_m6.api.v1.contracts.rankings import router as rankings_contracts_router
from amongus_m6.api.v1.contracts.scoring import router as scoring_contracts_router
from amongus_m6.api.v1.contracts.submissions import router as submissions_contracts_router
from amongus_m6.api.v1.contracts.voting import router as voting_contracts_router
from amongus_m6.api.v1.schemas.health import SystemInfoResponse

api_v1_router = APIRouter()


@api_v1_router.get(
    "/system/info",
    response_model=SystemInfoResponse,
    tags=["system"],
    summary="Non-sensitive service metadata",
)
async def system_info(request: Request) -> SystemInfoResponse:
    """Returns basic non-sensitive version and phase metadata."""
    settings = request.app.state.container.settings
    return SystemInfoResponse(
        service=settings.service_name,
        version=settings.service_version,
        api_version="v1",
        phase="phase-16-independent-completion",
        scoring_enabled=False,
        sandbox_enabled=settings.sandbox_enabled,
        integration_mode=settings.integration_mode,
    )


api_v1_router.include_router(submissions_contracts_router)
api_v1_router.include_router(scoring_contracts_router)
api_v1_router.include_router(voting_contracts_router)
api_v1_router.include_router(rankings_contracts_router)
api_v1_router.include_router(internal_contracts_router)
