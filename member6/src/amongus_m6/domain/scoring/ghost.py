"""Ghost scoring rules (Module 2: fix points at 50% of normal Crewmate fix points)."""

from __future__ import annotations

from decimal import Decimal

from amongus_m6.domain.enums import ScoringEventType
from amongus_m6.domain.scoring.crewmate import (
    CrewmateRoundInput,
    _make_item,
    _validate_round_inputs,
    score_organic_bug_fixes,
    score_sabotage_fixes,
)
from amongus_m6.domain.scoring.scoring_rules import (
    ALL_VISIBLE_GREEN_BONUS,
    GHOST_FIX_MULTIPLIER,
    LINT_CLEAN_BONUS,
    ScoreLineItem,
    ScoringPolicy,
    ScoringRuleError,
)


def calculate_ghost_round_items(
    data: CrewmateRoundInput,
    *,
    policy: ScoringPolicy | None = None,
) -> list[ScoreLineItem]:
    """Compute deterministic round line items for an ejected Ghost team.

    Ghosts earn 50% of normal Crewmate fix points (organic, sabotage, and Double Time
    on marked fix tests) and never earn Crewmate round survival points (+5).
    Whether Ghosts receive first-three or visible/lint bonuses is explicitly governed
    by `ScoringPolicy` (default False to match the literal spec wording).
    """
    cfg = policy or ScoringPolicy()
    _validate_round_inputs(
        round_number=data.round_number,
        is_double_time_active=data.is_double_time_active,
        visible_tests_total=data.visible_tests_total,
        visible_tests_passed=data.visible_tests_passed,
        new_lint_warnings=data.new_lint_warnings,
    )
    if data.survived_round:
        raise ScoringRuleError("Ghost team cannot earn round survival bonus (already ejected)")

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
            multiplier=GHOST_FIX_MULTIPLIER,
            label="Ghost",
        )
    )
    first_three_mult = GHOST_FIX_MULTIPLIER if cfg.ghost_halves_first_three_bonus else Decimal("0")
    items.extend(
        score_sabotage_fixes(
            event_id=data.event_id,
            round_id=data.round_id,
            round_number=data.round_number,
            team_id=data.team_id,
            sabotage_claims=data.sabotage_claims,
            is_double_time_active=data.is_double_time_active,
            fix_multiplier=GHOST_FIX_MULTIPLIER,
            first_three_multiplier=first_three_mult,
            label="Ghost",
        )
    )

    if cfg.ghost_earns_visible_and_lint_bonuses:
        if data.visible_tests_total > 0 and data.visible_tests_passed == data.visible_tests_total:
            items.append(
                _make_item(
                    event_id=data.event_id,
                    round_id=data.round_id,
                    team_id=data.team_id,
                    event_type=ScoringEventType.ALL_VISIBLE_GREEN,
                    points_delta=ALL_VISIBLE_GREEN_BONUS,
                    reason=f"Ghost all visible tests green ({data.visible_tests_passed})",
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
                    reason="Ghost lint clean with zero new warnings",
                    reference_key=f"lint_clean:{data.round_id}",
                    reference_id=data.round_id,
                )
            )

    return items
