"""Stable validated identifiers, exact decimal types, and UTC timestamp validators."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, Field

_STABLE_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,63}$"
_SHA256_PATTERN = r"^[0-9a-f]{64}$"
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _require_utc_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (UTC recommended)")
    return value.astimezone(UTC)


def _strip_and_require_reason(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) < 3:
        raise ValueError("Reason must contain at least 3 non-whitespace characters")
    if _CONTROL_CHAR_RE.search(cleaned):
        raise ValueError("Reason must not contain control characters")
    return cleaned


def _strip_and_require_text(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Value must not be empty or whitespace-only")
    if _CONTROL_CHAR_RE.search(cleaned):
        raise ValueError("Value must not contain control characters")
    return cleaned


def _require_finite_decimal(value: Decimal) -> Decimal:
    if not value.is_finite():
        raise ValueError("Decimal value must be finite (no NaN or Infinity)")
    return value


def _require_share_range(value: Decimal) -> Decimal:
    if not value.is_finite():
        raise ValueError("Share must be finite")
    if value < Decimal("0") or value > Decimal("1"):
        raise ValueError("Share must be between 0 and 1 inclusive")
    return value


# Stable opaque identifiers (compatible with UUIDs, slugs, or Member 1-5 string/int keys).
StableId = Annotated[
    str,
    Field(min_length=2, max_length=64, pattern=_STABLE_ID_PATTERN),
]
TeamId = Annotated[
    str,
    Field(min_length=2, max_length=64, pattern=_STABLE_ID_PATTERN, description="Stable team ID"),
]
ParticipantId = Annotated[
    str,
    Field(
        min_length=2,
        max_length=64,
        pattern=_STABLE_ID_PATTERN,
        description="Stable participant ID",
    ),
]
ZoneId = Annotated[
    str,
    Field(min_length=2, max_length=64, pattern=_STABLE_ID_PATTERN, description="Stable zone ID"),
]
EventId = Annotated[
    str,
    Field(min_length=2, max_length=64, pattern=_STABLE_ID_PATTERN, description="Stable event ID"),
]
RoundId = Annotated[
    str,
    Field(min_length=2, max_length=64, pattern=_STABLE_ID_PATTERN, description="Stable round ID"),
]
RoundNumber = Annotated[
    int,
    Field(ge=1, le=5, description="Official game round number (1-5)"),
]
SubmissionId = StableId
JobId = StableId
SabotageId = StableId
BugId = StableId
TransactionId = StableId
BallotId = StableId
AuditId = StableId
IdempotencyKey = Annotated[
    str,
    Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$"),
]

# Integrity and human-entered text types.
Sha256Hex = Annotated[
    str,
    Field(min_length=64, max_length=64, pattern=_SHA256_PATTERN),
]
NonEmptyText = Annotated[
    str,
    Field(min_length=1, max_length=256),
    AfterValidator(_strip_and_require_text),
]
NonEmptyReason = Annotated[
    str,
    Field(min_length=3, max_length=500),
    AfterValidator(_strip_and_require_reason),
]
UtcDatetime = Annotated[datetime, AfterValidator(_require_utc_aware)]

# Exact numeric types (never float for points or survival share).
PointsDecimal = Annotated[
    Decimal,
    Field(max_digits=12, decimal_places=2),
    AfterValidator(_require_finite_decimal),
]
NonNegativePointsDecimal = Annotated[
    Decimal,
    Field(ge=Decimal("0"), max_digits=12, decimal_places=2),
    AfterValidator(_require_finite_decimal),
]
ShareDecimal = Annotated[
    Decimal,
    Field(ge=Decimal("0"), le=Decimal("1"), max_digits=7, decimal_places=6),
    AfterValidator(_require_share_range),
]
