"""Unit tests for Impostor scoring rules and boundary conditions (Module 3)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from amongus_m6.domain.contracts import BugMetadata
from amongus_m6.domain.enums import BugKind, OrbitMartModule, SabotageTier, ScoringEventType
from amongus_m6.domain.scoring import (
    ImpostorRoundInput,
    ImpostorSabotageOutcome,
    ScoringRuleError,
    calculate_impostor_round_items,
    calculate_survival_share,
    sabotage_base_points,
)

pytestmark = pytest.mark.unit

_SHA = "c" * 64


def _sum(items: list[object]) -> Decimal:
    total = Decimal("0.00")
    for item in items:
        total += item.points_delta  # type: ignore[attr-defined]
    return total


@pytest.mark.parametrize(
    ("tier", "red_herring", "expected"),
    [
        (SabotageTier.MINOR, False, "10.00"),
        (SabotageTier.MAJOR, False, "20.00"),
        (SabotageTier.CRITICAL, False, "35.00"),
        (SabotageTier.MINOR, True, "0.00"),
    ],
)
def test_sabotage_tier_base_points(tier: SabotageTier, red_herring: bool, expected: str) -> None:
    assert sabotage_base_points(tier, is_red_herring=red_herring) == Decimal(expected)


@pytest.mark.parametrize(
    ("failing", "total", "raw", "effective"),
    [
        (0, 10, "0.000000", "0.300000"),  # floored to 0.3
        (2, 10, "0.200000", "0.300000"),  # floored to 0.3
        (3, 10, "0.300000", "0.300000"),  # exact floor boundary
        (5, 10, "0.500000", "0.500000"),
        (10, 10, "1.000000", "1.000000"),
        (0, 0, "0.000000", "0.300000"),  # zero-denominator floor guard
    ],
)
def test_survival_share_and_floor(
    failing: int,
    total: int,
    raw: str,
    effective: str,
) -> None:
    res = calculate_survival_share(failing_crewmate_teams=failing, total_crewmate_teams=total)
    assert res.raw_share == Decimal(raw)
    assert res.effective_share == Decimal(effective)


def test_survival_share_invalid_inputs() -> None:
    with pytest.raises(ScoringRuleError, match="non-negative"):
        calculate_survival_share(failing_crewmate_teams=-1, total_crewmate_teams=5)
    with pytest.raises(ScoringRuleError, match="cannot exceed"):
        calculate_survival_share(failing_crewmate_teams=6, total_crewmate_teams=5)
    with pytest.raises(ScoringRuleError, match="cannot be zero"):
        calculate_survival_share(
            failing_crewmate_teams=0,
            total_crewmate_teams=0,
            allow_zero_denominator_floor=False,
        )


def test_impostor_sabotage_cascade_rounding_invariant() -> None:
    # Critical (35) x (1/3) x 1.5 = 17.50 exactly (base 11.67 + cascade 5.83 = 17.50).
    items = calculate_impostor_round_items(
        ImpostorRoundInput(
            event_id="evt-2026",
            round_id="round-4",
            round_number=4,
            team_id="team-09",
            sabotage_outcomes=(
                ImpostorSabotageOutcome(
                    sabotage_id="sab-c1",
                    tier=SabotageTier.CRITICAL,
                    failing_crewmate_teams=1,
                    total_crewmate_teams=3,
                    is_cascade=True,
                ),
                ImpostorSabotageOutcome(
                    sabotage_id="sab-rh",
                    tier=SabotageTier.MINOR,
                    failing_crewmate_teams=0,
                    total_crewmate_teams=3,
                    is_red_herring=True,
                ),
            ),
        )
    )
    assert len(items) == 2
    base_item = next(i for i in items if i.event_type == ScoringEventType.IMPOSTOR_SABOTAGE)
    casc_item = next(i for i in items if i.event_type == ScoringEventType.IMPOSTOR_CASCADE_BONUS)
    assert base_item.points_delta == Decimal("11.67")
    assert casc_item.points_delta == Decimal("5.83")
    assert base_item.points_delta + casc_item.points_delta == Decimal("17.50")


def test_impostor_minimum_floor_survival_ejection_and_50pct_organic() -> None:
    t1 = "tests/hidden/test_ship.py::test_a"
    meta = {
        t1: BugMetadata(
            bug_id="bug-o1",
            round_id="round-2",
            module_id=OrbitMartModule.SHIPPING,
            bug_kind=BugKind.ORGANIC,
            severity=3,
            hidden_test_ids=(t1,),
            title="Shipping rounding bug",
            manifest_sha256=_SHA,
        )
    }
    items = calculate_impostor_round_items(
        ImpostorRoundInput(
            event_id="evt-2026",
            round_id="round-2",
            round_number=2,
            team_id="team-09",
            sabotage_outcomes=(
                ImpostorSabotageOutcome(
                    sabotage_id="sab-m1",
                    tier=SabotageTier.MAJOR,
                    failing_crewmate_teams=0,  # floored at 0.3 -> 20 * 0.3 = 6.00
                    total_crewmate_teams=10,
                ),
            ),
            survived_round=True,  # +20.00
            ejected_crewmate_count=2,  # +30.00 (2 * 15)
            passed_organic_test_ids=(t1,),  # 50% of 30 = 15.00
            bug_metadata_by_test_id=meta,
        )
    )
    assert _sum(items) == Decimal("71.00")

    with pytest.raises(ScoringRuleError, match="non-negative"):
        calculate_impostor_round_items(
            ImpostorRoundInput(
                event_id="evt-2026",
                round_id="round-2",
                round_number=2,
                team_id="team-09",
                ejected_crewmate_count=-1,
            )
        )

    with pytest.raises(ScoringRuleError, match="Conflicting duplicate"):
        calculate_impostor_round_items(
            ImpostorRoundInput(
                event_id="evt-2026",
                round_id="round-2",
                round_number=2,
                team_id="team-09",
                sabotage_outcomes=(
                    ImpostorSabotageOutcome("sab-x", SabotageTier.MINOR, 1, 5),
                    ImpostorSabotageOutcome("sab-x", SabotageTier.MAJOR, 1, 5),
                ),
            )
        )
