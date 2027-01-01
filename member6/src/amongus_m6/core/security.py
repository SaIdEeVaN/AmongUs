"""Security primitives: principal types, roles, and constant-time comparison helpers."""

from __future__ import annotations

import hmac
from dataclasses import dataclass, field
from enum import StrEnum


class PrincipalRole(StrEnum):
    """Access roles used across Member 6 endpoints."""

    TEAM_CREWMATE = "team_crewmate"
    TEAM_DETECTIVE = "team_detective"
    TEAM_IMPOSTOR = "team_impostor"
    MODERATOR = "moderator"
    JUDGE = "judge"
    ADMIN = "admin"
    SERVICE_INTERNAL = "service_internal"
    READONLY_PROJECTOR = "readonly_projector"


@dataclass(frozen=True, slots=True)
class AuthPrincipal:
    """Verified caller identity populated by the Member 1 auth adapter."""

    subject_id: str
    role: PrincipalRole
    team_id: str | None = None
    zone_id: str | None = None
    scopes: frozenset[str] = field(default_factory=frozenset)


def constant_time_equals(expected: str, provided: str) -> bool:
    """Compare two secrets without short-circuit timing leaks."""
    return hmac.compare_digest(expected.encode("utf-8"), provided.encode("utf-8"))
