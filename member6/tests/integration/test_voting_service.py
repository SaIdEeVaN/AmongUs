"""Integration tests covering all 8 required Phase 10 voting acceptance scenarios."""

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
from amongus_m6.core.container import AppContainer, build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import GameRound, SabotageEvent, Team
from amongus_m6.domain.enums import (
    DropWindow,
    EjectionConfirmationStatus,
    EjectionOutcome,
    OrbitMartModule,
    RoundPhase,
    SabotageChangeType,
    SabotageTier,
    SkillTier,
    TeamRole,
    TeamStatus,
)
from amongus_m6.integrations.mocks import (
    MockIdentityAndTeamAdapter,
    MockRoundLifecycleAdapter,
    MockSabotageEventsAdapter,
)
from amongus_m6.main import create_app
from amongus_m6.repositories import ScoreLedgerRepository
from amongus_m6.services import AuditService

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ROUND_START = datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC)
_VOTING_OPEN = _ROUND_START + timedelta(minutes=27, seconds=30)
_VOTING_CLOSE = _ROUND_START + timedelta(minutes=29)


def _setup_voting(tmp_path: Path, *, team_count: int = 10) -> tuple[AppContainer, FixedClock]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite:///{tmp_path / 'voting_int.db'}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    clock = FixedClock(_VOTING_OPEN + timedelta(seconds=10))
    built = build_container(
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env="testing",
            database_url=db_url,
            staging_dir=str(tmp_path / "staging"),
        ),
        clock=clock,
    )
    assert isinstance(built.member_1_identity, MockIdentityAndTeamAdapter)
    for idx in range(team_count):
        tid = f"team-{idx:02d}"
        role = TeamRole.IMPOSTOR if idx == 0 else TeamRole.CREWMATE
        p_role = PrincipalRole.TEAM_IMPOSTOR if idx == 0 else PrincipalRole.TEAM_CREWMATE
        built.member_1_identity.register_team(
            Team(
                team_id=tid,
                event_id="evt-2026",
                zone_id="zone-1",
                team_code=f"OM-{idx:02d}",
                team_name=f"Team {idx}",
                skill_tier=SkillTier.INTERMEDIATE,
                role=role,
                status=TeamStatus.ACTIVE,
                registered_at_utc=_ROUND_START,
            )
        )
        built.member_1_identity.register_session(
            f"tok-{tid}",
            AuthPrincipal(subject_id=f"u-{tid}", role=p_role, team_id=tid, zone_id="zone-1"),
        )
    # Add an ejected team to test rejected voter.
    built.member_1_identity.register_team(
        Team(
            team_id="team-ejected",
            event_id="evt-2026",
            zone_id="zone-1",
            team_code="OM-EJ",
            team_name="Ejected Crew",
            skill_tier=SkillTier.BEGINNER,
            role=TeamRole.CREWMATE,
            status=TeamStatus.GHOST,
            ejected_in_round=1,
            registered_at_utc=_ROUND_START,
        )
    )
    built.member_1_identity.register_session(
        "tok-ejected",
        AuthPrincipal(
            subject_id="u-ej",
            role=PrincipalRole.TEAM_CREWMATE,
            team_id="team-ejected",
            zone_id="zone-1",
        ),
    )
    built.member_1_identity.register_session(
        "tok-mod-z1",
        AuthPrincipal(subject_id="mod-1", role=PrincipalRole.MODERATOR, zone_id="zone-1"),
    )
    built.member_1_identity.register_session(
        "tok-mod-z2",
        AuthPrincipal(subject_id="mod-2", role=PrincipalRole.MODERATOR, zone_id="zone-2"),
    )

    assert isinstance(built.member_2_round, MockRoundLifecycleAdapter)
    built.member_2_round.register_round(
        GameRound(
            round_id="round-2",
            event_id="evt-2026",
            round_number=2,
            title="Hidden Sabotage",
            phase=RoundPhase.VOTING,
            started_at_utc=_ROUND_START,
            hard_stop_at_utc=_ROUND_START + timedelta(minutes=22),
            voting_open_at_utc=_VOTING_OPEN,
            voting_close_at_utc=_VOTING_CLOSE,
            round_end_at_utc=_ROUND_START + timedelta(minutes=30),
        )
    )
    assert isinstance(built.member_3_sabotage, MockSabotageEventsAdapter)
    built.member_3_sabotage.add_event(
        SabotageEvent(
            sabotage_id="sab-201",
            event_id="evt-2026",
            round_id="round-2",
            zone_id="zone-1",
            impostor_team_id="team-00",
            module_id=OrbitMartModule.INVENTORY,
            drop_window=DropWindow.W_04_00,
            tier=SabotageTier.MINOR,
            change_type=SabotageChangeType.OFF_BY_ONE,
            heat=1,
            hidden_test_ids=("test_inv_1",),
            dropped_at_utc=_ROUND_START + timedelta(minutes=4),
        )
    )
    return built, clock


def _cast(
    client: TestClient,
    token: str,
    *,
    suspect: str | None = None,
    is_skip: bool = False,
    module_id: str | None = None,
    drop_window: str | None = None,
    idem: str,
):  # type: ignore[no-untyped-def]
    payload: dict[str, object] = {
        "event_id": "evt-2026",
        "is_skip": is_skip,
        "idempotency_key": idem,
    }
    if suspect is not None:
        payload["suspect_team_id"] = suspect
    if module_id is not None:
        payload["module_id"] = module_id
    if drop_window is not None:
        payload["drop_window"] = drop_window
    return client.post(
        "/api/v1/rounds/round-2/ballots",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
    )


def test_valid_ejection_duplicate_ejected_late_and_moderator_confirm(tmp_path: Path) -> None:
    built, clock = _setup_voting(tmp_path, team_count=10)
    app = create_app(container=built)
    assert isinstance(built.member_2_round, MockRoundLifecycleAdapter)
    try:
        with TestClient(app) as client:
            # 1) Ejected voter rejected (403)
            ej_resp = _cast(client, "tok-ejected", suspect="team-00", idem="ej-vote-001")
            assert ej_resp.status_code == 403

            # 2) Valid ballots: 4 for team-00 (Impostor), 2 for team-02, 2 for team-03, 2 Skip
            r1 = _cast(
                client,
                "tok-team-01",
                suspect="team-00",
                module_id="inventory",
                drop_window="04:00",
                idem="bal-t01-001",
            )
            assert r1.status_code == 201
            # Duplicate exact retry -> idempotent 201 same ballot_id
            r1_dup = _cast(
                client,
                "tok-team-01",
                suspect="team-00",
                module_id="inventory",
                drop_window="04:00",
                idem="bal-t01-001",
            )
            assert r1_dup.status_code == 201
            assert r1_dup.json()["ballot_id"] == r1.json()["ballot_id"]
            # Duplicate ballot with different key -> 409 Conflict
            r1_second = _cast(client, "tok-team-01", is_skip=True, idem="bal-t01-002")
            assert r1_second.status_code == 409

            for idx in (2, 3, 4):
                assert (
                    _cast(
                        client, f"tok-team-{idx:02d}", suspect="team-00", idem=f"bal-t{idx}-1"
                    ).status_code
                    == 201
                )
            for idx in (5, 6):
                assert (
                    _cast(
                        client, f"tok-team-{idx:02d}", suspect="team-02", idem=f"bal-t{idx}-1"
                    ).status_code
                    == 201
                )
            for idx in (7, 8):
                assert (
                    _cast(
                        client, f"tok-team-{idx:02d}", suspect="team-03", idem=f"bal-t{idx}-1"
                    ).status_code
                    == 201
                )
            assert _cast(client, "tok-team-09", is_skip=True, idem="bal-t09-1").status_code == 201

            # 2b) Tally before voting window closes -> 409 Conflict
            early_tally = client.post(
                "/api/v1/rounds/round-2/tally?event_id=evt-2026&zone_id=zone-1",
                headers={"Authorization": "Bearer tok-mod-z1"},
            )
            assert early_tally.status_code == 409

            # 3) Late ballot at 29:00 -> 409 Conflict
            clock.advance(timedelta(minutes=2))
            late = _cast(client, "tok-team-00", is_skip=True, idem="bal-late-001")
            assert late.status_code == 409

            # 3b) Cross-zone moderator tally -> 403 Forbidden
            cross_tally = client.post(
                "/api/v1/rounds/round-2/tally?event_id=evt-2026&zone_id=zone-1",
                headers={"Authorization": "Bearer tok-mod-z2"},
            )
            assert cross_tally.status_code == 403

            # 4) Tally creates PENDING ejection; Member 2 NOT notified and bonuses NOT posted yet!
            tally = client.post(
                "/api/v1/rounds/round-2/tally?event_id=evt-2026&zone_id=zone-1",
                headers={"Authorization": "Bearer tok-mod-z1"},
            )
            assert tally.status_code == 200
            assert tally.json()["outcome"] == EjectionOutcome.CANDIDATE_SELECTED.value
            assert tally.json()["selected_team_id"] == "team-00"
            assert tally.json()["total_valid_votes"] == 9
            assert tally.json()["one_third_threshold_met"] is True
            assert built.member_2_round.confirmed_ejections == ()
            with built.db.read_session() as session:
                ledger = ScoreLedgerRepository(session)
                assert ledger.sum_team_points(event_id="evt-2026", team_id="team-01") == Decimal(
                    "0.00"
                )

            # 5) Cross-zone moderator blocked (403)
            cross = client.post(
                "/api/v1/moderator/rounds/round-2/ejection/confirm",
                headers={"Authorization": "Bearer tok-mod-z2"},
                json={
                    "event_id": "evt-2026",
                    "zone_id": "zone-1",
                    "decision": "confirm",
                    "idempotency_key": "conf-cross-001",
                },
            )
            assert cross.status_code == 403

            # 6) Zone-1 moderator confirms -> role revealed & Member 2 notified!
            confirm = client.post(
                "/api/v1/moderator/rounds/round-2/ejection/confirm",
                headers={"Authorization": "Bearer tok-mod-z1"},
                json={
                    "event_id": "evt-2026",
                    "zone_id": "zone-1",
                    "decision": "confirm",
                    "idempotency_key": "conf-ok-001",
                },
            )
            assert confirm.status_code == 200
            assert (
                confirm.json()["confirmation_status"] == EjectionConfirmationStatus.CONFIRMED.value
            )
            assert confirm.json()["revealed_role"] == TeamRole.IMPOSTOR.value
            assert len(built.member_2_round.confirmed_ejections) == 1

            # Verify voting bonuses (+25 for team-01 with evidence, +20 for t02..t04).
            with built.db.read_session() as session:
                ledger = ScoreLedgerRepository(session)
                assert ledger.sum_team_points(event_id="evt-2026", team_id="team-01") == Decimal(
                    "25.00"
                )
                assert ledger.sum_team_points(event_id="evt-2026", team_id="team-02") == Decimal(
                    "20.00"
                )
                assert ledger.sum_team_points(event_id="evt-2026", team_id="team-09") == Decimal(
                    "0.00"
                )
                chain = AuditService.verify_chain(session, event_id="evt-2026")
                assert chain.valid is True
    finally:
        built.dispose()


def test_below_threshold_tie_skip_majority_and_moderator_rejection(tmp_path: Path) -> None:
    # A) Moderator rejection
    built, clock_rej = _setup_voting(tmp_path / "rej", team_count=3)
    assert isinstance(built.member_2_round, MockRoundLifecycleAdapter)
    try:
        with TestClient(create_app(container=built)) as client:
            assert (
                _cast(client, "tok-team-01", suspect="team-00", idem="rej-b1-001").status_code
                == 201
            )
            clock_rej.advance(timedelta(minutes=2))
            assert (
                client.post(
                    "/api/v1/rounds/round-2/tally?event_id=evt-2026&zone_id=zone-1",
                    headers={"Authorization": "Bearer tok-mod-z1"},
                ).status_code
                == 200
            )
            # Missing reason -> 422
            bad_rej = client.post(
                "/api/v1/moderator/rounds/round-2/ejection/confirm",
                headers={"Authorization": "Bearer tok-mod-z1"},
                json={
                    "event_id": "evt-2026",
                    "zone_id": "zone-1",
                    "decision": "reject",
                    "idempotency_key": "rej-bad-001",
                },
            )
            assert bad_rej.status_code == 422

            ok_rej = client.post(
                "/api/v1/moderator/rounds/round-2/ejection/confirm",
                headers={"Authorization": "Bearer tok-mod-z1"},
                json={
                    "event_id": "evt-2026",
                    "zone_id": "zone-1",
                    "decision": "reject",
                    "reason": "Verified ballot terminal glitch under dispute",
                    "idempotency_key": "rej-ok-001",
                },
            )
            assert ok_rej.status_code == 200
            assert ok_rej.json()["confirmation_status"] == EjectionConfirmationStatus.REJECTED.value
            assert ok_rej.json()["revealed_role"] is None
            assert built.member_2_round.confirmed_ejections == ()
            with built.db.read_session() as session:
                ledger = ScoreLedgerRepository(session)
                assert ledger.sum_team_points(event_id="evt-2026", team_id="team-01") == Decimal(
                    "0.00"
                )
    finally:
        built.dispose()

    # B) Tie (team-00: 2, team-05: 2)
    built_tie, clock_tie = _setup_voting(tmp_path / "tie", team_count=6)
    try:
        with TestClient(create_app(container=built_tie)) as client:
            for i in (1, 3):
                assert (
                    _cast(
                        client, f"tok-team-{i:02d}", suspect="team-00", idem=f"tie-a-{i:02d}"
                    ).status_code
                    == 201
                )
            for i in (2, 4):
                assert (
                    _cast(
                        client, f"tok-team-{i:02d}", suspect="team-05", idem=f"tie-b-{i:02d}"
                    ).status_code
                    == 201
                )
            clock_tie.advance(timedelta(minutes=2))
            res = client.post(
                "/api/v1/rounds/round-2/tally?event_id=evt-2026&zone_id=zone-1",
                headers={"Authorization": "Bearer tok-mod-z1"},
            )
            assert res.json()["outcome"] == EjectionOutcome.TIE.value
            assert res.json()["selected_team_id"] is None
    finally:
        built_tie.dispose()

    # C) Skip majority (Skip: 3, team-00: 1)
    built_skip, clock_skip = _setup_voting(tmp_path / "skip", team_count=5)
    try:
        with TestClient(create_app(container=built_skip)) as client:
            for i in (1, 2, 3):
                assert (
                    _cast(
                        client, f"tok-team-{i:02d}", is_skip=True, idem=f"sk-{i:02d}-001"
                    ).status_code
                    == 201
                )
            assert (
                _cast(client, "tok-team-04", suspect="team-00", idem="sk-04-001").status_code == 201
            )
            clock_skip.advance(timedelta(minutes=2))
            res = client.post(
                "/api/v1/rounds/round-2/tally?event_id=evt-2026&zone_id=zone-1",
                headers={"Authorization": "Bearer tok-mod-z1"},
            )
            assert res.json()["outcome"] == EjectionOutcome.SKIP_LED.value
            assert res.json()["selected_team_id"] is None
    finally:
        built_skip.dispose()

    # D) Below threshold (3/10 -> NO_QUORUM; suspects differ from every voter)
    built_low, clock_low = _setup_voting(tmp_path / "low", team_count=10)
    try:
        with TestClient(create_app(container=built_low)) as client:
            for i in (1, 2, 3):
                assert (
                    _cast(
                        client, f"tok-team-{i:02d}", suspect="team-00", idem=f"lw-{i:02d}-001"
                    ).status_code
                    == 201
                )
            for i in (4, 5):
                assert (
                    _cast(
                        client, f"tok-team-{i:02d}", suspect="team-01", idem=f"lw-{i:02d}-001"
                    ).status_code
                    == 201
                )
            for i in (6, 7):
                assert (
                    _cast(
                        client, f"tok-team-{i:02d}", suspect="team-02", idem=f"lw-{i:02d}-001"
                    ).status_code
                    == 201
                )
            for i in (8, 9):
                assert (
                    _cast(
                        client, f"tok-team-{i:02d}", suspect="team-03", idem=f"lw-{i:02d}-001"
                    ).status_code
                    == 201
                )
            assert _cast(client, "tok-team-00", is_skip=True, idem="lw-00-001").status_code == 201
            clock_low.advance(timedelta(minutes=2))
            res = client.post(
                "/api/v1/rounds/round-2/tally?event_id=evt-2026&zone_id=zone-1",
                headers={"Authorization": "Bearer tok-mod-z1"},
            )
            assert res.json()["outcome"] == EjectionOutcome.NO_QUORUM.value
            assert res.json()["one_third_threshold_met"] is False
            assert res.json()["selected_team_id"] is None
    finally:
        built_low.dispose()
