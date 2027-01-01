"""Impostor scoring rules (Module 3 — zero FastAPI/Docker/DB imports)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from amongus_m6.domain.enums import SabotageTier, ScoringEventType
from amongus_m6.domain.scoring.crewmate import _make_item, score_organic_bug_fixes
from amongus_m6.domain.scoring.scoring_rules import (
    DOUBLE_TIME_ALLOWED_ROUND,
    IMPOSTOR_CASCADE_MULTIPLIER,
    IMPOSTOR_CRITICAL_SABOTAGE_POINTS,
    IMPOSTOR_EJECTION_CREDIT_POINTS,
    IMPOSTOR_MAJOR_SABOTAGE_POINTS,
    IMPOSTOR_MIN_SURVIVAL_SHARE,
    IMPOSTOR_MINOR_SABOTAGE_POINTS,
    IMPOSTOR_ORGANIC_FIX_MULTIPLIER,
    IMPOSTOR_SURVIVAL_BONUS,
    ScoreLineItem,
    ScoringPolicy,
    ScoringRuleError,
    quantize_points,
    quantize_share,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from amongus_m6.domain.contracts import BugMetadata


@dataclass(frozen=True, slots=True)
class SurvivalShareResult:
    """Exact Decimal survival-share result retaining raw and floored (min 0.3) values."""

    failing_crewmate_teams: int
    total_crewmate_teams: int
    raw_share: Decimal
    effective_share: Decimal


@dataclass(frozen=True, slots=True)
class ImpostorSabotageOutcome:
    """Verified hard-stop (22:00) sabotage outcome for scoring an Impostor team."""

    sabotage_id: str
    tier: SabotageTier
    failing_crewmate_teams: int
    total_crewmate_teams: int
    is_cascade: bool = False
    is_red_herring: bool = False


@dataclass(frozen=True, slots=True)
class ImpostorRoundInput:
    """Pure scoring inputs for one Impostor team in one round."""

    event_id: str
    round_id: str
    round_number: int
    team_id: str
    sabotage_outcomes: tuple[ImpostorSabotageOutcome, ...] = ()
    survived_round: bool = False
    ejected_crewmate_count: int = 0
    passed_organic_test_ids: tuple[str, ...] = ()
    bug_metadata_by_test_id: Mapping[str, BugMetadata] | None = None
    is_double_time_active: bool = False


def sabotage_base_points(tier: SabotageTier, *, is_red_herring: bool = False) -> Decimal:
    """Return tier base points: Minor=10, Major=20, Critical=35, Red Herring=0."""
    if is_red_herring:
        return Decimal("0.00")
    if tier == SabotageTier.MINOR:
        return IMPOSTOR_MINOR_SABOTAGE_POINTS
    if tier == SabotageTier.MAJOR:
        return IMPOSTOR_MAJOR_SABOTAGE_POINTS
    if tier == SabotageTier.CRITICAL:
        return IMPOSTOR_CRITICAL_SABOTAGE_POINTS
    raise ScoringRuleError(f"Unsupported sabotage tier: {tier}")


def calculate_survival_share(
    *,
    failing_crewmate_teams: int,
    total_crewmate_teams: int,
    allow_zero_denominator_floor: bool = True,
) -> SurvivalShareResult:
    """Compute fraction of Crewmate teams still failing at hard stop, floored at 0.3."""
    if failing_crewmate_teams < 0 or total_crewmate_teams < 0:
        raise ScoringRuleError("Crewmate team counts must be non-negative")
    if failing_crewmate_teams > total_crewmate_teams:
        raise ScoringRuleError("failing_crewmate_teams cannot exceed total_crewmate_teams")

    if total_crewmate_teams == 0:
        if not allow_zero_denominator_floor:
            raise ScoringRuleError("total_crewmate_teams cannot be zero")
        floor_share = quantize_share(IMPOSTOR_MIN_SURVIVAL_SHARE)
        return SurvivalShareResult(
            failing_crewmate_teams=0,
            total_crewmate_teams=0,
            raw_share=Decimal("0.000000"),
            effective_share=floor_share,
        )

    raw = Decimal(failing_crewmate_teams) / Decimal(total_crewmate_teams)
    effective = max(raw, IMPOSTOR_MIN_SURVIVAL_SHARE)
    return SurvivalShareResult(
        failing_crewmate_teams=failing_crewmate_teams,
        total_crewmate_teams=total_crewmate_teams,
        raw_share=quantize_share(raw),
        effective_share=quantize_share(effective),
    )


def _dedupe_sabotage_outcomes(
    outcomes: tuple[ImpostorSabotageOutcome, ...],
) -> list[ImpostorSabotageOutcome]:
    by_id: dict[str, ImpostorSabotageOutcome] = {}
    for outcome in sorted(outcomes, key=lambda o: o.sabotage_id):
        existing = by_id.get(outcome.sabotage_id)
        if existing is None:
            by_id[outcome.sabotage_id] = outcome
            continue
        if existing != outcome:
            raise ScoringRuleError(
                f"Conflicting duplicate sabotage outcome for '{outcome.sabotage_id}'"
            )
    return list(by_id.values())


def calculate_impostor_round_items(
    data: ImpostorRoundInput,
    *,
    policy: ScoringPolicy | None = None,
) -> list[ScoreLineItem]:
    """Compute all deterministic round line items for an Impostor team."""
    cfg = policy or ScoringPolicy()
    if not (1 <= data.round_number <= 5):
        raise ScoringRuleError(f"round_number must be within 1..5, got {data.round_number}")
    if data.is_double_time_active and data.round_number != DOUBLE_TIME_ALLOWED_ROUND:
        raise ScoringRuleError("Double Time is only valid in round 5")
    if data.ejected_crewmate_count < 0:
        raise ScoringRuleError("ejected_crewmate_count must be non-negative")

    items: list[ScoreLineItem] = []

    for outcome in _dedupe_sabotage_outcomes(data.sabotage_outcomes):
        if outcome.is_red_herring:
            continue

        tier_points = sabotage_base_points(outcome.tier, is_red_herring=False)
        share = calculate_survival_share(
            failing_crewmate_teams=outcome.failing_crewmate_teams,
            total_crewmate_teams=outcome.total_crewmate_teams,
            allow_zero_denominator_floor=cfg.allow_zero_denominator_survival_floor,
        )
        # Keep exact Decimal arithmetic before rounding so base + cascade_bonus == total.
        exact_effective_share = (
            max(
                Decimal(outcome.failing_crewmate_teams) / Decimal(outcome.total_crewmate_teams),
                IMPOSTOR_MIN_SURVIVAL_SHARE,
            )
            if outcome.total_crewmate_teams > 0
            else IMPOSTOR_MIN_SURVIVAL_SHARE
        )
        exact_base = tier_points * exact_effective_share
        rounded_base = quantize_points(exact_base)

        items.append(
            _make_item(
                event_id=data.event_id,
                round_id=data.round_id,
                team_id=data.team_id,
                event_type=ScoringEventType.IMPOSTOR_SABOTAGE,
                points_delta=rounded_base,
                reason=(
                    f"Impostor {outcome.tier.value} sabotage {outcome.sabotage_id} "
                    f"({tier_points} x survival share {share.effective_share})"
                ),
                reference_key=f"imp_sabotage:{outcome.sabotage_id}",
                reference_id=outcome.sabotage_id,
            )
        )

        if outcome.is_cascade:
            exact_total = exact_base * IMPOSTOR_CASCADE_MULTIPLIER
            rounded_total = quantize_points(exact_total)
            cascade_bonus = rounded_total - rounded_base
            items.append(
                _make_item(
                    event_id=data.event_id,
                    round_id=data.round_id,
                    team_id=data.team_id,
                    event_type=ScoringEventType.IMPOSTOR_CASCADE_BONUS,
                    points_delta=cascade_bonus,
                    reason=(f"Impostor Cascade 1.5x uplift for sabotage {outcome.sabotage_id}"),
                    reference_key=f"imp_cascade:{outcome.sabotage_id}",
                    reference_id=outcome.sabotage_id,
                )
            )

    if data.survived_round:
        items.append(
            _make_item(
                event_id=data.event_id,
                round_id=data.round_id,
                team_id=data.team_id,
                event_type=ScoringEventType.IMPOSTOR_ROUND_SURVIVAL,
                points_delta=IMPOSTOR_SURVIVAL_BONUS,
                reason=f"Impostor survived round {data.round_number}",
                reference_key=f"imp_survival:{data.round_id}",
                reference_id=data.round_id,
            )
        )

    if data.ejected_crewmate_count > 0:
        credit = quantize_points(
            IMPOSTOR_EJECTION_CREDIT_POINTS * Decimal(data.ejected_crewmate_count)
        )
        items.append(
            _make_item(
                event_id=data.event_id,
                round_id=data.round_id,
                team_id=data.team_id,
                event_type=ScoringEventType.IMPOSTOR_EJECTION_CREDIT,
                points_delta=credit,
                reason=(
                    f"Impostor misdirection bonus: {data.ejected_crewmate_count} "
                    f"Crewmate ejection(s) in round {data.round_number}"
                ),
                reference_key=f"imp_ejection:{data.round_id}",
                reference_id=data.round_id,
            )
        )

    if data.passed_organic_test_ids:
        if data.bug_metadata_by_test_id is None:
            raise ScoringRuleError(
                "bug_metadata_by_test_id is required when passed_organic_test_ids is non-empty"
            )
        items.extend(
            score_organic_bug_fixes(
                event_id=data.event_id,
                round_id=data.round_id,
                round_number=data.round_number,
                team_id=data.team_id,
                passed_organic_test_ids=data.passed_organic_test_ids,
                bug_metadata_by_test_id=data.bug_metadata_by_test_id,
                is_double_time_active=data.is_double_time_active,
                multiplier=IMPOSTOR_ORGANIC_FIX_MULTIPLIER,
                event_type=ScoringEventType.IMPOSTOR_ORGANIC_FIX,
                label="Impostor",
                apply_double_time=cfg.impostor_earns_double_time_on_organic_fix,
            )
        )

    return items
