"""Unit tests for the pure post-round-5 prize, certificate, and CSV export engine."""

from __future__ import annotations

import ast
import csv
import io
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from amongus_m6.domain.contracts import ScoreTransaction, Team
from amongus_m6.domain.enums import (
    CertificateKind,
    LedgerSourceSystem,
    PrizeBracket,
    ScoringEventType,
    SkillTier,
    TeamRole,
    TeamStatus,
    TieBreakStatus,
)
from amongus_m6.domain.prizes import (
    PrizePolicy,
    calculate_surviving_impostor_share,
    determine_prize_bracket,
    evaluate_prizes,
    generate_certificate_list,
    render_certificates_csv,
    render_prizes_csv,
    sanitize_csv_cell,
)
from amongus_m6.domain.rankings import JudgeTieBreakRuling, TeamTieBreakMetrics

pytestmark = pytest.mark.unit

_BASE_TS = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)


def _team(
    team_id: str,
    *,
    role: TeamRole = TeamRole.CREWMATE,
    status: TeamStatus = TeamStatus.ACTIVE,
    zone_id: str = "zone-1",
    name: str | None = None,
    hints: int = 0,
) -> Team:
    return Team(
        team_id=team_id,
        event_id="evt-12",
        zone_id=zone_id,
        team_code=f"CODE-{team_id}",
        team_name=name or f"Team {team_id}",
        skill_tier=SkillTier.ADVANCED if role == TeamRole.DETECTIVE else SkillTier.INTERMEDIATE,
        role=role,
        status=status,
        hint_tokens_used=hints,
        registered_at_utc=_BASE_TS,
        ejected_in_round=3 if status in (TeamStatus.EJECTED, TeamStatus.GHOST) else None,
    )


def _tx(tx_id: str, team_id: str, points: str, round_id: str = "round-5") -> ScoreTransaction:
    return ScoreTransaction(
        transaction_id=tx_id,
        event_id="evt-12",
        round_id=round_id,
        team_id=team_id,
        event_type=ScoringEventType.ORGANIC_BUG_FIX,
        source_system=LedgerSourceSystem.MEMBER_6_SCORING,
        points_delta=Decimal(points),
        reason="Verified hidden test scoring",
        actor_id="system-scorer",
        idempotency_key=f"idem-{tx_id}-001",
        created_at_utc=_BASE_TS,
    )


def test_pure_prizes_module_has_no_infra_imports() -> None:
    source = Path("src/amongus_m6/domain/prizes.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    banned = {"fastapi", "starlette", "sqlalchemy", "docker", "subprocess"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in banned
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in banned


@pytest.mark.parametrize(
    ("active", "total", "expected"),
    [
        (5, 5, PrizeBracket.IMPOSTOR_HIGH),
        (3, 5, PrizeBracket.IMPOSTOR_HIGH),  # exactly 60%
        (45, 75, PrizeBracket.IMPOSTOR_HIGH),  # exactly 60%
        (44, 75, PrizeBracket.BALANCED),  # 58.67%
        (2, 5, PrizeBracket.BALANCED),  # 40%
        (1, 5, PrizeBracket.BALANCED),  # exactly 20%
        (15, 75, PrizeBracket.BALANCED),  # exactly 20%
        (14, 75, PrizeBracket.CREWMATE_DOMINANT),  # 18.67%
        (1, 6, PrizeBracket.CREWMATE_DOMINANT),  # 16.67%
        (0, 5, PrizeBracket.CREWMATE_DOMINANT),  # 0%
    ],
)
def test_determine_prize_bracket_exact_boundaries(
    active: int,
    total: int,
    expected: PrizeBracket,
) -> None:
    assert determine_prize_bracket(active, total) == expected


def test_zero_impostors_raises_value_error() -> None:
    with pytest.raises(ValueError, match="zero Impostor"):
        calculate_surviving_impostor_share([_team("c1"), _team("c2")])


def test_scenario_impostor_high_60_percent_no_invented_amounts() -> None:
    # 3 of 5 impostors active => S = 0.60 => IMPOSTOR_HIGH: I1, I2, C1 (amounts TBD/None)
    teams = [
        _team("i1", role=TeamRole.IMPOSTOR, status=TeamStatus.ACTIVE),
        _team("i2", role=TeamRole.IMPOSTOR, status=TeamStatus.ACTIVE),
        _team("i3", role=TeamRole.IMPOSTOR, status=TeamStatus.ACTIVE),
        _team("i4", role=TeamRole.IMPOSTOR, status=TeamStatus.EJECTED),
        _team("i5", role=TeamRole.IMPOSTOR, status=TeamStatus.GHOST),
        _team("c1", role=TeamRole.CREWMATE),
        _team("d1", role=TeamRole.DETECTIVE),
    ]
    txs = [
        _tx("tx1", "i2", "120.00"),
        _tx("tx2", "i4", "95.00"),  # Ejected impostor retains earned score eligibility
        _tx("tx3", "i1", "80.00"),
        _tx("tx4", "d1", "110.00"),  # Detective competes in Crewmate pool
        _tx("tx5", "c1", "90.00"),
    ]
    ev = evaluate_prizes(
        event_id="evt-12",
        teams=teams,
        transactions=txs,
        evaluated_at_utc=_BASE_TS,
    )
    assert ev.result.bracket == PrizeBracket.IMPOSTOR_HIGH
    assert ev.result.active_impostor_count == 3
    assert ev.result.total_impostor_count == 5
    assert ev.result.surviving_impostor_share == Decimal("0.600000")
    assert [(w.place, w.target_role, w.team_id) for w in ev.result.winners] == [
        (1, TeamRole.IMPOSTOR, "i2"),
        (2, TeamRole.IMPOSTOR, "i4"),
        (3, TeamRole.CREWMATE, "d1"),
    ]
    assert all(w.amount is None and w.currency is None for w in ev.result.winners)


def test_scenario_balanced_20_to_under_60_no_invented_amounts() -> None:
    # 2 of 5 impostors active => S = 0.40 => BALANCED: I1, C1, C2 (amounts TBD/None)
    teams = [
        _team("i1", role=TeamRole.IMPOSTOR, status=TeamStatus.ACTIVE),
        _team("i2", role=TeamRole.IMPOSTOR, status=TeamStatus.ACTIVE),
        _team("i3", role=TeamRole.IMPOSTOR, status=TeamStatus.EJECTED),
        _team("i4", role=TeamRole.IMPOSTOR, status=TeamStatus.GHOST),
        _team("i5", role=TeamRole.IMPOSTOR, status=TeamStatus.DISQUALIFIED),
        _team("c1", role=TeamRole.CREWMATE),
        _team("c2", role=TeamRole.CREWMATE, status=TeamStatus.GHOST),
        _team("c3", role=TeamRole.CREWMATE, status=TeamStatus.DISQUALIFIED),
    ]
    txs = [
        _tx("tx1", "i5", "999.00"),  # Disqualified excluded
        _tx("tx2", "i1", "105.00"),
        _tx("tx3", "c3", "999.00"),  # Disqualified excluded
        _tx("tx4", "c2", "100.00"),  # Ghost eligible
        _tx("tx5", "c1", "85.00"),
    ]
    ev = evaluate_prizes(
        event_id="evt-12",
        teams=teams,
        transactions=txs,
        evaluated_at_utc=_BASE_TS,
    )
    assert ev.result.bracket == PrizeBracket.BALANCED
    assert ev.result.surviving_impostor_share == Decimal("0.400000")
    assert [(w.place, w.target_role, w.team_id) for w in ev.result.winners] == [
        (1, TeamRole.IMPOSTOR, "i1"),
        (2, TeamRole.CREWMATE, "c2"),
        (3, TeamRole.CREWMATE, "c1"),
    ]
    assert all(w.amount is None and w.currency is None for w in ev.result.winners)


def test_scenario_crewmate_dominant_under_20_exact_5k_3k_2k_no_invented_currency() -> None:
    # 1 of 6 impostors active => S = 0.166667 => CREWMATE_DOMINANT: C1, C2, C3
    teams = [
        _team("i1", role=TeamRole.IMPOSTOR, status=TeamStatus.ACTIVE),
        *[_team(f"i{n}", role=TeamRole.IMPOSTOR, status=TeamStatus.EJECTED) for n in range(2, 7)],
        _team("c1", role=TeamRole.CREWMATE),
        _team("c2", role=TeamRole.CREWMATE),
        _team("c3", role=TeamRole.CREWMATE),
        _team("c4", role=TeamRole.CREWMATE),
    ]
    txs = [
        _tx("tx1", "c1", "100.00"),
        _tx("tx2", "c2", "90.00"),
        _tx("tx3", "c3", "80.00"),
        _tx("tx4", "c4", "80.00"),
    ]
    metrics = {
        "c3": TeamTieBreakMetrics(round_5_hidden_tests_passed=5, hint_tokens_used=1),
        "c4": TeamTieBreakMetrics(round_5_hidden_tests_passed=7, hint_tokens_used=2),
    }
    ev = evaluate_prizes(
        event_id="evt-12",
        teams=teams,
        transactions=txs,
        metrics_by_team=metrics,
        evaluated_at_utc=_BASE_TS,
    )
    assert ev.result.bracket == PrizeBracket.CREWMATE_DOMINANT
    assert [
        (w.place, w.target_role, w.team_id, w.amount, w.currency) for w in ev.result.winners
    ] == [
        (1, TeamRole.CREWMATE, "c1", Decimal("5000.00"), None),
        (2, TeamRole.CREWMATE, "c2", Decimal("3000.00"), None),
        (3, TeamRole.CREWMATE, "c4", Decimal("2000.00"), None),
    ]


def test_unresolved_tie_flags_pending_judge_and_ruling_resolves() -> None:
    teams = [
        _team("i1", role=TeamRole.IMPOSTOR, status=TeamStatus.EJECTED),
        _team("c1", role=TeamRole.CREWMATE),
        _team("c2", role=TeamRole.CREWMATE),
        _team("c3", role=TeamRole.CREWMATE),
    ]
    txs = [
        _tx("tx1", "c1", "100.00"),
        _tx("tx2", "c2", "80.00"),
        _tx("tx3", "c3", "80.00"),
    ]
    unresolved = evaluate_prizes(
        event_id="evt-12",
        teams=teams,
        transactions=txs,
        evaluated_at_utc=_BASE_TS,
    )
    assert unresolved.result.winners[0].team_id == "c1"
    assert unresolved.result.winners[1].team_id is None
    assert unresolved.result.winners[1].tie_break_status == TieBreakStatus.PENDING_JUDGE
    assert unresolved.result.winners[2].team_id is None
    assert unresolved.result.winners[2].tie_break_status == TieBreakStatus.PENDING_JUDGE
    assert unresolved.tied_candidates_by_place == {2: ("c2", "c3"), 3: ("c2", "c3")}

    ruling = JudgeTieBreakRuling(
        ordered_team_ids=("c3", "c2"),
        reason="Cleaner commit history verified by judges",
    )
    resolved = evaluate_prizes(
        event_id="evt-12",
        teams=teams,
        transactions=txs,
        judge_rulings=(ruling,),
        evaluated_at_utc=_BASE_TS,
    )
    assert resolved.result.winners[1].team_id == "c3"
    assert resolved.result.winners[1].tie_break_status == TieBreakStatus.JUDGE_RESOLVED
    assert resolved.result.winners[2].team_id == "c2"
    assert resolved.result.winners[2].tie_break_status == TieBreakStatus.JUDGE_RESOLVED
    assert resolved.tied_candidates_by_place == {}
    assert resolved.calculation_sha256 != unresolved.calculation_sha256


def test_fewer_eligible_teams_leaves_vacant_slot_resolved_none() -> None:
    teams = [
        _team("i1", role=TeamRole.IMPOSTOR, status=TeamStatus.EJECTED),
        _team("c1", role=TeamRole.CREWMATE),
    ]
    ev = evaluate_prizes(
        event_id="evt-12",
        teams=teams,
        transactions=[_tx("tx1", "c1", "50.00")],
        evaluated_at_utc=_BASE_TS,
    )
    assert ev.result.winners[0].team_id == "c1"
    assert ev.result.winners[1].team_id is None
    assert ev.result.winners[1].tie_break_status == TieBreakStatus.RESOLVED
    assert ev.result.winners[2].team_id is None


def test_certificates_top_per_zone_and_best_detective_with_policy_and_ties() -> None:
    teams = [
        _team("i-z1", role=TeamRole.IMPOSTOR, zone_id="zone-1"),
        _team("c-z1", role=TeamRole.CREWMATE, zone_id="zone-1"),
        _team("d-z1", role=TeamRole.DETECTIVE, zone_id="zone-1"),
        _team("d-z2", role=TeamRole.DETECTIVE, zone_id="zone-2"),
        _team("c-dq", role=TeamRole.CREWMATE, zone_id="zone-2", status=TeamStatus.DISQUALIFIED),
    ]
    txs = [
        _tx("tx1", "i-z1", "150.00"),
        _tx("tx2", "c-z1", "100.00"),
        _tx("tx3", "d-z1", "90.00"),
        _tx("tx4", "d-z2", "90.00"),
        _tx("tx5", "c-dq", "500.00"),
    ]
    default_certs = generate_certificate_list(event_id="evt-12", teams=teams, transactions=txs)
    assert [
        (a.certificate_kind, a.zone_id, a.team_id, a.tie_break_status)
        for a in default_certs.certificates
    ] == [
        (CertificateKind.TOP_TEAM_IN_ZONE, "zone-1", "i-z1", TieBreakStatus.RESOLVED),
        (CertificateKind.TOP_TEAM_IN_ZONE, "zone-2", "d-z2", TieBreakStatus.RESOLVED),
        (CertificateKind.BEST_DETECTIVE, "zone-1", "d-z1", TieBreakStatus.PENDING_JUDGE),
        (CertificateKind.BEST_DETECTIVE, "zone-2", "d-z2", TieBreakStatus.PENDING_JUDGE),
    ]

    crew_only_policy = PrizePolicy(top_team_in_zone_includes_impostors=False)
    crew_certs = generate_certificate_list(
        event_id="evt-12",
        teams=teams,
        transactions=txs,
        policy=crew_only_policy,
    )
    z1_top = [
        c
        for c in crew_certs.certificates
        if c.zone_id == "zone-1" and c.certificate_kind == CertificateKind.TOP_TEAM_IN_ZONE
    ]
    assert [c.team_id for c in z1_top] == ["c-z1"]


def test_reproducibility_deduplication_and_csv_formula_sanitization() -> None:
    t1 = _team("i1", role=TeamRole.IMPOSTOR, status=TeamStatus.EJECTED, name="=SUM(1,1)")
    t2 = _team("c1", role=TeamRole.CREWMATE, name='@HYPERLINK("evil")')
    tx1 = _tx("tx1", "c1", "-15.00")
    tx2 = _tx("tx2", "i1", "40.00")

    ev_a = evaluate_prizes(
        event_id="evt-12",
        teams=[t1, t2, t1],  # duplicate team entry must be ignored
        transactions=[tx1, tx2, tx1],  # duplicate tx must be ignored
        evaluated_at_utc=_BASE_TS,
    )
    ev_b = evaluate_prizes(
        event_id="evt-12",
        teams=[t2, t1],
        transactions=[tx2, tx1],
        evaluated_at_utc=_BASE_TS + timedelta(hours=5),
    )
    assert ev_a.calculation_sha256 == ev_b.calculation_sha256
    assert ev_a.result.total_impostor_count == 1
    assert ev_a.slot_details[0].total_points == Decimal("-15.00")

    prizes_csv = render_prizes_csv(ev_a)
    rows = list(csv.DictReader(io.StringIO(prizes_csv)))
    assert len(rows) == 3
    assert rows[0]["team_name"] == '\'@HYPERLINK("evil")'
    assert rows[0]["total_points"] == "-15.00"  # Plain decimal preserved
    assert rows[0]["amount"] == "5000.00"
    assert rows[0]["calculation_sha256"] == ev_a.calculation_sha256

    certs = generate_certificate_list(event_id="evt-12", teams=[t1, t2], transactions=[tx1, tx2])
    cert_rows = list(csv.DictReader(io.StringIO(render_certificates_csv(certs))))
    assert cert_rows[0]["team_name"] == "'=SUM(1,1)"

    assert sanitize_csv_cell("+cmd|'/C calc'!A0") == "'+cmd|'/C calc'!A0"
    assert sanitize_csv_cell("-20.00") == "-20.00"
    assert sanitize_csv_cell("-1+1") == "'-1+1"
