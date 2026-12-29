"""End-to-end integration tests connecting uploads, queue, 3x sandbox, median, scoring, ledger."""

from __future__ import annotations

import io
import time
import zipfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from alembic import command
from alembic.config import Config

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.container import AppContainer, build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import BugMetadata, GameRound, SabotageEvent, Team
from amongus_m6.domain.enums import (
    BugKind,
    ChaosCard,
    DropWindow,
    JobStatus,
    OrbitMartModule,
    RoundPhase,
    SabotageChangeType,
    SabotageTier,
    SkillTier,
    SubmissionSource,
    TeamRole,
    TeamStatus,
    TestOutcome,
)
from amongus_m6.domain.scoring import ImpostorSabotageOutcome, MissingBugMetadataError
from amongus_m6.integrations.mocks import (
    MockIdentityAndTeamAdapter,
    MockRoundLifecycleAdapter,
    MockSabotageEventsAdapter,
    MockTestManifestAdapter,
)
from amongus_m6.integrations.ports import TestManifest
from amongus_m6.queue.db_queue import DbQueueAdapter
from amongus_m6.repositories import ScoreLedgerRepository, SubmissionRepository
from amongus_m6.sandbox.models import (
    SandboxExecutionResult,
    SandboxExecutionStatus,
    SandboxTestCaseOutcome,
)
from amongus_m6.services import (
    AuditService,
    IntegratedScoringContext,
    LintCheckResult,
    SandboxJobProcessor,
    ScoringIntegrationService,
)
from amongus_m6.workers import ScoringWorkerPool, WorkerConfig

if TYPE_CHECKING:
    from collections.abc import Mapping

    from amongus_m6.sandbox.bundle_builder import SandboxBundle

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_T0 = datetime(2026, 12, 28, 9, 15, 0, tzinfo=UTC)
_SHA = "1" * 64


def _zip_bytes(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


class _FakeBundleProvider:
    def get_round_tests(self, round_id: str) -> Mapping[str, bytes]:
        _ = round_id
        return {"test_suite.py": b"def test_placeholder(): assert True\n"}

    def get_reactor_tests(self, round_id: str, sabotage_id: str) -> Mapping[str, bytes]:
        _ = (round_id, sabotage_id)
        return {"test_reactor.py": b"def test_reactor(): assert True\n"}


class _SequenceRunner:
    """Deterministic fake sandbox runner returning scripted results across 3 runs."""

    def __init__(self, script: list[SandboxExecutionResult]) -> None:
        self._script = list(script)
        self.calls = 0

    def execute_bundle(
        self,
        bundle: SandboxBundle,
        *,
        result_nonce: str,
    ) -> SandboxExecutionResult:
        _ = (bundle, result_nonce)
        idx = min(self.calls, len(self._script) - 1)
        self.calls += 1
        return self._script[idx]


def _run_result(
    outcomes: list[tuple[str, TestOutcome]],
    *,
    status: SandboxExecutionStatus = SandboxExecutionStatus.COMPLETED,
) -> SandboxExecutionResult:
    return SandboxExecutionResult(
        status=status,
        exit_code=0 if status == SandboxExecutionStatus.COMPLETED else 1,
        timed_out=status == SandboxExecutionStatus.TIMEOUT,
        oom_killed=status == SandboxExecutionStatus.OOM_KILLED,
        duration_ms=100,
        stdout="",
        stderr="",
        stdout_truncated=False,
        stderr_truncated=False,
        outcomes=tuple(
            SandboxTestCaseOutcome(test_id=tid, outcome=out, duration_ms=10)
            for tid, out in outcomes
        ),
        container_name="fake-sbx",
        cleanup_succeeded=True,
        bundle_sha256=_SHA,
    )


def _setup_env(tmp_path: Path, *, round_number: int = 5, double_time: bool = True) -> AppContainer:
    db_url = f"sqlite:///{tmp_path / 'integration.db'}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="testing",
        database_url=db_url,
        staging_dir=str(tmp_path / "staging"),
        max_upload_bytes=32 * 1024,
        max_request_body_bytes=64 * 1024,
        max_uncompressed_bytes=128 * 1024,
        max_zip_file_bytes=64 * 1024,
    )
    built = build_container(settings, clock=FixedClock(_T0))
    assert isinstance(built.member_1_identity, MockIdentityAndTeamAdapter)
    for tid, role, status in (
        ("team-crew", TeamRole.CREWMATE, TeamStatus.ACTIVE),
        ("team-imp", TeamRole.IMPOSTOR, TeamStatus.ACTIVE),
        ("team-ghost", TeamRole.CREWMATE, TeamStatus.GHOST),
    ):
        built.member_1_identity.register_team(
            Team(
                team_id=tid,
                event_id="evt-2026",
                zone_id="zone-1",
                team_code=tid.upper(),
                team_name=tid,
                skill_tier=SkillTier.ADVANCED,
                role=role,
                status=status,
                ejected_in_round=2 if status == TeamStatus.GHOST else None,
                registered_at_utc=_T0,
            )
        )
        p_role = (
            PrincipalRole.TEAM_IMPOSTOR
            if role == TeamRole.IMPOSTOR
            else PrincipalRole.TEAM_CREWMATE
        )
        built.member_1_identity.register_session(
            f"tok-{tid}",
            AuthPrincipal(subject_id=f"p-{tid}", role=p_role, team_id=tid, zone_id="zone-1"),
        )

    assert isinstance(built.member_2_round, MockRoundLifecycleAdapter)
    built.member_2_round.register_round(
        GameRound(
            round_id="round-5",
            event_id="evt-2026",
            round_number=round_number,
            title="Final Showdown",
            phase=RoundPhase.ACTIVE_CODING,
            chaos_card=ChaosCard.DOUBLE_TIME if double_time else ChaosCard.NONE,
            is_double_time=double_time,
            started_at_utc=_T0,
            hard_stop_at_utc=_T0 + timedelta(minutes=22),
            voting_open_at_utc=_T0 + timedelta(minutes=27, seconds=30),
            voting_close_at_utc=_T0 + timedelta(minutes=29),
            round_end_at_utc=_T0 + timedelta(minutes=30),
        )
    )
    assert isinstance(built.member_3_sabotage, MockSabotageEventsAdapter)
    built.member_3_sabotage.add_event(
        SabotageEvent(
            sabotage_id="sab-1",
            event_id="evt-2026",
            round_id="round-5",
            zone_id="zone-1",
            impostor_team_id="team-imp",
            module_id=OrbitMartModule.BILLING,
            drop_window=DropWindow.W_04_00,
            tier=SabotageTier.CRITICAL,
            change_type=SabotageChangeType.WRONG_ROUNDING,
            heat=3,
            hidden_test_ids=("test_sab_1",),
            is_reactor=True,
            dropped_at_utc=_T0,
        )
    )
    assert isinstance(built.member_5_manifest, MockTestManifestAdapter)
    built.member_5_manifest.register_manifest(
        TestManifest(
            manifest_version="r5-v1",
            round_id="round-5",
            sha256=_SHA,
            modules=(OrbitMartModule.BILLING,),
            allowlist_paths=("orbit_mart/billing.py",),
            visible_test_ids=("test_vis_1",),
            hidden_test_ids=("test_org_1", "test_org_2a", "test_org_2b", "test_sab_1"),
            bugs=(
                BugMetadata(
                    bug_id="bug-org-1",
                    round_id="round-5",
                    module_id=OrbitMartModule.BILLING,
                    bug_kind=BugKind.ORGANIC,
                    severity=2,
                    hidden_test_ids=("test_org_1",),
                    is_double_time_marked=True,
                    title="Double Time organic bug",
                    manifest_sha256=_SHA,
                ),
                BugMetadata(
                    bug_id="bug-org-2",
                    round_id="round-5",
                    module_id=OrbitMartModule.BILLING,
                    bug_kind=BugKind.ORGANIC,
                    severity=1,
                    hidden_test_ids=("test_org_2a", "test_org_2b"),
                    title="Multi-test organic bug",
                    manifest_sha256=_SHA,
                ),
            ),
            double_time_test_id="test_org_1",
        )
    )
    return built


def test_end_to_end_crewmate_impostor_and_ghost_scoring(tmp_path: Path) -> None:
    built = _setup_env(tmp_path)
    assert isinstance(built.queue, DbQueueAdapter)
    try:
        # 3 runs: test_org_1 flaky (P, F, P -> PASS), test_org_2a PASS, test_org_2b FAIL (so
        # multi-test bug-org-2 is NOT marked fixed!), test_sab_1 PASS, test_vis_1 PASS.
        script = [
            _run_result(
                [
                    ("test_vis_1", TestOutcome.PASSED),
                    ("test_org_1", TestOutcome.PASSED),
                    ("test_org_2a", TestOutcome.PASSED),
                    ("test_org_2b", TestOutcome.FAILED),
                    ("test_sab_1", TestOutcome.PASSED),
                ]
            ),
            _run_result(
                [
                    ("test_vis_1", TestOutcome.PASSED),
                    ("test_org_1", TestOutcome.FAILED),
                    ("test_org_2a", TestOutcome.PASSED),
                    ("test_org_2b", TestOutcome.FAILED),
                    ("test_sab_1", TestOutcome.PASSED),
                ]
            ),
            _run_result(
                [
                    ("test_vis_1", TestOutcome.PASSED),
                    ("test_org_1", TestOutcome.PASSED),
                    ("test_org_2a", TestOutcome.PASSED),
                    ("test_org_2b", TestOutcome.FAILED),
                    ("test_sab_1", TestOutcome.PASSED),
                ]
            ),
        ]
        runner = _SequenceRunner(script)
        integration = ScoringIntegrationService(
            settings=built.settings,
            db=built.db,
            clock=built.clock,
            archive_store=built.archive_store,
            identity_port=built.member_1_identity,
            round_port=built.member_2_round,
            sabotage_port=built.member_3_sabotage,
            manifest_port=built.member_5_manifest,
            test_bundles=_FakeBundleProvider(),
            sandbox_runner=runner,
        )

        # Submit Crewmate, Impostor, and Ghost archives through Phase 6 SubmissionService.
        s_crew = built.submissions.submit_archive(
            session_token="tok-team-crew",
            round_id="round-5",
            source=SubmissionSource.SHIP_CLI_MANUAL,
            idempotency_key="e2e-crew-001",
            archive_bytes=_zip_bytes({"orbit_mart/billing.py": b"# crew\n"}),
        )
        s_imp = built.submissions.submit_archive(
            session_token="tok-team-imp",
            round_id="round-5",
            source=SubmissionSource.SHIP_CLI_MANUAL,
            idempotency_key="e2e-imp-001",
            archive_bytes=_zip_bytes({"orbit_mart/billing.py": b"# imp\n"}),
        )
        s_ghost = built.submissions.submit_archive(
            session_token="tok-team-ghost",
            round_id="round-5",
            source=SubmissionSource.SHIP_CLI_MANUAL,
            idempotency_key="e2e-ghost-001",
            archive_bytes=_zip_bytes({"orbit_mart/billing.py": b"# ghost\n"}),
        )

        contexts = {
            s_crew.submission.submission_id: IntegratedScoringContext(
                lint_result=LintCheckResult(lint_ran=True, new_lint_warnings=0),
                survived_round=True,
                sabotage_fixer_ranks_by_id={"sab-1": 1},
            ),
            s_imp.submission.submission_id: IntegratedScoringContext(
                survived_round=True,
                ejected_crewmate_count=1,
                impostor_sabotage_outcomes=(
                    ImpostorSabotageOutcome("sab-1", SabotageTier.CRITICAL, 5, 10, is_cascade=True),
                ),
            ),
            s_ghost.submission.submission_id: IntegratedScoringContext(
                lint_result=LintCheckResult(lint_ran=True, new_lint_warnings=0),
                survived_round=False,
                sabotage_fixer_ranks_by_id={"sab-1": 2},
            ),
        }

        # Wrap processor to capture the IntegratedScoringResult produced inside the worker.
        captured_results = {}
        base_processor = SandboxJobProcessor(integration, context_provider=contexts)

        class _CapturingProcessor:
            def process(self, job):  # type: ignore[no-untyped-def]
                res = integration.score_submission(
                    submission_id=job.submission_id,
                    job_id=job.job_id,
                    runs_required=job.runs_required,
                    context=contexts.get(job.submission_id),
                )
                captured_results[job.submission_id] = res
                _ = base_processor
                from amongus_m6.workers.scoring_worker import JobProcessingOutcome

                return JobProcessingOutcome(
                    succeeded=not (res.infra_failed or res.integrity_flagged),
                    score_transactions=res.transactions,
                    event_id=res.event_id,
                )

        # Crewmate, Impostor, and Ghost via full worker pool execution (Phase 8 + Phase 9 E2E):
        pool = ScoringWorkerPool(
            queue=built.queue,
            db=built.db,
            clock=built.clock,
            processor=_CapturingProcessor(),
            config=WorkerConfig(
                worker_count=1, poll_interval_seconds=0.02, reaper_interval_seconds=5
            ),
        )
        pool.start()
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            with built.db.read_session() as session:
                j1 = SubmissionRepository(session).get_job(s_crew.job.job_id)
                j2 = SubmissionRepository(session).get_job(s_imp.job.job_id)
                j3 = SubmissionRepository(session).get_job(s_ghost.job.job_id)
                if all(j is not None and j.status == JobStatus.COMPLETED for j in (j1, j2, j3)):
                    break
            time.sleep(0.02)
        pool.stop()

        crew_res = captured_results[s_crew.submission.submission_id]
        # Multi-test bug-org-2 had test_org_2a PASS & test_org_2b FAIL -> NOT marked fixed!
        assert crew_res.fixed_bug_ids == ("bug-org-1",)
        assert crew_res.unfixed_bug_ids == ("bug-org-2",)
        assert crew_res.runs_executed == 3

        with built.db.read_session() as session:
            ledger = ScoreLedgerRepository(session)
            # Crewmate:
            #   test_org_1 (sev 2 = 20) + DT (+20) + test_org_2a (sev 1 = 10)
            #   + sab-1 (+15) + first3 (+5) + visible (+5) + lint (+5) + survive (+5) = 85.00
            assert ledger.sum_team_points(event_id="evt-2026", team_id="team-crew") == Decimal(
                "85.00"
            )
            # Impostor:
            #   Critical 35 * 0.5 * 1.5 = 26.25 + survive 20 + ejection 15
            #   + 50% organic (test_org_1: 10 + DT 10, test_org_2a: 5 = 25) = 86.25
            assert ledger.sum_team_points(event_id="evt-2026", team_id="team-imp") == Decimal(
                "86.25"
            )
            # Ghost (literal policy):
            #   50% organic (test_org_1: 10 + DT 10, test_org_2a: 5 = 25)
            #   + 50% sab-1 (7.50) = 32.50
            assert ledger.sum_team_points(event_id="evt-2026", team_id="team-ghost") == Decimal(
                "32.50"
            )

            # Verify all 3 runs persisted with median run flagged.
            crew_tests = SubmissionRepository(session).list_test_results(
                s_crew.submission.submission_id
            )
            assert len(crew_tests) == 15  # 5 tests x 3 runs
            assert any(t.is_median_selected for t in crew_tests)
            chain = AuditService.verify_chain(session, event_id="evt-2026")
            assert chain.valid is True

        # Also verify independent Reactor check runs ONLY Reactor test without awarding bonuses.
        reactor_runner = _SequenceRunner([_run_result([("test_sab_1", TestOutcome.PASSED)])] * 3)
        reactor_service = ScoringIntegrationService(
            settings=built.settings,
            db=built.db,
            clock=built.clock,
            archive_store=built.archive_store,
            identity_port=built.member_1_identity,
            round_port=built.member_2_round,
            sabotage_port=built.member_3_sabotage,
            manifest_port=built.member_5_manifest,
            test_bundles=_FakeBundleProvider(),
            sandbox_runner=reactor_runner,
        )
        rx = reactor_service.run_reactor_fix_check(
            submission_id=s_crew.submission.submission_id,
            sabotage_id="sab-1",
            runs_required=3,
        )
        assert rx.passed is True
        assert rx.runs_executed == 3
        assert rx.median_outcomes == {"test_sab_1": TestOutcome.PASSED}
    finally:
        built.dispose()


def test_missing_metadata_integrity_error_and_infra_retry(tmp_path: Path) -> None:
    built = _setup_env(tmp_path)
    try:
        sub = built.submissions.submit_archive(
            session_token="tok-team-crew",
            round_id="round-5",
            source=SubmissionSource.SHIP_CLI_MANUAL,
            idempotency_key="edge-sub-001",
            archive_bytes=_zip_bytes({"orbit_mart/billing.py": b"# edge\n"}),
        )

        # 1) Integrity tamper run -> zero points, integrity_flagged=True, non-retryable.
        tampered = ScoringIntegrationService(
            settings=built.settings,
            db=built.db,
            clock=built.clock,
            archive_store=built.archive_store,
            identity_port=built.member_1_identity,
            round_port=built.member_2_round,
            sabotage_port=built.member_3_sabotage,
            manifest_port=built.member_5_manifest,
            test_bundles=_FakeBundleProvider(),
            sandbox_runner=_SequenceRunner(
                [_run_result([], status=SandboxExecutionStatus.INTEGRITY_ERROR)]
            ),
        )
        tamper_out = SandboxJobProcessor(tampered).process(sub.job)
        assert tamper_out.succeeded is False
        assert tamper_out.retryable is False
        assert tamper_out.error_code == "SANDBOX_INTEGRITY_ERROR"

        # 2) All runs infra error -> retryable!
        infra = ScoringIntegrationService(
            settings=built.settings,
            db=built.db,
            clock=built.clock,
            archive_store=built.archive_store,
            identity_port=built.member_1_identity,
            round_port=built.member_2_round,
            sabotage_port=built.member_3_sabotage,
            manifest_port=built.member_5_manifest,
            test_bundles=_FakeBundleProvider(),
            sandbox_runner=_SequenceRunner(
                [_run_result([], status=SandboxExecutionStatus.INFRA_ERROR)]
            ),
        )
        infra_out = SandboxJobProcessor(infra).process(sub.job)
        assert infra_out.succeeded is False
        assert infra_out.retryable is True

        # 3) Missing authoritative BugMetadata for declared hidden test -> fail closed!
        assert isinstance(built.member_5_manifest, MockTestManifestAdapter)
        built.member_5_manifest.register_manifest(
            TestManifest(
                manifest_version="r5-v2",
                round_id="round-5",
                sha256=_SHA,
                modules=(OrbitMartModule.BILLING,),
                allowlist_paths=("orbit_mart/billing.py",),
                hidden_test_ids=("test_untagged_mystery",),
                bugs=(),
            )
        )
        with pytest.raises(MissingBugMetadataError):
            infra.score_submission(submission_id=sub.submission.submission_id)
    finally:
        built.dispose()
