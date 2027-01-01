"""Schemas for health, readiness, and non-sensitive system metadata endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class LivenessResponse(BaseModel):
    """Response returned by liveness probe endpoints."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]
    service: str
    version: str
    environment: str
    timestamp_utc: str


class DependencyStatus(BaseModel):
    """Status of a single runtime dependency check."""

    model_config = ConfigDict(extra="forbid")

    name: str
    status: Literal["ok", "disabled", "unavailable"]
    required: bool


class ReadinessResponse(BaseModel):
    """Response returned by the readiness probe endpoint."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ready", "not_ready"]
    service: str
    version: str
    timestamp_utc: str
    checks: list[DependencyStatus]


class SystemInfoResponse(BaseModel):
    """Non-sensitive service metadata for integration discovery."""

    model_config = ConfigDict(extra="forbid")

    service: str
    version: str
    api_version: str
    phase: str
    scoring_enabled: bool
    sandbox_enabled: bool
    integration_mode: str
