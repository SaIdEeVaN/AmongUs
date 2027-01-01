"""Scoring rule constants, exact Decimal quantization, and explicit policy options.

Every value here maps directly to the Master Project Instruction and the Dec 2026
Member Work Allocation PDF. No scoring rule is invented or inferred from test names.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from amongus_m6.domain.enums import ScoringEventType
    from amongus_m6.domain.identifiers import StableId

POINTS_QUANT = Decimal("0.01")
SHARE_QUANT = Decimal("0.000001")

# --- Crewmate / Detective / Ghost rules (Module 2) ---
ORGANIC_POINTS_PER_SEVERITY = Decimal("10.00")
SABOTAGE_FIX_POINTS = Decimal("15.00")
FIRST_THREE_FIXERS_BONUS = Decimal("5.00")
FIRST_THREE_MAX_RANK = 3
ALL_VISIBLE_GREEN_BONUS = Decimal("5.00")
LINT_CLEAN_BONUS = Decimal("5.00")
CREWMATE_SURVIVAL_BONUS = Decimal("5.00")
GHOST_FIX_MULTIPLIER = Decimal("0.5")
DOUBLE_TIME_MULTIPLIER = Decimal("2")
DOUBLE_TIME_ALLOWED_ROUND = 5

# --- Impostor rules (Module 3) ---
IMPOSTOR_MINOR_SABOTAGE_POINTS = Decimal("10.00")
IMPOSTOR_MAJOR_SABOTAGE_POINTS = Decimal("20.00")
IMPOSTOR_CRITICAL_SABOTAGE_POINTS = Decimal("35.00")
IMPOSTOR_MIN_SURVIVAL_SHARE = Decimal("0.3")
IMPOSTOR_CASCADE_MULTIPLIER = Decimal("1.5")
IMPOSTOR_SURVIVAL_BONUS = Decimal("20.00")
IMPOSTOR_EJECTION_CREDIT_POINTS = Decimal("15.00")
IMPOSTOR_ORGANIC_FIX_MULTIPLIER = Decimal("0.5")

# --- Metadata constraints ---
MIN_ORGANIC_SEVERITY = 1
MAX_ORGANIC_SEVERITY = 3


class ScoringRuleError(ValueError):
    """Raised when scoring inputs violate domain invariants."""


class MissingBugMetadataError(ScoringRuleError):
    """Raised when a passed test lacks explicit BugMetadata (never inferred from test names)."""


def quantize_points(value: Decimal) -> Decimal:
    """Quantize a finite Decimal point total to 2 decimal places (ROUND_HALF_UP)."""
    if not value.is_finite():
        raise ScoringRuleError("Points must be a finite Decimal")
    return value.quantize(POINTS_QUANT, rounding=ROUND_HALF_UP)


def quantize_share(value: Decimal) -> Decimal:
    """Quantize a finite Decimal fraction to 6 decimal places (ROUND_HALF_UP)."""
    if not value.is_finite():
        raise ScoringRuleError("Share must be a finite Decimal")
    return value.quantize(SHARE_QUANT, rounding=ROUND_HALF_UP)


def build_scoring_idempotency_key(
    *,
    event_id: str,
    round_id: str,
    team_id: str,
    event_type: ScoringEventType,
    reference_key: str,
) -> str:
    """Produce a deterministic, collision-resistant idempotency key preventing double-scoring."""
    canonical = f"{event_id}\x1f{round_id}\x1f{team_id}\x1f{event_type.value}\x1f{reference_key}"
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:40]
    return f"sc:{digest}"


@dataclass(frozen=True, slots=True)
class ScoreLineItem:
    """Deterministic atomic scoring output prior to ledger persistence."""

    event_id: str
    round_id: str
    team_id: str
    event_type: ScoringEventType
    points_delta: Decimal
    reason: str
    reference_key: str
    reference_id: StableId | None
    idempotency_key: str


@dataclass(frozen=True, slots=True)
class ScoringPolicy:
    """Explicit flags for documented specification ambiguities (never silently assumed).

    Defaults strictly apply the literal phrasing in the specification:
    - "Ghost fix points: 50% of normal fix points" -> applies 50% to organic/sabotage
      fix points (including Double Time on those fix tests), leaving non-fix bonuses
      configurable here until the committee freezes them.
    """

    ghost_halves_first_three_bonus: bool = False
    ghost_earns_visible_and_lint_bonuses: bool = False
    impostor_earns_double_time_on_organic_fix: bool = True
    allow_zero_denominator_survival_floor: bool = True
