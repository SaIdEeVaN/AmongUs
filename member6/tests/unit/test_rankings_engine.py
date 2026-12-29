"""Unit tests for leaderboard aggregation, Crewmate/Impostor tie-breaks, and pagination."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from amongus_m6.domain.contracts import ScoreTransaction, Team
from amongus_m6.domain.enums import (
    LedgerSourceSystem,
    ScoringEventType,
    SkillTier,
    TeamRole,
    TeamStatus,
    TieBreakStatus,
)
from amongus_m6.domain.rankings import (
    JudgeTieBreakRuling,
    TeamTieBreakMetrics,
    aggregate_team_scores,
    build_zone_leaderboard,
    paginate_items,
    rank_teams,
)

pytestmark = pytest.mark.unit

_T0 = datetime(2026, 12, 28, 12, 0, 0, tzinfo=UTC)


def _team(tid: str, zone: str, role: TeamRole = TeamRole.CREWMATE, hints: int = 0) -> Team:
    return Team(
        team_id=tid,
        event_id="evt-2026",
        zone_id=zone,
        team_code=tid.upper(),
        team_name=f"Name {tid}",
        skill_tier=SkillTier.INTERMEDIATE,
        role=role,
        status=TeamStatus.ACTIVE,
        hint_tokens_used=hints,
        registered_at_utc=_T0,
    )


def _tx(tx_id: str, team_id: str, round_id: str, pts: str) -> ScoreTransaction:
    return ScoreTransaction(
        transaction_id=tx_id,
        event_id="evt-2026",
        round_id=round_id,
        team_id=team_id,
        event_type=ScoringEventType.MANUAL_ADJUSTMENT,
        source_system=LedgerSourceSystem.MEMBER_6_SCORING,
        points_delta=Decimal(pts),
        reason="Test leaderboard transaction",
        actor_id="tester",
        idempotency_key=f"idem-{tx_id}",
        created_at_utc=_T0,
    )


def test_aggregate_team_scores_deduplicates_and_tracks_rounds() -> None:
    t1 = _tx("tx-001", "team-a", "round-1", "10.50")
    t2 = _tx("tx-002", "team-a", "round-2", "19.50")
    totals, by_round = aggregate_team_scores([t1, t1, t2])  # duplicate t1 ignored
    assert totals == {"team-a": Decimal("30.00")}
    assert by_round == {"team-a": {"round-1": Decimal("10.50"), "round-2": Decimal("19.50")}}


def test_crewmate_tie_break_order_and_unresolved_judge_flag() -> None:
    teams = [
        _team("c-hints", "zone-1", TeamRole.CREWMATE, hints=2),
        _team("c-late", "zone-1", TeamRole.CREWMATE, hints=1),
        _team("c-early", "zone-1", TeamRole.DETECTIVE, hints=1),  # Detective breaks ties as Crew!
        _team("c-lowr5", "zone-1", TeamRole.CREWMATE, hints=0),
        _team("c-no-ts", "zone-1", TeamRole.CREWMATE, hints=1),
    ]
    txs = [_tx(f"tx-{t.team_id}", t.team_id, "round-5", "100.00") for t in teams]
    metrics = {
        "c-lowr5": TeamTieBreakMetrics(round_5_hidden_tests_passed=4, hint_tokens_used=0),
        "c-hints": TeamTieBreakMetrics(
            round_5_hidden_tests_passed=6, hint_tokens_used=2, final_submission_at_utc=_T0
        ),
        "c-late": TeamTieBreakMetrics(
            round_5_hidden_tests_passed=6,
            hint_tokens_used=1,
            final_submission_at_utc=_T0 + timedelta(seconds=30),
        ),
        "c-early": TeamTieBreakMetrics(
            round_5_hidden_tests_passed=6,
            hint_tokens_used=1,
            final_submission_at_utc=_T0 + timedelta(seconds=10),
        ),
        "c-no-ts": TeamTieBreakMetrics(
            round_5_hidden_tests_passed=6, hint_tokens_used=1, final_submission_at_utc=None
        ),
    }
    ranked = rank_teams(teams=teams, transactions=txs, metrics_by_team=metrics)
    assert [r.team_id for r in ranked] == ["c-early", "c-late", "c-no-ts", "c-hints", "c-lowr5"]
    assert [r.rank for r in ranked] == [1, 2, 3, 4, 5]
    assert all(r.tie_break_status == TieBreakStatus.RESOLVED for r in ranked)

    # Identical metrics -> equal competition rank (1, 1, 3) & PENDING_JUDGE
    t_dup = [_team("x1", "zone-1"), _team("x2", "zone-1"), _team("x3", "zone-1")]
    tx_dup = [
        _tx("tx-x1", "x1", "round-5", "50.00"),
        _tx("tx-x2", "x2", "round-5", "50.00"),
        _tx("tx-x3", "x3", "round-5", "40.00"),
    ]
    tied = rank_teams(teams=t_dup, transactions=tx_dup)
    assert [(r.team_id, r.rank, r.tie_break_status) for r in tied] == [
        ("x1", 1, TieBreakStatus.PENDING_JUDGE),
        ("x2", 1, TieBreakStatus.PENDING_JUDGE),
        ("x3", 3, TieBreakStatus.RESOLVED),
    ]

    # Judge ruling breaks the unresolved tie cleanly.
    resolved = rank_teams(
        teams=t_dup,
        transactions=tx_dup,
        judge_rulings=(
            JudgeTieBreakRuling(
                ordered_team_ids=("x2", "x1"),
                reason="Judges selected x2 based on cleaner patch quality",
            ),
        ),
    )
    assert [(r.team_id, r.rank, r.tie_break_status) for r in resolved] == [
        ("x2", 1, TieBreakStatus.JUDGE_RESOLVED),
        ("x1", 2, TieBreakStatus.JUDGE_RESOLVED),
        ("x3", 3, TieBreakStatus.RESOLVED),
    ]


def test_impostor_tie_break_and_cross_role_pending_judge() -> None:
    imps = [
        _team("i-share-low", "zone-1", TeamRole.IMPOSTOR),
        _team("i-share-hi", "zone-1", TeamRole.IMPOSTOR),
        _team("i-fewer-rnd", "zone-1", TeamRole.IMPOSTOR),
    ]
    txs = [_tx(f"tx-{t.team_id}", t.team_id, "round-5", "80.00") for t in imps]
    metrics = {
        "i-share-low": TeamTieBreakMetrics(rounds_survived=5, total_survival_share=Decimal("1.80")),
        "i-share-hi": TeamTieBreakMetrics(rounds_survived=5, total_survival_share=Decimal("2.40")),
        "i-fewer-rnd": TeamTieBreakMetrics(rounds_survived=4, total_survival_share=Decimal("3.00")),
    }
    ranked = rank_teams(teams=imps, transactions=txs, metrics_by_team=metrics)
    assert [r.team_id for r in ranked] == ["i-share-hi", "i-share-low", "i-fewer-rnd"]

    # Cross-role tie on total_points must NOT invent a winner -> PENDING_JUDGE.
    cross = [
        _team("crew-1", "zone-1", TeamRole.CREWMATE),
        _team("imp-1", "zone-1", TeamRole.IMPOSTOR),
    ]
    cross_tx = [
        _tx("tx-c1", "crew-1", "round-5", "75.00"),
        _tx("tx-i1", "imp-1", "round-5", "75.00"),
    ]
    res = rank_teams(teams=cross, transactions=cross_tx)
    assert all(r.rank == 1 and r.tie_break_status == TieBreakStatus.PENDING_JUDGE for r in res)


def test_zone_leaderboard_duplicate_team_guard_and_pagination() -> None:
    z1a = _team("t1", "zone-1")
    z1b = _team("t2", "zone-1")
    z2a = _team("t3", "zone-2")
    txs = [
        _tx("tx-1", "t1", "round-1", "40.00"),
        _tx("tx-2", "t2", "round-1", "20.00"),
        _tx("tx-3", "t3", "round-1", "50.00"),
    ]
    # Duplicate roster entry z1a ignored!
    zones_sum = build_zone_leaderboard(
        teams=[z1a, z1a, z1b, z2a], transactions=txs, aggregation_method="sum"
    )
    assert [(z.zone_id, z.team_count, z.aggregate_points) for z in zones_sum] == [
        ("zone-1", 2, Decimal("60.00")),
        ("zone-2", 1, Decimal("50.00")),
    ]
    zones_avg = build_zone_leaderboard(
        teams=[z1a, z1b, z2a], transactions=txs, aggregation_method="average"
    )
    assert [(z.zone_id, z.aggregate_points) for z in zones_avg] == [
        ("zone-2", Decimal("50.00")),
        ("zone-1", Decimal("30.00")),
    ]

    page1, meta1 = paginate_items([1, 2, 3, 4, 5], page=1, page_size=2)
    assert page1 == (1, 2) and meta1.total == 5 and meta1.has_next is True
    page3, meta3 = paginate_items([1, 2, 3, 4, 5], page=3, page_size=2)
    assert page3 == (5,) and meta3.has_next is False
