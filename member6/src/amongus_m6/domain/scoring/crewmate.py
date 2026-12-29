"""Crewmate and Detective scoring rules (Module 2 — zero FastAPI/Docker/DB imports)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from amongus_m6.domain.enums import BugKind, ScoringEventType
from amongus_m6.domain.scoring.scoring_rules import (
    ALL_VISIBLE_GREEN_BONUS,
    CREWMATE_SURVIVAL_BONUS,
    DOUBLE_TIME_ALLOWED_ROUND,
    DOUBLE_TIME_MULTIPLIER,
    FIRST_THREE_FIXERS_BONUS,
    FIRST_THREE_MAX_RANK,
    LINT_CLEAN_BONUS,
    MAX_ORGANIC_SEVERITY,
    MIN_ORGANIC_SEVERITY,
    ORGANIC_POINTS_PER_SEVERITY,
    SABOTAGE_FIX_POINTS,
    MissingBugMetadataError,
    ScoreLineItem,
    ScoringPolicy,
    ScoringRuleError,
    build_scoring_idempotency_key,
    quantize_points,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from amongus_m6.domain.contracts import BugMetadata


@dataclass(frozen=True, slots=True)
class SabotageFixClaim:
    """Verified sabotage hidden-test pass claim with deterministic fixer rank in zone."""

    sabotage_id: str
    passed: bool
    is_red_herring: bool = False
    fixer_rank_in_zone: int | None = None
    is_double_time_marked: bool = False


@dataclass(frozen=True, slots=True)
class CrewmateRoundInput:
    """Pure scoring inputs for one Crewmate/Detective/Ghost team in one round."""

    event_id: str
    round_id: str
    round_number: int
    team_id: str
    passed_organic_test_ids: tuple[str, ...]
    bug_metadata_by_test_id: Mapping[str, BugMetadata]
    sabotage_claims: tuple[SabotageFixClaim, ...] = ()
    visible_tests_total: int = 0
    visible_tests_passed: int = 0
    lint_ran: bool = False
    new_lint_warnings: int = 0
    survived_round: bool = False
    is_double_time_active: bool = False


def _validate_round_inputs(
    *,
    round_number: int,
    is_double_time_active: bool,
    visible_tests_total: int,
    visible_tests_passed: int,
    new_lint_warnings: int,
) -> None:
    if not (1 <= round_number <= 5):
        raise ScoringRuleError(f"round_number must be within 1..5, got {round_number}")
    if is_double_time_active and round_number != DOUBLE_TIME_ALLOWED_ROUND:
        raise ScoringRuleError(
            f"Double Time is only valid in round {DOUBLE_TIME_ALLOWED_ROUND}, got {round_number}"
        )
    if visible_tests_total < 0 or visible_tests_passed < 0:
        raise ScoringRuleError("visible test counts must be non-negative")
    if visible_tests_passed > visible_tests_total:
        raise ScoringRuleError("visible_tests_passed cannot exceed visible_tests_total")
    if new_lint_warnings < 0:
        raise ScoringRuleError("new_lint_warnings must be non-negative")


def _make_item(
    *,
    event_id: str,
    round_id: str,
    team_id: str,
    event_type: ScoringEventType,
    points_delta: Decimal,
    reason: str,
    reference_key: str,
    reference_id: str | None,
) -> ScoreLineItem:
    return ScoreLineItem(
        event_id=event_id,
        round_id=round_id,
        team_id=team_id,
        event_type=event_type,
        points_delta=quantize_points(points_delta),
        reason=reason,
        reference_key=reference_key,
        reference_id=reference_id,
        idempotency_key=build_scoring_idempotency_key(
            event_id=event_id,
            round_id=round_id,
            team_id=team_id,
            event_type=event_type,
            reference_key=reference_key,
        ),
    )


def score_organic_bug_fixes(
    *,
    event_id: str,
    round_id: str,
    round_number: int,
    team_id: str,
    passed_organic_test_ids: Sequence[str],
    bug_metadata_by_test_id: Mapping[str, BugMetadata],
    is_double_time_active: bool,
    multiplier: Decimal = Decimal("1"),
    event_type: ScoringEventType = ScoringEventType.ORGANIC_BUG_FIX,
    label: str = "Crewmate",
    apply_double_time: bool = True,
) -> list[ScoreLineItem]:
    """Score passed organic hidden tests using explicit BugMetadata ONLY.

    Never infers severity from test names; raises MissingBugMetadataError if absent.
    Deduplicates identical test IDs and emits items sorted deterministically by test_id.
    """
    if not (1 <= round_number <= 5):
        raise ScoringRuleError(f"round_number must be within 1..5, got {round_number}")
    if is_double_time_active and round_number != DOUBLE_TIME_ALLOWED_ROUND:
        raise ScoringRuleError("Double Time is only valid in round 5")

    items: list[ScoreLineItem] = []
    # Deduplicate and sort for deterministic, duplicate-proof scoring.
    for test_id in sorted(set(passed_organic_test_ids)):
        metadata = bug_metadata_by_test_id.get(test_id)
        if metadata is None:
            raise MissingBugMetadataError(
                f"Missing BugMetadata for passed test '{test_id}' "
                "(severity is never inferred from test names)"
            )
        if metadata.bug_kind != BugKind.ORGANIC:
            raise ScoringRuleError(
                f"Test '{test_id}' belongs to bug kind '{metadata.bug_kind}', expected 'organic'"
            )
        if not (MIN_ORGANIC_SEVERITY <= metadata.severity <= MAX_ORGANIC_SEVERITY):
            raise ScoringRuleError(
                f"Invalid organic severity {metadata.severity} for bug '{metadata.bug_id}' "
                f"(expected {MIN_ORGANIC_SEVERITY}..{MAX_ORGANIC_SEVERITY})"
            )

        base_points = ORGANIC_POINTS_PER_SEVERITY * Decimal(metadata.severity)
        scaled_base = quantize_points(base_points * multiplier)
        items.append(
            _make_item(
                event_id=event_id,
                round_id=round_id,
                team_id=team_id,
                event_type=event_type,
                points_delta=scaled_base,
                reason=(
                    f"{label} organic fix for {metadata.bug_id} "
                    f"(severity {metadata.severity} x 10 x {multiplier})"
                ),
                reference_key=f"organic:{test_id}",
                reference_id=metadata.bug_id,
            )
        )

        if (
            apply_double_time
            and is_double_time_active
            and round_number == DOUBLE_TIME_ALLOWED_ROUND
            and metadata.is_double_time_marked
        ):
            extra_factor = DOUBLE_TIME_MULTIPLIER - Decimal("1")
            dt_bonus = quantize_points(base_points * extra_factor * multiplier)
            items.append(
                _make_item(
                    event_id=event_id,
                    round_id=round_id,
                    team_id=team_id,
                    event_type=ScoringEventType.DOUBLE_TIME_BONUS,
                    points_delta=dt_bonus,
                    reason=(
                        f"{label} Double Time bonus for marked round-5 test ({metadata.bug_id})"
                    ),
                    reference_key=f"double_time:{test_id}",
                    reference_id=metadata.bug_id,
                )
            )

    return items


def _dedupe_sabotage_claims(
    claims: Sequence[SabotageFixClaim],
) -> list[SabotageFixClaim]:
    """Ensure each sabotage_id is counted at most once per team per round."""
    by_id: dict[str, SabotageFixClaim] = {}
    for claim in sorted(claims, key=lambda c: c.sabotage_id):
        if claim.fixer_rank_in_zone is not None and claim.fixer_rank_in_zone < 1:
            raise ScoringRuleError(
                f"fixer_rank_in_zone must be >= 1 for sabotage '{claim.sabotage_id}'"
            )
        existing = by_id.get(claim.sabotage_id)
        if existing is None:
            by_id[claim.sabotage_id] = claim
            continue
        # Conflict guard: do not silently pick between contradictory claims.
        if (
            existing.passed != claim.passed
            or existing.is_red_herring != claim.is_red_herring
            or existing.fixer_rank_in_zone != claim.fixer_rank_in_zone
            or existing.is_double_time_marked != claim.is_double_time_marked
        ):
            raise ScoringRuleError(
                f"Conflicting duplicate sabotage claim for '{claim.sabotage_id}'"
            )
    return list(by_id.values())


def score_sabotage_fixes(
    *,
    event_id: str,
    round_id: str,
    round_number: int,
    team_id: str,
    sabotage_claims: Sequence[SabotageFixClaim],
    is_double_time_active: bool,
    fix_multiplier: Decimal = Decimal("1"),
    first_three_multiplier: Decimal = Decimal("1"),
    label: str = "Crewmate",
) -> list[ScoreLineItem]:
    """Score verified sabotage fixes (+15) and first-three-in-zone bonus (+5)."""
    items: list[ScoreLineItem] = []
    for claim in _dedupe_sabotage_claims(sabotage_claims):
        if claim.is_red_herring or not claim.passed:
            continue

        fix_points = quantize_points(SABOTAGE_FIX_POINTS * fix_multiplier)
        items.append(
            _make_item(
                event_id=event_id,
                round_id=round_id,
                team_id=team_id,
                event_type=ScoringEventType.SABOTAGE_BUG_FIX,
                points_delta=fix_points,
                reason=f"{label} sabotage fix for {claim.sabotage_id} (15 x {fix_multiplier})",
                reference_key=f"sabotage:{claim.sabotage_id}",
                reference_id=claim.sabotage_id,
            )
        )

        if (
            is_double_time_active
            and round_number == DOUBLE_TIME_ALLOWED_ROUND
            and claim.is_double_time_marked
        ):
            dt_bonus = quantize_points(
                SABOTAGE_FIX_POINTS * (DOUBLE_TIME_MULTIPLIER - Decimal("1")) * fix_multiplier
            )
            items.append(
                _make_item(
                    event_id=event_id,
                    round_id=round_id,
                    team_id=team_id,
                    event_type=ScoringEventType.DOUBLE_TIME_BONUS,
                    points_delta=dt_bonus,
                    reason=(
                        f"{label} Double Time bonus for marked sabotage test ({claim.sabotage_id})"
                    ),
                    reference_key=f"double_time_sabotage:{claim.sabotage_id}",
                    reference_id=claim.sabotage_id,
                )
            )

        if (
            claim.fixer_rank_in_zone is not None
            and 1 <= claim.fixer_rank_in_zone <= FIRST_THREE_MAX_RANK
            and first_three_multiplier > Decimal("0")
        ):
            bonus_points = quantize_points(FIRST_THREE_FIXERS_BONUS * first_three_multiplier)
            items.append(
                _make_item(
                    event_id=event_id,
                    round_id=round_id,
                    team_id=team_id,
                    event_type=ScoringEventType.SABOTAGE_FIRST_THREE_BONUS,
                    points_delta=bonus_points,
                    reason=(
                        f"{label} first-three zone fixer bonus "
                        f"(rank {claim.fixer_rank_in_zone}, sabotage {claim.sabotage_id})"
                    ),
                    reference_key=f"sabotage_first3:{claim.sabotage_id}",
                    reference_id=claim.sabotage_id,
                )
            )

    return items


def calculate_crewmate_round_items(
    data: CrewmateRoundInput,
    *,
    policy: ScoringPolicy | None = None,
    label: str = "Crewmate",
) -> list[ScoreLineItem]:
    """Compute all deterministic round line items for a Crewmate team."""
    _ = policy or ScoringPolicy()
    _validate_round_inputs(
        round_number=data.round_number,
        is_double_time_active=data.is_double_time_active,
        visible_tests_total=data.visible_tests_total,
        visible_tests_passed=data.visible_tests_passed,
        new_lint_warnings=data.new_lint_warnings,
    )

    items: list[ScoreLineItem] = []
    items.extend(
        score_organic_bug_fixes(
            event_id=data.event_id,
            round_id=data.round_id,
            round_number=data.round_number,
            team_id=data.team_id,
            passed_organic_test_ids=data.passed_organic_test_ids,
            bug_metadata_by_test_id=data.bug_metadata_by_test_id,
            is_double_time_active=data.is_double_time_active,
            multiplier=Decimal("1"),
            label=label,
        )
    )
    items.extend(
        score_sabotage_fixes(
            event_id=data.event_id,
            round_id=data.round_id,
            round_number=data.round_number,
            team_id=data.team_id,
            sabotage_claims=data.sabotage_claims,
            is_double_time_active=data.is_double_time_active,
            fix_multiplier=Decimal("1"),
            first_three_multiplier=Decimal("1"),
            label=label,
        )
    )

    if data.visible_tests_total > 0 and data.visible_tests_passed == data.visible_tests_total:
        items.append(
            _make_item(
                event_id=data.event_id,
                round_id=data.round_id,
                team_id=data.team_id,
                event_type=ScoringEventType.ALL_VISIBLE_GREEN,
                points_delta=ALL_VISIBLE_GREEN_BONUS,
                reason=f"{label} all visible tests green ({data.visible_tests_passed})",
                reference_key=f"visible_green:{data.round_id}",
                reference_id=data.round_id,
            )
        )

    if data.lint_ran and data.new_lint_warnings == 0:
        items.append(
            _make_item(
                event_id=data.event_id,
                round_id=data.round_id,
                team_id=data.team_id,
                event_type=ScoringEventType.LINT_CLEAN,
                points_delta=LINT_CLEAN_BONUS,
                reason=f"{label} lint clean with zero new warnings",
                reference_key=f"lint_clean:{data.round_id}",
                reference_id=data.round_id,
            )
        )

    if data.survived_round:
        items.append(
            _make_item(
                event_id=data.event_id,
                round_id=data.round_id,
                team_id=data.team_id,
                event_type=ScoringEventType.ROUND_SURVIVAL_CREWMATE,
                points_delta=CREWMATE_SURVIVAL_BONUS,
                reason=f"{label} survived round {data.round_number}",
                reference_key=f"survival:{data.round_id}",
                reference_id=data.round_id,
            )
        )

    return items


def calculate_detective_round_items(
    data: CrewmateRoundInput,
    *,
    policy: ScoringPolicy | None = None,
) -> list[ScoreLineItem]:
    """Detective scores identically to Crewmate (Module 2 rule)."""
    return calculate_crewmate_round_items(data, policy=policy, label="Detective")
