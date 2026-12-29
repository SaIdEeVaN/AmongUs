"""Unit tests for pure voting tally, exact integer one-third threshold, and voting bonuses."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from amongus_m6.domain.contracts import Ballot, SabotageEvent
from amongus_m6.domain.enums import (
    DropWindow,
    EjectionOutcome,
    OrbitMartModule,
    SabotageChangeType,
    SabotageTier,
    ScoringEventType,
    TeamRole,
)
from amongus_m6.domain.voting import (
    calculate_voting_bonuses,
    is_voting_window_open,
    meets_one_third_floor,
    tally_ballots,
)

pytestmark = pytest.mark.unit

_T0 = datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC)


def _ballot(
    idx: int,
    voter: str,
    suspect: str | None = None,
    *,
    is_skip: bool = False,
    module_id: OrbitMartModule | None = None,
    window: DropWindow | None = None,
) -> Ballot:
    return Ballot(
        ballot_id=f"bal-{idx:02d}",
        event_id="evt-2026",
        round_id="round-2",
        zone_id="zone-1",
        voter_team_id=voter,
        suspect_team_id=suspect,
        is_skip=is_skip,
        module_id=module_id,
        drop_window=window,
        idempotency_key=f"idem-bal-{idx:02d}",
        cast_at_utc=_T0,
    )


def test_voting_window_boundaries() -> None:
    start = _T0 + timedelta(minutes=27, seconds=30)
    end = _T0 + timedelta(minutes=29)
    assert (
        is_voting_window_open(
            now_utc=start - timedelta(seconds=1), voting_open_at_utc=start, voting_close_at_utc=end
        )
        is False
    )
    assert (
        is_voting_window_open(now_utc=start, voting_open_at_utc=start, voting_close_at_utc=end)
        is True
    )
    assert (
        is_voting_window_open(
            now_utc=end - timedelta(seconds=1), voting_open_at_utc=start, voting_close_at_utc=end
        )
        is True
    )
    assert (
        is_voting_window_open(now_utc=end, voting_open_at_utc=start, voting_close_at_utc=end)
        is False
    )


@pytest.mark.parametrize(
    ("votes", "total", "expected"),
    [
        (0, 0, False),
        (1, 1, True),
        (3, 9, True),  # exact 1/3
        (3, 10, False),  # 3*3=9 < 10
        (4, 10, True),  # 4*3=12 >= 10
        (2, 7, False),  # 6 < 7
        (3, 7, True),  # 9 >= 7
    ],
)
def test_exact_one_third_floor(votes: int, total: int, expected: bool) -> None:
    assert meets_one_third_floor(votes_for_candidate=votes, total_valid_votes=total) is expected


def test_tally_outcomes_valid_below_threshold_tie_and_skip() -> None:
    # 1) Valid ejection (4/10 >= 1/3)
    valid_ballots = [
        *[_ballot(i, f"t-{i:02d}", "imp-1") for i in range(4)],
        *[_ballot(i + 4, f"t-{i + 4:02d}", "crew-2") for i in range(2)],
        *[_ballot(i + 6, f"t-{i + 6:02d}", "crew-3") for i in range(2)],
        *[_ballot(i + 8, f"t-{i + 8:02d}", is_skip=True) for i in range(2)],
    ]
    res_valid = tally_ballots(
        event_id="evt-2026",
        round_id="round-2",
        zone_id="zone-1",
        ballots=valid_ballots,
        tallied_at_utc=_T0,
    )
    assert res_valid.outcome == EjectionOutcome.CANDIDATE_SELECTED
    assert res_valid.selected_team_id == "imp-1"
    assert res_valid.one_third_threshold_met is True

    # 2) Below threshold (3/10 < 1/3, distributed: imp-1:3, c2:2, c3:2, c4:2, skip:1)
    below = [
        *[_ballot(i, f"t-{i:02d}", "imp-1") for i in range(3)],
        _ballot(3, "t-03", "crew-2"),
        _ballot(4, "t-04", "crew-2"),
        _ballot(5, "t-05", "crew-3"),
        _ballot(6, "t-06", "crew-3"),
        _ballot(7, "t-07", "crew-4"),
        _ballot(8, "t-08", "crew-4"),
        _ballot(9, "t-09", is_skip=True),
    ]
    res_below = tally_ballots(
        event_id="evt-2026", round_id="round-2", zone_id="zone-1", ballots=below, tallied_at_utc=_T0
    )
    assert res_below.outcome == EjectionOutcome.NO_QUORUM
    assert res_below.selected_team_id is None
    assert res_below.one_third_threshold_met is False

    # 3) Tie between suspects
    tie = [
        _ballot(1, "t-01", "imp-1"),
        _ballot(2, "t-02", "imp-1"),
        _ballot(3, "t-03", "crew-2"),
        _ballot(4, "t-04", "crew-2"),
    ]
    res_tie = tally_ballots(
        event_id="evt-2026", round_id="round-2", zone_id="zone-1", ballots=tie, tallied_at_utc=_T0
    )
    assert res_tie.outcome == EjectionOutcome.TIE
    assert res_tie.selected_team_id is None

    # 4) Tie between Skip and suspect -> TIE (cannot eject)
    skip_tie = [_ballot(1, "t-01", "imp-1"), _ballot(2, "t-02", is_skip=True)]
    res_skip_tie = tally_ballots(
        event_id="evt-2026",
        round_id="round-2",
        zone_id="zone-1",
        ballots=skip_tie,
        tallied_at_utc=_T0,
    )
    assert res_skip_tie.outcome == EjectionOutcome.TIE
    assert res_skip_tie.selected_team_id is None

    # 5) Skip majority -> SKIP_LED (cannot eject)
    skip_win = [
        _ballot(1, "t-01", is_skip=True),
        _ballot(2, "t-02", is_skip=True),
        _ballot(3, "t-03", "imp-1"),
    ]
    res_skip = tally_ballots(
        event_id="evt-2026",
        round_id="round-2",
        zone_id="zone-1",
        ballots=skip_win,
        tallied_at_utc=_T0,
    )
    assert res_skip.outcome == EjectionOutcome.SKIP_LED
    assert res_skip.selected_team_id is None

    # 6) Zero ballots -> NO_QUORUM
    res_empty = tally_ballots(
        event_id="evt-2026", round_id="round-2", zone_id="zone-1", ballots=(), tallied_at_utc=_T0
    )
    assert res_empty.outcome == EjectionOutcome.NO_QUORUM


def test_voting_bonuses_and_red_herring_exclusion() -> None:
    sab_real = SabotageEvent(
        sabotage_id="sab-real",
        event_id="evt-2026",
        round_id="round-2",
        zone_id="zone-1",
        impostor_team_id="imp-1",
        module_id=OrbitMartModule.BILLING,
        drop_window=DropWindow.W_09_00,
        tier=SabotageTier.MAJOR,
        change_type=SabotageChangeType.OFF_BY_ONE,
        heat=2,
        hidden_test_ids=("test_s1",),
        dropped_at_utc=_T0,
    )
    sab_rh = SabotageEvent(
        sabotage_id="sab-rh",
        event_id="evt-2026",
        round_id="round-2",
        zone_id="zone-1",
        impostor_team_id="imp-1",
        module_id=OrbitMartModule.REPORTS,
        drop_window=DropWindow.W_14_00,
        tier=SabotageTier.MINOR,
        change_type=SabotageChangeType.RED_HERRING,
        heat=0,
        is_red_herring=True,
        dropped_at_utc=_T0,
    )
    ballots = [
        # Correct Impostor + real module + real window -> +20 + +5 = 25
        _ballot(1, "c-1", "imp-1", module_id=OrbitMartModule.BILLING, window=DropWindow.W_09_00),
        # Correct Impostor + Red Herring module/window -> +20 only (NO +5 evidence bonus!)
        _ballot(2, "c-2", "imp-1", module_id=OrbitMartModule.REPORTS, window=DropWindow.W_14_00),
        # Wrong suspect + matching module/window -> 0
        _ballot(3, "c-3", "c-9", module_id=OrbitMartModule.BILLING, window=DropWindow.W_09_00),
        # Skip -> 0
        _ballot(4, "c-4", is_skip=True),
    ]
    txs = calculate_voting_bonuses(
        event_id="evt-2026",
        round_id="round-2",
        ballots=ballots,
        team_roles={"imp-1": TeamRole.IMPOSTOR, "c-9": TeamRole.CREWMATE},
        round_sabotages=(sab_real, sab_rh),
        ejected_team_id=None,
        created_at_utc=_T0,
    )
    by_team: dict[str, Decimal] = {}
    for tx in txs:
        by_team[tx.team_id] = by_team.get(tx.team_id, Decimal("0.00")) + tx.points_delta
    assert by_team == {"c-1": Decimal("25.00"), "c-2": Decimal("20.00")}
    assert any(tx.event_type == ScoringEventType.VOTE_EVIDENCE_BONUS for tx in txs)
