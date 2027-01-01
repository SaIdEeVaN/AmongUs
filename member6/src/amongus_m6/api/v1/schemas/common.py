"""Common API v1 schema primitives (RFC 7807 error docs and provisional markers)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RequestSchema(BaseModel):
    """Strict base for incoming API payloads (blocks mass assignment via extra='forbid')."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ResponseSchema(BaseModel):
    """Strict base for outgoing API payloads."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ProblemDetailsResponse(ResponseSchema):
    """RFC 7807 Problem Details error envelope returned by all error handlers."""

    type: str
    title: str
    status: int = Field(ge=400, le=599)
    detail: str
    instance: str
    request_id: str | None = None
    errors: list[dict[str, Any]] | None = None
