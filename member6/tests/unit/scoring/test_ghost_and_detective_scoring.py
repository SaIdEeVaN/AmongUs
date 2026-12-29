"""Unit tests for Ghost (50%) and Detective (= Crewmate) scoring rules."""

from __future__ import annotations

from decimal import Decimal

import pytest

from amongus_m6.domain.contracts import BugMetadata
from amongus_m6.domain.enums import BugKind, OrbitMartModule
from amongus_m6.domain.scoring import (
    CrewmateRoundInput,
    SabotageFixClaim,
    ScoringPolicy,
    ScoringRuleError,
    calculate_crewmate_round_items,
    calculate_detective_round_items,
    calculate_ghost_round_items,
)

pytestmark = pytest.mark.unit

_SHA = "b" * 64


def _base_input(*, survived: bool, round_number: int = 5, dt: bool = True) -> CrewmateRoundInput:
    t1 = "tests/hidden/test_inv.py::test_1"
    meta = {
        t1: BugMetadata(
            bug_id="bug-1",
            round_id=f"round-{round_number}",
            module_id=OrbitMartModule.INVENTORY,
            bug_kind=BugKind.ORGANIC,
            severity=3,
            hidden_test_ids=(t1,),
            is_double_time_marked=True,
            title="Inventory overflow",
            manifest_sha256=_SHA,
        )
    }
    return CrewmateRoundInput(
        event_id="evt-2026",
        round_id=f"round-{round_number}",
        round_number=round_number,
        team_id="team-03",
        passed_organic_test_ids=(t1,),
        bug_metadata_by_test_id=meta,
        sabotage_claims=(SabotageFixClaim(sabotage_id="sab-1", passed=True, fixer_rank_in_zone=1),),
        visible_tests_total=10,
        visible_tests_passed=10,
        lint_ran=True,
        new_lint_warnings=0,
        survived_round=survived,
        is_double_time_active=dt,
    )


def _sum(items: list[object]) -> Decimal:
    total = Decimal("0.00")
    for item in items:
        total += item.points_delta  # type: ignore[attr-defined]
    return total


def test_detective_scores_identically_to_crewmate() -> None:
    data = _base_input(survived=True)
    crew = calculate_crewmate_round_items(data)
    det = calculate_detective_round_items(data)
    assert _sum(det) == _sum(crew) == Decimal("95.00")
    # 30 org + 30 DT + 15 sab + 5 first3 + 5 visible + 5 lint + 5 survive = 95
    assert [i.points_delta for i in det] == [i.points_delta for i in crew]


def test_ghost_scores_exact_50_percent_on_fix_points() -> None:
    data = _base_input(survived=False)
    items = calculate_ghost_round_items(data)
    # Default literal policy: 50% of 30 org (15.00) + 50% of 30 DT (15.00) + 50% of 15 sab (7.50)
    assert _sum(items) == Decimal("37.50")


def test_ghost_policy_toggles_for_ambiguous_bonuses() -> None:
    data = _base_input(survived=False, round_number=3, dt=False)
    policy = ScoringPolicy(
        ghost_halves_first_three_bonus=True,
        ghost_earns_visible_and_lint_bonuses=True,
    )
    items = calculate_ghost_round_items(data, policy=policy)
    # 15.00 org + 7.50 sab + 2.50 first3 + 5.00 visible + 5.00 lint = 35.00
    assert _sum(items) == Decimal("35.00")


def test_ghost_cannot_earn_survival_bonus() -> None:
    with pytest.raises(ScoringRuleError, match="already ejected"):
        calculate_ghost_round_items(_base_input(survived=True))
