"""Unit tests for Crewmate scoring rules and boundary conditions (Module 2)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from amongus_m6.domain.contracts import BugMetadata
from amongus_m6.domain.enums import BugKind, OrbitMartModule, ScoringEventType
from amongus_m6.domain.scoring import (
    CrewmateRoundInput,
    MissingBugMetadataError,
    SabotageFixClaim,
    ScoringRuleError,
    calculate_crewmate_round_items,
    score_organic_bug_fixes,
)

pytestmark = pytest.mark.unit

_SHA = "a" * 64


def _bug(
    bug_id: str,
    test_id: str,
    *,
    severity: int = 1,
    bug_kind: BugKind = BugKind.ORGANIC,
    double_time: bool = False,
) -> BugMetadata:
    return BugMetadata(
        bug_id=bug_id,
        round_id="round-1",
        module_id=OrbitMartModule.BILLING,
        bug_kind=bug_kind,
        severity=severity,
        hidden_test_ids=(test_id,) if bug_kind != BugKind.RED_HERRING else (),
        is_double_time_marked=double_time,
        title=f"Bug {bug_id}",
        manifest_sha256=_SHA,
    )


def _sum(items: list[object]) -> Decimal:
    total = Decimal("0.00")
    for item in items:
        total += item.points_delta  # type: ignore[attr-defined]
    return total


@pytest.mark.parametrize(("severity", "expected"), [(1, "10.00"), (2, "20.00"), (3, "30.00")])
def test_organic_bug_fix_severity_multiplier(severity: int, expected: str) -> None:
    test_id = "tests/hidden/test_billing.py::test_calc"
    meta = {test_id: _bug(f"bug-s{severity}", test_id, severity=severity)}
    items = score_organic_bug_fixes(
        event_id="evt-2026",
        round_id="round-1",
        round_number=1,
        team_id="team-01",
        passed_organic_test_ids=(test_id,),
        bug_metadata_by_test_id=meta,
        is_double_time_active=False,
    )
    assert len(items) == 1
    assert items[0].event_type == ScoringEventType.ORGANIC_BUG_FIX
    assert items[0].points_delta == Decimal(expected)


def test_never_infers_severity_from_test_name() -> None:
    # Even if test name screams "sev3_critical", missing metadata MUST raise.
    with pytest.raises(MissingBugMetadataError, match="never inferred"):
        score_organic_bug_fixes(
            event_id="evt-2026",
            round_id="round-1",
            round_number=1,
            team_id="team-01",
            passed_organic_test_ids=("tests/hidden/test_sev3_critical_bug.py::test_x",),
            bug_metadata_by_test_id={},
            is_double_time_active=False,
        )


def test_organic_rejects_non_organic_bug_kind() -> None:
    test_id = "tests/hidden/test_sab.py::test_s1"
    meta = {test_id: _bug("bug-sab", test_id, severity=2, bug_kind=BugKind.SABOTAGE)}
    with pytest.raises(ScoringRuleError, match="expected 'organic'"):
        score_organic_bug_fixes(
            event_id="evt-2026",
            round_id="round-1",
            round_number=1,
            team_id="team-01",
            passed_organic_test_ids=(test_id,),
            bug_metadata_by_test_id=meta,
            is_double_time_active=False,
        )


@pytest.mark.parametrize(
    ("rank", "passed", "red_herring", "expected"),
    [
        (1, True, False, "20.00"),  # 15 + 5
        (3, True, False, "20.00"),  # boundary: rank 3 earns +5
        (4, True, False, "15.00"),  # boundary: rank 4 gets NO +5
        (None, True, False, "15.00"),  # no speed rank -> +15 only
        (1, False, False, "0.00"),  # failed fix earns 0
        (1, True, True, "0.00"),  # red herring never awards sabotage fix points
    ],
)
def test_sabotage_fix_and_first_three_boundaries(
    rank: int | None,
    passed: bool,
    red_herring: bool,
    expected: str,
) -> None:
    items = calculate_crewmate_round_items(
        CrewmateRoundInput(
            event_id="evt-2026",
            round_id="round-2",
            round_number=2,
            team_id="team-01",
            passed_organic_test_ids=(),
            bug_metadata_by_test_id={},
            sabotage_claims=(
                SabotageFixClaim(
                    sabotage_id="sab-01",
                    passed=passed,
                    is_red_herring=red_herring,
                    fixer_rank_in_zone=rank,
                ),
            ),
        )
    )
    assert _sum(items) == Decimal(expected)


def test_sabotage_duplicate_and_invalid_rank_guards() -> None:
    claim = SabotageFixClaim(sabotage_id="sab-01", passed=True, fixer_rank_in_zone=1)
    deduped = calculate_crewmate_round_items(
        CrewmateRoundInput(
            event_id="evt-2026",
            round_id="round-2",
            round_number=2,
            team_id="team-01",
            passed_organic_test_ids=(),
            bug_metadata_by_test_id={},
            sabotage_claims=(claim, claim),
        )
    )
    assert _sum(deduped) == Decimal("20.00")

    with pytest.raises(ScoringRuleError, match="Conflicting duplicate"):
        calculate_crewmate_round_items(
            CrewmateRoundInput(
                event_id="evt-2026",
                round_id="round-2",
                round_number=2,
                team_id="team-01",
                passed_organic_test_ids=(),
                bug_metadata_by_test_id={},
                sabotage_claims=(
                    claim,
                    SabotageFixClaim(sabotage_id="sab-01", passed=True, fixer_rank_in_zone=4),
                ),
            )
        )

    with pytest.raises(ScoringRuleError, match=">= 1"):
        calculate_crewmate_round_items(
            CrewmateRoundInput(
                event_id="evt-2026",
                round_id="round-2",
                round_number=2,
                team_id="team-01",
                passed_organic_test_ids=(),
                bug_metadata_by_test_id={},
                sabotage_claims=(
                    SabotageFixClaim(sabotage_id="sab-01", passed=True, fixer_rank_in_zone=0),
                ),
            )
        )


def test_visible_green_lint_clean_and_survival_bonuses() -> None:
    # Full bonuses: visible (+5) + lint (+5) + survival (+5) = 15
    full = calculate_crewmate_round_items(
        CrewmateRoundInput(
            event_id="evt-2026",
            round_id="round-1",
            round_number=1,
            team_id="team-01",
            passed_organic_test_ids=(),
            bug_metadata_by_test_id={},
            visible_tests_total=15,
            visible_tests_passed=15,
            lint_ran=True,
            new_lint_warnings=0,
            survived_round=True,
        )
    )
    assert _sum(full) == Decimal("15.00")

    # Zero visible tests must NOT vacuously earn +5; 1 warning or lint not run earns 0.
    zero_cases = calculate_crewmate_round_items(
        CrewmateRoundInput(
            event_id="evt-2026",
            round_id="round-1",
            round_number=1,
            team_id="team-01",
            passed_organic_test_ids=(),
            bug_metadata_by_test_id={},
            visible_tests_total=0,
            visible_tests_passed=0,
            lint_ran=True,
            new_lint_warnings=1,
            survived_round=False,
        )
    )
    assert _sum(zero_cases) == Decimal("0.00")

    # Partial visible (14/15) + lint didn't run -> 0
    partial = calculate_crewmate_round_items(
        CrewmateRoundInput(
            event_id="evt-2026",
            round_id="round-1",
            round_number=1,
            team_id="team-01",
            passed_organic_test_ids=(),
            bug_metadata_by_test_id={},
            visible_tests_total=15,
            visible_tests_passed=14,
            lint_ran=False,
            new_lint_warnings=0,
            survived_round=False,
        )
    )
    assert _sum(partial) == Decimal("0.00")


def test_double_time_applies_only_to_marked_test_in_round_5() -> None:
    t_marked = "tests/hidden/test_r5.py::test_marked"
    t_normal = "tests/hidden/test_r5.py::test_normal"
    meta = {
        t_marked: _bug("bug-dt", t_marked, severity=2, double_time=True),
        t_normal: _bug("bug-n", t_normal, severity=2, double_time=False),
    }

    # Round 5 Double Time active: marked = 20 + 20 DT = 40; normal = 20; total = 60
    r5 = calculate_crewmate_round_items(
        CrewmateRoundInput(
            event_id="evt-2026",
            round_id="round-5",
            round_number=5,
            team_id="team-01",
            passed_organic_test_ids=(t_marked, t_normal),
            bug_metadata_by_test_id=meta,
            is_double_time_active=True,
        )
    )
    assert _sum(r5) == Decimal("60.00")

    # Double Time inactive in round 5: marked = 20; normal = 20; total = 40
    r5_off = calculate_crewmate_round_items(
        CrewmateRoundInput(
            event_id="evt-2026",
            round_id="round-5",
            round_number=5,
            team_id="team-01",
            passed_organic_test_ids=(t_marked, t_normal),
            bug_metadata_by_test_id=meta,
            is_double_time_active=False,
        )
    )
    assert _sum(r5_off) == Decimal("40.00")

    # Double Time active before round 5 MUST fail
    with pytest.raises(ScoringRuleError, match="round 5"):
        calculate_crewmate_round_items(
            CrewmateRoundInput(
                event_id="evt-2026",
                round_id="round-4",
                round_number=4,
                team_id="team-01",
                passed_organic_test_ids=(t_marked,),
                bug_metadata_by_test_id=meta,
                is_double_time_active=True,
            )
        )
