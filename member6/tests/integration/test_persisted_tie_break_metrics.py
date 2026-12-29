"""HTTP integration tests proving persisted round metrics feed leaderboards and prizes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.container import build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import (
    GameRound,
    ScoreTransaction,
    Submission,
    Team,
    TestResult,
)
from amongus_m6.domain.enums import (
    ChaosCard,
    LedgerSourceSystem,
    RoundPhase,
    ScoringEventType,
    SkillTier,
    SubmissionSource,
    SubmissionStatus,
    TeamRole,
    TeamStatus,
    TestOutcome,
    TestVisibility,
)
from amongus_m6.main import create_app
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.repositories.submission_repo import SubmissionRepository

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_T0 = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
_EVT = "evt-metrics"
_R5_ID = "rnd-finale-omega"  # Intentionally non-"round-5" ID to verify metadata lookup.


def _make_team(team_id: str, role: TeamRole, zone_id: str = "zone-1") -> Team:
    return Team(
        team_id=team_id,
        event_id=_EVT,
        zone_id=zone_id,
        team_code=team_id.upper(),
        team_name=f"Team {team_id}",
        skill_tier=SkillTier.INTERMEDIATE,
        role=role,
        status=TeamStatus.ACTIVE,
        registered_at_utc=_T0,
    )


def _make_round(round_id: str, round_number: int) -> GameRound:
    start = _T0 + timedelta(minutes=30 * (round_number - 1))
    return GameRound(
        round_id=round_id,
        event_id=_EVT,
        round_number=round_number,
        title=f"Round {round_number}",
        phase=RoundPhase.FINALIZED,
        chaos_card=ChaosCard.DOUBLE_TIME if round_number == 5 else ChaosCard.NONE,
        is_double_time=round_number == 5,
        started_at_utc=start,
        hard_stop_at_utc=start + timedelta(minutes=22),
        voting_open_at_utc=start + timedelta(minutes=27, seconds=30),
        voting_close_at_utc=start + timedelta(minutes=29),
        round_end_at_utc=start + timedelta(minutes=30),
    )


def _add_tx(
    repo: ScoreLedgerRepository,
    *,
    tx_id: str,
    team_id: str,
    round_id: str | None,
    event_type: ScoringEventType,
    delta: Decimal,
    reason: str,
    offset_s: int,
    reverses: str | None = None,
) -> None:
    repo.append(
        ScoreTransaction(
            transaction_id=tx_id,
            event_id=_EVT,
            round_id=round_id,
            team_id=team_id,
            event_type=event_type,
            source_system=LedgerSourceSystem.MEMBER_6_SCORING,
            points_delta=delta,
            reason=reason,
            actor_id="system",
            reverses_transaction_id=reverses,
            idempotency_key=f"idem-{tx_id}",
            created_at_utc=_T0 + timedelta(seconds=offset_s),
        )
    )


def test_http_leaderboards_and_prizes_use_persisted_tie_break_metrics(tmp_path: Path) -> None:
    db_path = tmp_path / "metrics.db"
    db_url = f"sqlite:///{db_path}"
    cfg_alembic = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg_alembic.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg_alembic.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg_alembic, "head")

    settings = Settings(  # type: ignore[call-arg]
        _env_file=None,
        app_env="testing",
        database_url=db_url,
        staging_dir=str(tmp_path / "staging"),
    )
    container = build_container(settings, clock=FixedClock(_T0))
    app = create_app(settings, container=container)

    judge_token = "tok-judge-metrics"
    container.member_1_identity.register_session(  # type: ignore[attr-defined]
        judge_token,
        AuthPrincipal(subject_id="judge-1", role=PrincipalRole.JUDGE),
    )
    for team in (
        _make_team("crew-a", TeamRole.CREWMATE),
        _make_team("crew-b", TeamRole.CREWMATE),
        _make_team("crew-c", TeamRole.CREWMATE),
        _make_team("crew-d", TeamRole.CREWMATE),
        _make_team("imp-a", TeamRole.IMPOSTOR),
        _make_team("imp-b", TeamRole.IMPOSTOR),
    ):
        container.member_1_identity.register_team(team)  # type: ignore[attr-defined]
    container.member_2_round.register_round(_make_round("rnd-1", 1))  # type: ignore[attr-defined]
    container.member_2_round.register_round(_make_round("rnd-2", 2))  # type: ignore[attr-defined]
    container.member_2_round.register_round(_make_round(_R5_ID, 5))  # type: ignore[attr-defined]

    with container.db.write_transaction() as session:
        sub_repo = SubmissionRepository(session)
        led_repo = ScoreLedgerRepository(session)

        # Crewmates all tie at 100.00 points:
        # - crew-a: 2 R5 hidden passed (1 direct + 1 overridden FAILED->PASSED), 0 hints, later t
        # - crew-d: 2 R5 hidden passed, 0 hints, EARLIER final submission -> beats crew-a!
        # - crew-c: 2 R5 hidden passed, 1 unreversed paid hint (-5) + 1 free hint + 1 reversed hint
        # - crew-b: 1 R5 hidden passed (1 PASSED overridden->FAILED), 0 hints
        for idx, (tid, status, is_reactor, minute) in enumerate(
            (
                ("crew-a", SubmissionStatus.COMPLETED, False, 20),
                ("crew-a", SubmissionStatus.CANCELLED, False, 25),  # ignored
                ("crew-a", SubmissionStatus.COMPLETED, True, 29),  # reactor ignored
                ("crew-d", SubmissionStatus.COMPLETED, False, 10),
                ("crew-c", SubmissionStatus.COMPLETED, False, 15),
                ("crew-b", SubmissionStatus.COMPLETED, False, 12),
                ("crew-b", SubmissionStatus.FAILED, False, 28),  # failed ignored
            ),
            start=1,
        ):
            sub_repo.create_submission(
                Submission(
                    submission_id=f"sub-{idx}",
                    event_id=_EVT,
                    round_id=_R5_ID,
                    team_id=tid,
                    zone_id="zone-1",
                    source=SubmissionSource.TEAM_PORTAL,
                    status=status,
                    archive_sha256="a" * 64,
                    compressed_bytes=128,
                    uncompressed_bytes=256,
                    file_count=1,
                    manifest_version="m-1",
                    is_reactor_check=is_reactor,
                    idempotency_key=f"sub-idem-{idx}",
                    received_at_utc=_T0 + timedelta(minutes=minute),
                    server_sequence=idx,
                )
            )

        # crew-a (sub-1): 1 passed hidden + 1 failed overridden to PASSED + 1 visible (ignored)
        sub_repo.add_test_result(
            TestResult(
                submission_id="sub-1",
                test_id="tests/test_h1.py::test_1",
                visibility=TestVisibility.HIDDEN,
                run_number=2,
                outcome=TestOutcome.PASSED,
                duration_ms=10,
                is_median_selected=True,
            )
        )
        sub_repo.add_test_result(
            TestResult(
                submission_id="sub-1",
                test_id="tests/test_h2.py::test_2",
                visibility=TestVisibility.HIDDEN,
                run_number=2,
                outcome=TestOutcome.FAILED,
                duration_ms=10,
                is_median_selected=True,
                overridden=True,
                override_outcome=TestOutcome.PASSED,
                override_reason="Verified flaky timeout",
                overridden_by="judge-1",
                overridden_at_utc=_T0,
            )
        )
        sub_repo.add_test_result(
            TestResult(
                submission_id="sub-1",
                test_id="tests/test_vis.py::test_v",
                visibility=TestVisibility.VISIBLE,
                run_number=2,
                outcome=TestOutcome.PASSED,
                duration_ms=5,
                is_median_selected=True,
            )
        )

        # crew-d (sub-4): 2 passed hidden
        for n in (1, 2):
            sub_repo.add_test_result(
                TestResult(
                    submission_id="sub-4",
                    test_id=f"tests/test_h{n}.py::test_{n}",
                    visibility=TestVisibility.HIDDEN,
                    run_number=1,
                    outcome=TestOutcome.PASSED,
                    duration_ms=10,
                    is_median_selected=True,
                )
            )

        # crew-c (sub-5): 2 passed hidden
        for n in (1, 2):
            sub_repo.add_test_result(
                TestResult(
                    submission_id="sub-5",
                    test_id=f"tests/test_h{n}.py::test_{n}",
                    visibility=TestVisibility.HIDDEN,
                    run_number=1,
                    outcome=TestOutcome.PASSED,
                    duration_ms=10,
                    is_median_selected=True,
                )
            )

        # crew-b (sub-6): 1 passed hidden + 1 passed overridden to FAILED
        sub_repo.add_test_result(
            TestResult(
                submission_id="sub-6",
                test_id="tests/test_h1.py::test_1",
                visibility=TestVisibility.HIDDEN,
                run_number=1,
                outcome=TestOutcome.PASSED,
                duration_ms=10,
                is_median_selected=True,
            )
        )
        sub_repo.add_test_result(
            TestResult(
                submission_id="sub-6",
                test_id="tests/test_h2.py::test_2",
                visibility=TestVisibility.HIDDEN,
                run_number=1,
                outcome=TestOutcome.PASSED,
                duration_ms=10,
                is_median_selected=True,
                overridden=True,
                override_outcome=TestOutcome.FAILED,
                override_reason="Confirmed regression",
                overridden_by="judge-1",
                overridden_at_utc=_T0,
            )
        )

        # Ledger balances: all crewmates net 100.00
        _add_tx(
            led_repo,
            tx_id="tx-ca",
            team_id="crew-a",
            round_id=_R5_ID,
            event_type=ScoringEventType.ORGANIC_BUG_FIX,
            delta=Decimal("100.00"),
            reason="Organic fixes",
            offset_s=1,
        )
        _add_tx(
            led_repo,
            tx_id="tx-cb",
            team_id="crew-b",
            round_id=_R5_ID,
            event_type=ScoringEventType.ORGANIC_BUG_FIX,
            delta=Decimal("100.00"),
            reason="Organic fixes",
            offset_s=2,
        )
        _add_tx(
            led_repo,
            tx_id="tx-cd",
            team_id="crew-d",
            round_id=_R5_ID,
            event_type=ScoringEventType.ORGANIC_BUG_FIX,
            delta=Decimal("100.00"),
            reason="Organic fixes",
            offset_s=3,
        )
        _add_tx(
            led_repo,
            tx_id="tx-cc-base",
            team_id="crew-c",
            round_id=_R5_ID,
            event_type=ScoringEventType.ORGANIC_BUG_FIX,
            delta=Decimal("105.00"),
            reason="Organic fixes",
            offset_s=4,
        )
        _add_tx(
            led_repo,
            tx_id="tx-cc-hint-paid",
            team_id="crew-c",
            round_id=_R5_ID,
            event_type=ScoringEventType.HINT_TOKEN_COST,
            delta=Decimal("-5.00"),
            reason="Paid hint token",
            offset_s=5,
        )
        _add_tx(
            led_repo,
            tx_id="tx-cc-hint-free",
            team_id="crew-c",
            round_id=_R5_ID,
            event_type=ScoringEventType.HINT_TOKEN_COST,
            delta=Decimal("0.00"),
            reason="Free first hint token",
            offset_s=6,
        )
        _add_tx(
            led_repo,
            tx_id="tx-cc-hint-rev-orig",
            team_id="crew-c",
            round_id=_R5_ID,
            event_type=ScoringEventType.HINT_TOKEN_COST,
            delta=Decimal("-5.00"),
            reason="Accidental hint debit",
            offset_s=7,
        )
        _add_tx(
            led_repo,
            tx_id="tx-cc-hint-rev-comp",
            team_id="crew-c",
            round_id=_R5_ID,
            event_type=ScoringEventType.REVERSAL,
            delta=Decimal("5.00"),
            reason="Reversing accidental hint debit",
            offset_s=8,
            reverses="tx-cc-hint-rev-orig",
        )

        # Impostors tie at 40.00: imp-a survived 2 rounds, imp-b had R2 reversed (net 1 round).
        _add_tx(
            led_repo,
            tx_id="tx-ia-1",
            team_id="imp-a",
            round_id="rnd-1",
            event_type=ScoringEventType.IMPOSTOR_ROUND_SURVIVAL,
            delta=Decimal("20.00"),
            reason="Survived round 1",
            offset_s=10,
        )
        _add_tx(
            led_repo,
            tx_id="tx-ia-2",
            team_id="imp-a",
            round_id="rnd-2",
            event_type=ScoringEventType.IMPOSTOR_ROUND_SURVIVAL,
            delta=Decimal("20.00"),
            reason="Survived round 2",
            offset_s=11,
        )
        _add_tx(
            led_repo,
            tx_id="tx-ib-1",
            team_id="imp-b",
            round_id="rnd-1",
            event_type=ScoringEventType.IMPOSTOR_ROUND_SURVIVAL,
            delta=Decimal("20.00"),
            reason="Survived round 1",
            offset_s=12,
        )
        _add_tx(
            led_repo,
            tx_id="tx-ib-2",
            team_id="imp-b",
            round_id="rnd-2",
            event_type=ScoringEventType.IMPOSTOR_ROUND_SURVIVAL,
            delta=Decimal("20.00"),
            reason="Survived round 2",
            offset_s=13,
        )
        _add_tx(
            led_repo,
            tx_id="tx-ib-rev",
            team_id="imp-b",
            round_id="rnd-2",
            event_type=ScoringEventType.REVERSAL,
            delta=Decimal("-20.00"),
            reason="Reversed erroneous R2 survival",
            offset_s=14,
            reverses="tx-ib-2",
        )
        _add_tx(
            led_repo,
            tx_id="tx-ib-adj",
            team_id="imp-b",
            round_id="rnd-2",
            event_type=ScoringEventType.MANUAL_ADJUSTMENT,
            delta=Decimal("20.00"),
            reason="Equalizing manual test adjustment",
            offset_s=15,
        )

    try:
        with TestClient(app) as client:
            headers = {"Authorization": f"Bearer {judge_token}"}
            lb = client.get(
                "/api/v1/leaderboards/teams/revealed",
                params={"event_id": _EVT},
                headers=headers,
            )
            assert lb.status_code == 200, lb.text
            items = lb.json()["items"]
            crew_items = [row for row in items if row["revealed_role"] == "crewmate"]
            imp_items = [row for row in items if row["revealed_role"] == "impostor"]

            assert [r["team_id"] for r in crew_items] == ["crew-d", "crew-a", "crew-c", "crew-b"]
            assert crew_items[0]["round_5_hidden_tests_passed"] == 2
            assert crew_items[1]["round_5_hidden_tests_passed"] == 2
            assert crew_items[2]["hint_tokens_used"] == 1
            assert crew_items[3]["round_5_hidden_tests_passed"] == 1

            assert [r["team_id"] for r in imp_items] == ["imp-a", "imp-b"]
            assert imp_items[0]["rounds_survived"] == 2
            assert imp_items[1]["rounds_survived"] == 1

            prizes = client.get("/api/v1/prizes", params={"event_id": _EVT}, headers=headers)
            assert prizes.status_code == 200, prizes.text
            prize_body = prizes.json()
            assert prize_body["bracket"] == "impostor_high"
            winners = prize_body["winners"]
            assert len(winners) == 3
            assert all(w["amount"] is None and w["currency"] is None for w in winners)
            assert winners[0]["target_role"] == "impostor"
            assert winners[0]["team_id"] == "imp-a"
            assert winners[1]["target_role"] == "impostor"
            assert winners[1]["team_id"] == "imp-b"
            assert winners[2]["target_role"] == "crewmate"
            assert winners[2]["team_id"] == "crew-d"
    finally:
        container.dispose()
