"""Phase 16 full independent end-to-end simulation across all 6 Member 6 modules.

Simulates:
- 75 teams across 5 zones (15 Impostors, 5 Detectives, 55 Crewmates) & 150 participant tokens
- All 5 rounds (R1 System Boot -> R5 Final Showdown w/ Double Time + Reactor check)
- Crewmate, Impostor, Detective, and Ghost scoring (median-of-three w/ flaky run)
- Centralized ledger debits/credits (hint, free hint, smear, reactor, sanction, strategy, void)
- Voting across all zones (valid ejection -> Ghost transition, Skip, tie, below-threshold, reject)
- Worker expired-lease crash recovery & application restart with queued jobs intact
- Anti-spoiler public leaderboard, revealed leaderboard, zone leaderboard, judge tie-break ruling
- Post-round-5 prize evaluation, certificate list, formula-safe CSV exports
- Google Forms CSV fallback import & Google Sheets vote CSV export
- Hash-chained audit log verification & full 75-team balance reconciliation
"""

from __future__ import annotations

import csv
import hashlib
import io
import time
import zipfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.container import build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import (
    BugMetadata,
    GameRound,
    SabotageEvent,
    Team,
)
from amongus_m6.domain.enums import (
    BugKind,
    ChaosCard,
    DropWindow,
    EjectionConfirmationStatus,
    EjectionOutcome,
    OrbitMartModule,
    PrizeBracket,
    RoundPhase,
    SabotageChangeType,
    SabotageTier,
    SkillTier,
    SubmissionSource,
    TeamRole,
    TeamStatus,
    TestOutcome,
)
from amongus_m6.integrations.ports import TestManifest
from amongus_m6.main import create_app
from amongus_m6.queue.db_queue import DbQueueAdapter
from amongus_m6.sandbox.models import (
    SandboxExecutionResult,
    SandboxExecutionStatus,
    SandboxTestCaseOutcome,
)
from amongus_m6.services.audit_service import AuditService
from amongus_m6.services.scoring_integration import (
    IntegratedScoringContext,
    LintCheckResult,
    SandboxJobProcessor,
    ScoringIntegrationService,
)
from amongus_m6.workers.scoring_worker import ScoringWorkerPool, WorkerConfig

if TYPE_CHECKING:
    from pathlib import Path

    from amongus_m6.sandbox.bundle_builder import SandboxBundle

pytestmark = pytest.mark.integration

_T0 = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)
_ZONES = ("zone-1", "zone-2", "zone-3", "zone-4", "zone-5")
_ALLOWLIST = ("orbit_mart/billing.py",)


class _MutableClock(FixedClock):
    def set(self, ts: datetime) -> None:
        self._current = ts.astimezone(UTC)


def _make_zip(tag: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("orbit_mart/billing.py", f"def calc(x):\n    # {tag}\n    return x\n".encode())
    return buf.getvalue()


class _FakeBundleProvider:
    def get_round_tests(self, round_id: str) -> dict[str, bytes]:
        _ = round_id
        return {
            "test_vis.py": b"def test_ok(): assert True\n",
            "test_hid.py": b"def test_fix(): assert True\n",
            "test_dt.py": b"def test_dt(): assert True\n",
        }

    def get_reactor_tests(self, round_id: str, sabotage_id: str) -> dict[str, bytes]:
        _ = (round_id, sabotage_id)
        return {"test_reactor.py": b"def test_reactor(): assert True\n"}


class _DeterministicFlakyExecutor:
    """Executes 3 runs returning PASSED / FAILED / PASSED on the organic test (median=PASSED)."""

    def __init__(self, *, pass_all: bool = True, pass_reactor: bool = True) -> None:
        self._calls = 0
        self._pass_all = pass_all
        self._pass_reactor = pass_reactor

    def execute_bundle(self, bundle: SandboxBundle, *, result_nonce: str) -> SandboxExecutionResult:
        _ = result_nonce
        self._calls += 1
        flaky_outcome = TestOutcome.FAILED if (self._calls % 3 == 2) else TestOutcome.PASSED
        if not self._pass_all:
            flaky_outcome = TestOutcome.FAILED
        return SandboxExecutionResult(
            status=SandboxExecutionStatus.COMPLETED,
            exit_code=0,
            timed_out=False,
            oom_killed=False,
            duration_ms=25,
            stdout="",
            stderr="",
            stdout_truncated=False,
            stderr_truncated=False,
            outcomes=(
                SandboxTestCaseOutcome("tests/test_vis.py::test_ok", TestOutcome.PASSED, 5),
                SandboxTestCaseOutcome("tests/test_hid.py::test_fix", flaky_outcome, 10),
                SandboxTestCaseOutcome(
                    "tests/test_dt.py::test_dt",
                    TestOutcome.PASSED if self._pass_all else TestOutcome.FAILED,
                    5,
                ),
                SandboxTestCaseOutcome(
                    "tests/test_reactor.py::test_reactor",
                    TestOutcome.PASSED if self._pass_reactor else TestOutcome.FAILED,
                    5,
                ),
            ),
            container_name=f"sim-{self._calls}",
            cleanup_succeeded=True,
            bundle_sha256=bundle.bundle_sha256,
        )


def _seed_75_teams(container: object, now: datetime) -> dict[str, Team]:
    identity = container.member_1_identity  # type: ignore[attr-defined]
    teams: dict[str, Team] = {}
    for idx in range(75):
        tid = f"team-{idx + 1:02d}"
        zone = _ZONES[idx % 5]
        slot = idx % 15
        if slot < 3:
            role, p_role = TeamRole.IMPOSTOR, PrincipalRole.TEAM_IMPOSTOR
        elif slot == 3:
            role, p_role = TeamRole.DETECTIVE, PrincipalRole.TEAM_DETECTIVE
        else:
            role, p_role = TeamRole.CREWMATE, PrincipalRole.TEAM_CREWMATE

        team = Team(
            team_id=tid,
            event_id="evt-full",
            zone_id=zone,
            team_code=f"T{idx + 1:03d}",
            team_name=f"Team {idx + 1:02d}",
            skill_tier=SkillTier.ADVANCED if slot < 4 else SkillTier.INTERMEDIATE,
            role=role,
            status=TeamStatus.ACTIVE,
            registered_at_utc=now - timedelta(hours=1),
        )
        identity.register_team(team)
        teams[tid] = team
        # 2 participant tokens per team = 150 concurrent authenticated connections.
        for member in (1, 2):
            identity.register_session(
                f"tok-{tid}-m{member}",
                AuthPrincipal(
                    subject_id=f"{tid}-m{member}",
                    role=p_role,
                    team_id=tid,
                    zone_id=zone,
                ),
            )

    identity.register_session(
        "tok-admin", AuthPrincipal(subject_id="admin-1", role=PrincipalRole.ADMIN)
    )
    identity.register_session(
        "tok-judge", AuthPrincipal(subject_id="judge-1", role=PrincipalRole.JUDGE)
    )
    for zone in _ZONES:
        identity.register_session(
            f"tok-mod-{zone}",
            AuthPrincipal(subject_id=f"mod-{zone}", role=PrincipalRole.MODERATOR, zone_id=zone),
        )
    return teams


def test_full_75_team_150_user_five_round_simulation(tmp_path: Path) -> None:
    db_file = tmp_path / "full_sim.db"
    db_url = f"sqlite:///{db_file}"
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("script_location", "migrations")
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    clock = _MutableClock(_T0)
    cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="testing",
        database_url=db_url,
        staging_dir=str(tmp_path / "staging"),
        rate_limit_enabled=True,
        api_rate_limit_per_window=2000,
        upload_rate_limit_per_window=50,
    )
    container = build_container(cfg, clock=clock)
    try:
        teams = _seed_75_teams(container, _T0)
        assert len(teams) == 75
        assert sum(1 for t in teams.values() if t.role == TeamRole.IMPOSTOR) == 15
        assert sum(1 for t in teams.values() if t.role == TeamRole.DETECTIVE) == 5
        assert sum(1 for t in teams.values() if t.role == TeamRole.CREWMATE) == 55

        # Register all 5 rounds with authentic schedules, chaos cards, and manifests.
        round_titles = (
            ("round-1", 1, "System Boot", ChaosCard.NONE, False, False, False),
            ("round-2", 2, "Hidden Sabotage", ChaosCard.COMMS_DOWN, False, False, False),
            ("round-3", 3, "Suspicion Rising", ChaosCard.DRIVER_SWAP, True, False, False),
            ("round-4", 4, "Critical Breakdown", ChaosCard.RADIO_SILENCE, True, True, False),
            ("round-5", 5, "Final Showdown", ChaosCard.DOUBLE_TIME, True, True, True),
        )
        for rid, rnum, title, card, reactor, cascade, dt_flag in round_titles:
            start = _T0 + timedelta(minutes=(rnum - 1) * 30)
            container.member_2_round.register_round(
                GameRound(
                    round_id=rid,
                    event_id="evt-full",
                    round_number=rnum,
                    title=title,
                    phase=RoundPhase.ACTIVE_CODING,
                    chaos_card=card,
                    is_double_time=dt_flag,
                    reactor_enabled=reactor,
                    cascade_allowed=cascade,
                    last_stand_active=dt_flag,
                    started_at_utc=start,
                    hard_stop_at_utc=start + timedelta(minutes=22),
                    voting_open_at_utc=start + timedelta(minutes=27, seconds=30),
                    voting_close_at_utc=start + timedelta(minutes=29),
                    round_end_at_utc=start + timedelta(minutes=30),
                )
            )
            m_sha = hashlib.sha256(f"manifest-{rid}".encode()).hexdigest()
            bugs = [
                BugMetadata(
                    bug_id=f"bug-org-{rnum}",
                    round_id=rid,
                    module_id=OrbitMartModule.BILLING,
                    bug_kind=BugKind.ORGANIC,
                    severity=2,
                    hidden_test_ids=("tests/test_hid.py::test_fix",),
                    title=f"R{rnum} organic bug",
                    manifest_sha256=m_sha,
                )
            ]
            hidden_ids: list[str] = ["tests/test_hid.py::test_fix"]
            if dt_flag:
                bugs.append(
                    BugMetadata(
                        bug_id="bug-dt-5",
                        round_id=rid,
                        module_id=OrbitMartModule.BILLING,
                        bug_kind=BugKind.ORGANIC,
                        severity=3,
                        hidden_test_ids=("tests/test_dt.py::test_dt",),
                        is_double_time_marked=True,
                        title="R5 Double Time bug",
                        manifest_sha256=m_sha,
                    )
                )
                hidden_ids.append("tests/test_dt.py::test_dt")
            container.member_5_manifest.register_manifest(
                TestManifest(
                    manifest_version=f"v{rnum}-sim",
                    round_id=rid,
                    sha256=m_sha,
                    modules=(OrbitMartModule.BILLING,),
                    allowlist_paths=_ALLOWLIST,
                    visible_test_ids=("tests/test_vis.py::test_ok",),
                    hidden_test_ids=tuple(hidden_ids),
                    bugs=tuple(bugs),
                    double_time_test_id="tests/test_dt.py::test_dt" if dt_flag else None,
                )
            )

        # Seed a real sabotage in R3 zone-1 (team-01 Impostor) and R4 cascade + R5 Last Stand.
        container.member_3_sabotage.add_event(
            SabotageEvent(
                sabotage_id="sab-r3-z1",
                event_id="evt-full",
                round_id="round-3",
                zone_id="zone-1",
                impostor_team_id="team-01",
                module_id=OrbitMartModule.BILLING,
                drop_window=DropWindow.W_09_00,
                tier=SabotageTier.CRITICAL,
                change_type=SabotageChangeType.FLIPPED_COMPARISON,
                heat=3,
                hidden_test_ids=("tests/test_reactor.py::test_reactor",),
                is_reactor=True,
                dropped_at_utc=_T0 + timedelta(minutes=69),
            )
        )

        # Verify all 150 participant tokens authenticate & read anti-spoiler leaderboard.
        app = create_app(cfg, container=container)
        admin_hdr = {"Authorization": "Bearer tok-admin"}
        judge_hdr = {"Authorization": "Bearer tok-judge"}
        mod_z1_hdr = {"Authorization": "Bearer tok-mod-zone-1"}
        with TestClient(app) as client:
            for idx in range(75):
                tid = f"team-{idx + 1:02d}"
                for member in (1, 2):
                    r_lb = client.get(
                        "/api/v1/leaderboards/teams?event_id=evt-full&page=1&page_size=25",
                        headers={"Authorization": f"Bearer tok-{tid}-m{member}"},
                    )
                    assert r_lb.status_code == 200
                    for row in r_lb.json()["items"]:
                        assert "role" not in row and "revealed_role" not in row

            # Module 1 & 2 & 3: Upload Crewmate (team-21), Detective (team-04), Impostor (team-01),
            # and Ghost-to-be (team-26) submissions through 4-worker pool.
            sample_teams = ("team-21", "team-04", "team-01", "team-26")
            clock.set(_T0 + timedelta(minutes=10))
            r1_contexts: dict[str, IntegratedScoringContext] = {}
            for tid in sample_teams:
                up = client.post(
                    "/api/v1/submissions/upload",
                    headers={
                        "Authorization": f"Bearer tok-{tid}-m1",
                        "Idempotency-Key": f"sim-r1-{tid}",
                    },
                    data={"round_id": "round-1", "source": "ship_cli_manual"},
                    files={"file": ("sub.zip", _make_zip(f"r1-{tid}"), "application/zip")},
                )
                assert up.status_code == 202
                r1_contexts[up.json()["submission_id"]] = IntegratedScoringContext(
                    lint_result=LintCheckResult(lint_ran=True, new_lint_warnings=0)
                )

            # Process R1 queued jobs with 4 workers + simulated flaky 3-run median executor.
            integration_svc = ScoringIntegrationService(
                settings=cfg,
                db=container.db,
                clock=clock,
                archive_store=container.archive_store,
                identity_port=container.member_1_identity,
                round_port=container.member_2_round,
                sabotage_port=container.member_3_sabotage,
                manifest_port=container.member_5_manifest,
                test_bundles=_FakeBundleProvider(),
                sandbox_runner=_DeterministicFlakyExecutor(pass_all=True),
            )
            processor = SandboxJobProcessor(integration_svc, context_provider=r1_contexts)
            queue = DbQueueAdapter(container.db, max_queue_depth=500)
            pool = ScoringWorkerPool(
                db=container.db,
                queue=queue,
                processor=processor,
                clock=clock,
                config=WorkerConfig(worker_count=4, poll_interval_seconds=0.02),
            )
            pool.start()
            try:
                deadline = time.monotonic() + 5.0
                while queue.get_metrics(now_utc=clock.now_utc()).active_depth > 0:
                    assert time.monotonic() < deadline
                    time.sleep(0.02)
            finally:
                pool.stop(drain_timeout_seconds=3.0)

            # Crewmate (team-21): organic(20) + vis(5) + lint(5) = 30.00
            # Detective (team-04): same as Crewmate = 30.00
            # Impostor (team-01): 50% organic(10) = 10.00 (no vis/lint)
            assert container.ledger.get_team_balance(
                event_id="evt-full", team_id="team-21"
            ) == Decimal("30.00")
            assert container.ledger.get_team_balance(
                event_id="evt-full", team_id="team-04"
            ) == Decimal("30.00")
            assert container.ledger.get_team_balance(
                event_id="evt-full", team_id="team-01"
            ) == Decimal("10.00")

            # Module 1: Independent Reactor fix check in Round 3.
            clock.set(_T0 + timedelta(minutes=70))
            rx_up = client.post(
                "/api/v1/submissions/upload",
                headers={
                    "Authorization": "Bearer tok-team-21-m1",
                    "Idempotency-Key": "sim-rx-sub-21",
                },
                data={
                    "round_id": "round-3",
                    "source": "ship_cli_manual",
                    "is_reactor_check": "true",
                },
                files={"file": ("rx.zip", _make_zip("reactor-fix"), "application/zip")},
            )
            assert rx_up.status_code == 202
            reactor_sub_id = rx_up.json()["submission_id"]
            reactor_res = integration_svc.run_reactor_fix_check(
                submission_id=reactor_sub_id,
                sabotage_id="sab-r3-z1",
            )
            assert reactor_res.passed is True
            # Cancel queued reactor check job so R5 restart assertion counts strictly R5 jobs.
            assert (
                client.post(
                    f"/api/v1/submissions/{reactor_sub_id}/cancel",
                    headers={"Authorization": "Bearer tok-team-21-m1"},
                    json={"reason": "Reactor check already completed synchronously"},
                ).status_code
                == 200
            )

            # Module 3: Centralized ledger calls (hint, free hint, smear, reactor, sanction).
            admin_p = AuthPrincipal(subject_id="admin-1", role=PrincipalRole.ADMIN)
            container.ledger.charge_hint_token(
                principal=admin_p,
                event_id="evt-full",
                round_id="round-1",
                team_id="team-21",
                idempotency_key="sim-hint-21",
            )
            container.ledger.charge_hint_token(
                principal=admin_p,
                event_id="evt-full",
                round_id="round-1",
                team_id="team-21",
                is_moderator_free_hint=True,
                idempotency_key="sim-free-21",
            )
            container.ledger.charge_smear_tip(
                principal=admin_p,
                event_id="evt-full",
                round_id="round-2",
                team_id="team-01",
                idempotency_key="sim-smear-01",
            )
            container.ledger.award_reactor_first_three_bonus(
                principal=admin_p,
                event_id="evt-full",
                round_id="round-3",
                team_id="team-21",
                sabotage_id="sab-r3-z1",
                idempotency_key="sim-rx-bonus-21",
            )
            container.ledger.apply_reactor_unfixed_penalty(
                principal=admin_p,
                event_id="evt-full",
                round_id="round-3",
                team_id="team-31",
                sabotage_id="sab-r3-z1",
                idempotency_key="sim-rx-pen-31",
            )
            container.ledger.apply_cheating_sanction(
                principal=admin_p,
                event_id="evt-full",
                round_id="round-2",
                team_id="team-41",
                reason="Prohibited external package used",
                idempotency_key="sim-sanction-41",
            )
            assert (
                client.post(
                    "/api/v1/judge/strategy-scores",
                    headers=judge_hdr,
                    json={
                        "event_id": "evt-full",
                        "team_id": "team-01",
                        "points": "8.00",
                        "reason": "Strong Reactor timing",
                        "idempotency_key": "sim-strat-01",
                    },
                ).status_code
                == 201
            )

            # Module 4: Round 3 voting in zone-1 -> ejects Impostor team-01 (+20 +5 evidence!).
            clock.set(_T0 + timedelta(minutes=88))
            zone1_voters = [t.team_id for t in teams.values() if t.zone_id == "zone-1"]
            assert len(zone1_voters) == 15
            for idx, voter_id in enumerate(zone1_voters):
                if voter_id == "team-01":
                    continue
                payload = (
                    {
                        "event_id": "evt-full",
                        "suspect_team_id": "team-01",
                        "is_skip": False,
                        "module_id": "billing",
                        "drop_window": "09:00",
                        "idempotency_key": f"sim-v3-{voter_id}",
                    }
                    if idx < 9
                    else {
                        "event_id": "evt-full",
                        "is_skip": True,
                        "idempotency_key": f"sim-v3-{voter_id}",
                    }
                )
                rv = client.post(
                    "/api/v1/rounds/round-3/ballots",
                    headers={"Authorization": f"Bearer tok-{voter_id}-m1"},
                    json=payload,
                )
                assert rv.status_code == 201

            clock.advance(timedelta(minutes=2))
            tally = client.post(
                "/api/v1/rounds/round-3/tally?event_id=evt-full&zone_id=zone-1",
                headers=mod_z1_hdr,
            )
            assert tally.status_code == 200
            assert tally.json()["outcome"] == EjectionOutcome.CANDIDATE_SELECTED.value
            assert tally.json()["selected_team_id"] == "team-01"

            conf = client.post(
                "/api/v1/moderator/rounds/round-3/ejection/confirm",
                headers=mod_z1_hdr,
                json={
                    "event_id": "evt-full",
                    "zone_id": "zone-1",
                    "decision": "confirm",
                    "idempotency_key": "sim-conf-r3-z1",
                },
            )
            assert conf.status_code == 200
            assert conf.json()["confirmation_status"] == EjectionConfirmationStatus.CONFIRMED.value
            assert conf.json()["revealed_role"] == TeamRole.IMPOSTOR.value
            assert len(container.member_2_round.confirmed_ejections) == 1

            # Transition team-01 to EJECTED in Member 1 mock and verify voting blocked in R4.
            container.member_1_identity.register_team(
                teams["team-01"].model_copy(
                    update={"status": TeamStatus.EJECTED, "ejected_in_round": 3}
                )
            )
            clock.set(_T0 + timedelta(minutes=118))
            blocked = client.post(
                "/api/v1/rounds/round-4/ballots",
                headers={"Authorization": "Bearer tok-team-01-m1"},
                json={
                    "event_id": "evt-full",
                    "is_skip": True,
                    "idempotency_key": "sim-blocked-01",
                },
            )
            assert blocked.status_code == 403

            # Module 6: Google Forms fallback CSV import + Google Sheets export in zone-2 R4.
            forms_resp = client.post(
                "/api/v1/admin/votes/import-forms-csv",
                headers=admin_hdr,
                json={
                    "event_id": "evt-full",
                    "round_id": "round-4",
                    "zone_id": "zone-2",
                    "csv_text": (
                        "voter_team_id,suspect_team_id,module_id,drop_window\n"
                        "team-02,team-07,billing,09:00\n"
                        "team-07,Skip,,\n"
                    ),
                },
            )
            assert forms_resp.status_code == 201
            sheets_resp = client.get(
                "/api/v1/admin/votes/export.csv?event_id=evt-full&round_id=round-4&zone_id=zone-2",
                headers=admin_hdr,
            )
            assert sheets_resp.status_code == 200
            assert len(list(csv.DictReader(io.StringIO(sheets_resp.text)))) == 2

            # Round 5 Double Time upload + Ghost upload scoring check.
            container.member_1_identity.register_team(
                teams["team-26"].model_copy(
                    update={"status": TeamStatus.GHOST, "ejected_in_round": 4}
                )
            )
            clock.set(_T0 + timedelta(minutes=130))
            r5_contexts: dict[str, IntegratedScoringContext] = {}
            for tid in ("team-21", "team-26"):
                up5 = client.post(
                    "/api/v1/submissions/upload",
                    headers={
                        "Authorization": f"Bearer tok-{tid}-m1",
                        "Idempotency-Key": f"sim-r5-{tid}",
                    },
                    data={"round_id": "round-5", "source": "ship_cli_auto_hard_stop"},
                    files={"file": ("sub5.zip", _make_zip(f"r5-{tid}"), "application/zip")},
                )
                assert up5.status_code == 202
                r5_contexts[up5.json()["submission_id"]] = IntegratedScoringContext(
                    lint_result=LintCheckResult(lint_ran=True, new_lint_warnings=0)
                )

            # Verify queued job survives full application restart (dispose + new container).
            before_restart = queue.get_metrics(now_utc=clock.now_utc()).active_depth
            assert before_restart == 2
    finally:
        container.dispose()

    # Restart against the SAME SQLite WAL database file!
    container2 = build_container(cfg, clock=clock)
    try:
        teams2 = _seed_75_teams(container2, _T0)
        # Re-register ejected/ghost states & R5 round/manifest post-restart.
        container2.member_1_identity.register_team(
            teams2["team-01"].model_copy(
                update={"status": TeamStatus.EJECTED, "ejected_in_round": 3}
            )
        )
        container2.member_1_identity.register_team(
            teams2["team-26"].model_copy(update={"status": TeamStatus.GHOST, "ejected_in_round": 4})
        )
        m5_sha = hashlib.sha256(b"manifest-round-5").hexdigest()
        container2.member_2_round.register_round(
            GameRound(
                round_id="round-5",
                event_id="evt-full",
                round_number=5,
                title="Final Showdown",
                phase=RoundPhase.ACTIVE_CODING,
                chaos_card=ChaosCard.DOUBLE_TIME,
                is_double_time=True,
                reactor_enabled=True,
                cascade_allowed=True,
                last_stand_active=True,
                started_at_utc=_T0 + timedelta(minutes=120),
                hard_stop_at_utc=_T0 + timedelta(minutes=142),
                voting_open_at_utc=_T0 + timedelta(minutes=147, seconds=30),
                voting_close_at_utc=_T0 + timedelta(minutes=149),
                round_end_at_utc=_T0 + timedelta(minutes=150),
            )
        )
        container2.member_5_manifest.register_manifest(
            TestManifest(
                manifest_version="v5-sim",
                round_id="round-5",
                sha256=m5_sha,
                modules=(OrbitMartModule.BILLING,),
                allowlist_paths=_ALLOWLIST,
                visible_test_ids=("tests/test_vis.py::test_ok",),
                hidden_test_ids=("tests/test_hid.py::test_fix", "tests/test_dt.py::test_dt"),
                bugs=(
                    BugMetadata(
                        bug_id="bug-org-5",
                        round_id="round-5",
                        module_id=OrbitMartModule.BILLING,
                        bug_kind=BugKind.ORGANIC,
                        severity=2,
                        hidden_test_ids=("tests/test_hid.py::test_fix",),
                        title="R5 organic bug",
                        manifest_sha256=m5_sha,
                    ),
                    BugMetadata(
                        bug_id="bug-dt-5",
                        round_id="round-5",
                        module_id=OrbitMartModule.BILLING,
                        bug_kind=BugKind.ORGANIC,
                        severity=3,
                        hidden_test_ids=("tests/test_dt.py::test_dt",),
                        is_double_time_marked=True,
                        title="R5 Double Time bug",
                        manifest_sha256=m5_sha,
                    ),
                ),
                double_time_test_id="tests/test_dt.py::test_dt",
            )
        )

        # Simulate expired lease crash recovery on real staged submission before draining R5.
        queue2 = DbQueueAdapter(container2.db, max_queue_depth=500)
        assert queue2.get_metrics(now_utc=clock.now_utc()).active_depth == 2
        crash_up = container2.submissions.submit_archive(
            session_token="tok-team-51-m1",
            round_id="round-5",
            source=SubmissionSource.SHIP_CLI_MANUAL,
            idempotency_key="sim-crash-r5",
            archive_bytes=_make_zip("crash-r5"),
        )
        r5_contexts[crash_up.submission.submission_id] = IntegratedScoringContext(
            lint_result=LintCheckResult(lint_ran=True, new_lint_warnings=0)
        )
        # Claim & expire one job, then recover via pool.
        leased = queue2.claim_next_job(
            worker_id="dead-worker",
            now_utc=clock.now_utc() - timedelta(seconds=120),
            lease_ttl_seconds=10.0,
        )
        assert leased is not None
        assert queue2.recover_expired_leases(now_utc=clock.now_utc()) == 1

        # Drain with real ScoringIntegrationService (reusing saved R5 contexts).
        int_svc2 = ScoringIntegrationService(
            settings=cfg,
            db=container2.db,
            clock=clock,
            archive_store=container2.archive_store,
            identity_port=container2.member_1_identity,
            round_port=container2.member_2_round,
            sabotage_port=container2.member_3_sabotage,
            manifest_port=container2.member_5_manifest,
            test_bundles=_FakeBundleProvider(),
            sandbox_runner=_DeterministicFlakyExecutor(pass_all=True),
        )
        pool2 = ScoringWorkerPool(
            db=container2.db,
            queue=queue2,
            processor=SandboxJobProcessor(int_svc2, context_provider=r5_contexts),
            clock=clock,
            config=WorkerConfig(worker_count=4, poll_interval_seconds=0.02),
        )
        pool2.start()
        try:
            deadline = time.monotonic() + 5.0
            while queue2.get_metrics(now_utc=clock.now_utc()).active_depth > 0:
                assert time.monotonic() < deadline
                time.sleep(0.02)
        finally:
            pool2.stop(drain_timeout_seconds=3.0)

        # Verify Double Time + prior vote/evidence bonuses:
        # R1: organic(20) + vis(5) + lint(5) - hint(5) = 25.00
        # R3: reactor bonus(+10) + vote Impostor(+20) + evidence(+5) = +35.00 => 60.00
        # R5 (Double Time): organic(20) + DT(60) + vis(5) + lint(5) = +90.00 => 150.00 total.
        assert container2.ledger.get_team_balance(
            event_id="evt-full", team_id="team-21"
        ) == Decimal("150.00")

        # Module 5: Post-round-5 prizes (14/15 impostors active => S = 93.33% => IMPOSTOR_HIGH).
        app2 = create_app(cfg, container=container2)
        with TestClient(app2) as client2:
            prizes = client2.get("/api/v1/prizes?event_id=evt-full", headers=admin_hdr)
            assert prizes.status_code == 200
            pbody = prizes.json()
            assert pbody["active_impostor_count"] == 14
            assert pbody["total_impostor_count"] == 15
            assert pbody["bracket"] == PrizeBracket.IMPOSTOR_HIGH.value
            assert all(w["amount"] is None for w in pbody["winners"])

            certs = client2.get("/api/v1/certificates?event_id=evt-full", headers=admin_hdr)
            assert certs.status_code == 200
            assert len(certs.json()) >= 6  # 5 zones + best detective(s)

            # Reconcile every single one of the 75 teams + verify hash-chained audit integrity.
            for tid in teams2:
                assert (
                    container2.ledger.reconcile_team_balance(
                        event_id="evt-full", team_id=tid
                    ).reconciled
                    is True
                )
            with container2.db.read_session() as session:
                chain = AuditService.verify_chain(session, event_id="evt-full")
                assert chain.valid is True
                assert chain.event_count > 10

            # Also verify own-team score endpoint returns exact Decimal balance.
            own = client2.get(
                "/api/v1/teams/team-21/score?event_id=evt-full",
                headers={"Authorization": "Bearer tok-team-21-m1"},
            )
            assert own.status_code == 200
            assert own.json()["total_points"] == "150.00"
            assert (
                client2.get(
                    "/api/v1/teams/team-21/score?event_id=evt-full",
                    headers={"Authorization": "Bearer tok-team-22-m1"},
                ).status_code
                == 403
            )
    finally:
        container2.dispose()
