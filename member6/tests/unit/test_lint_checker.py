"""Unit & integration tests for static Ruff lint-baseline verification pipeline."""

from __future__ import annotations

import io
import subprocess
import zipfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.container import build_container
from amongus_m6.domain.contracts import BugMetadata, GameRound, Submission, Team
from amongus_m6.domain.enums import (
    BugKind,
    ChaosCard,
    OrbitMartModule,
    RoundPhase,
    ScoringEventType,
    SkillTier,
    SubmissionSource,
    SubmissionStatus,
    TeamRole,
    TeamStatus,
    TestOutcome,
)
from amongus_m6.integrations.ports import TestManifest
from amongus_m6.repositories.submission_repo import SubmissionRepository
from amongus_m6.sandbox.lint_checker import LintCheckResult, RuffLintChecker
from amongus_m6.sandbox.models import (
    SandboxExecutionResult,
    SandboxExecutionStatus,
    SandboxTestCaseOutcome,
)
from amongus_m6.services.scoring_integration import (
    IntegratedScoringContext,
    ScoringIntegrationService,
)

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

    from amongus_m6.sandbox.bundle_builder import SandboxBundle

_ALLOWLIST = ("orbit_mart/billing.py",)
_T0 = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)


def _zip_source(code: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("orbit_mart/billing.py", code.encode("utf-8"))
    return buf.getvalue()


def test_ruff_lint_checker_clean_and_multiset_diff() -> None:
    checker = RuffLintChecker(timeout_seconds=10)
    clean_zip = _zip_source("def add(a: int, b: int) -> int:\n    return a + b\n")
    res_clean = checker.check_submission(archive_bytes=clean_zip, allowlist_paths=_ALLOWLIST)
    assert res_clean == LintCheckResult(lint_ran=True, new_lint_warnings=0)

    # Baseline has 1 unused import (`os`).
    baseline_zip = _zip_source("import os\n\ndef add(a: int, b: int) -> int:\n    return a + b\n")
    res_same = checker.check_submission(
        archive_bytes=baseline_zip,
        allowlist_paths=_ALLOWLIST,
        baseline_archive_bytes=baseline_zip,
    )
    assert res_same == LintCheckResult(lint_ran=True, new_lint_warnings=0)

    # Fix `os` unused import, BUT introduce `sys` unused import -> MUST still report 1 new warning!
    substituted_zip = _zip_source(
        "import sys\n\ndef add(a: int, b: int) -> int:\n    return a + b\n"
    )
    res_sub = checker.check_submission(
        archive_bytes=substituted_zip,
        allowlist_paths=_ALLOWLIST,
        baseline_archive_bytes=baseline_zip,
    )
    assert res_sub == LintCheckResult(lint_ran=True, new_lint_warnings=1)

    # Precomputed baseline_warnings mapping suppresses the matching warning.
    res_pre = checker.check_submission(
        archive_bytes=baseline_zip,
        allowlist_paths=_ALLOWLIST,
        baseline_warnings={("orbit_mart/billing.py", "F401", "`os` imported but unused"): 1},
    )
    assert res_pre == LintCheckResult(lint_ran=True, new_lint_warnings=0)


def test_ruff_lint_checker_fails_closed_when_missing_or_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive = _zip_source("def add(a, b):\n    return a + b\n")
    missing = RuffLintChecker(ruff_binary="/nonexistent/definitely-missing-ruff")
    assert missing.check_submission(
        archive_bytes=archive, allowlist_paths=_ALLOWLIST
    ) == LintCheckResult(lint_ran=False, new_lint_warnings=0)

    def _boom(*_args: object, **_kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd=["ruff"], timeout=1)

    monkeypatch.setattr(subprocess, "run", _boom)
    timed = RuffLintChecker(timeout_seconds=1)
    assert timed.check_submission(
        archive_bytes=archive, allowlist_paths=_ALLOWLIST
    ) == LintCheckResult(lint_ran=False, new_lint_warnings=0)


class _StubBundleProvider:
    def get_round_tests(self, round_id: str) -> dict[str, bytes]:
        _ = round_id
        return {"test_vis.py": b"def test_ok(): assert True\n"}

    def get_reactor_tests(self, round_id: str, sabotage_id: str) -> dict[str, bytes]:
        _ = (round_id, sabotage_id)
        return {}


class _StubExecutor:
    def execute_bundle(self, bundle: SandboxBundle, *, result_nonce: str) -> SandboxExecutionResult:
        _ = result_nonce
        return SandboxExecutionResult(
            status=SandboxExecutionStatus.COMPLETED,
            exit_code=0,
            timed_out=False,
            oom_killed=False,
            duration_ms=10,
            stdout="",
            stderr="",
            stdout_truncated=False,
            stderr_truncated=False,
            outcomes=(
                SandboxTestCaseOutcome("tests/test_vis.py::test_ok", TestOutcome.PASSED, 5),
                SandboxTestCaseOutcome("tests/test_hid.py::test_h", TestOutcome.PASSED, 5),
            ),
            container_name="mock-lint",
            cleanup_succeeded=True,
            bundle_sha256=bundle.bundle_sha256,
        )


def test_scoring_integration_runs_lint_checker_pipeline(tmp_path: Path) -> None:
    from pathlib import Path as _Path

    from alembic import command
    from alembic.config import Config

    db_url = f"sqlite:///{tmp_path / 'lint_int.db'}"
    cfg_a = Config(str(_Path(__file__).resolve().parents[2] / "alembic.ini"))
    cfg_a.set_main_option(
        "script_location", str(_Path(__file__).resolve().parents[2] / "migrations")
    )
    cfg_a.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg_a, "head")

    settings = Settings(  # type: ignore[call-arg]
        _env_file=None,
        app_env="testing",
        database_url=db_url,
        staging_dir=str(tmp_path / "staging"),
    )
    container = build_container(settings, clock=FixedClock(_T0))
    try:
        team = Team(
            team_id="team-lint",
            event_id="evt-lint",
            zone_id="zone-1",
            team_code="TL1",
            team_name="Team Lint",
            skill_tier=SkillTier.BEGINNER,
            role=TeamRole.CREWMATE,
            status=TeamStatus.ACTIVE,
            registered_at_utc=_T0,
        )
        rnd = GameRound(
            round_id="rnd-1",
            event_id="evt-lint",
            round_number=1,
            title="R1",
            phase=RoundPhase.ACTIVE_CODING,
            chaos_card=ChaosCard.NONE,
            started_at_utc=_T0,
            hard_stop_at_utc=_T0 + timedelta(minutes=22),
            voting_open_at_utc=_T0 + timedelta(minutes=27, seconds=30),
            voting_close_at_utc=_T0 + timedelta(minutes=29),
            round_end_at_utc=_T0 + timedelta(minutes=30),
        )
        container.member_1_identity.register_team(team)  # type: ignore[attr-defined]
        container.member_2_round.register_round(rnd)  # type: ignore[attr-defined]
        container.member_5_manifest.register_manifest(  # type: ignore[attr-defined]
            TestManifest(
                round_id="rnd-1",
                manifest_version="v1",
                sha256="a" * 64,
                allowlist_paths=_ALLOWLIST,
                visible_test_ids=("tests/test_vis.py::test_ok",),
                hidden_test_ids=("tests/test_hid.py::test_h",),
                modules=(OrbitMartModule.BILLING,),
                bugs=(
                    BugMetadata(
                        bug_id="bug-1",
                        round_id="rnd-1",
                        module_id=OrbitMartModule.BILLING,
                        bug_kind=BugKind.ORGANIC,
                        severity=1,
                        title="Bug",
                        hidden_test_ids=("tests/test_hid.py::test_h",),
                        manifest_sha256="a" * 64,
                    ),
                ),
            )
        )

        clean_zip = _zip_source("def add(a: int, b: int) -> int:\n    return a + b\n")
        dirty_zip = _zip_source("import sys\n\ndef add(a: int, b: int) -> int:\n    return a + b\n")
        baseline_zip = _zip_source("def add(a: int, b: int) -> int:\n    return a + b\n")

        container.archive_store.save_archive(
            event_id="evt-lint",
            round_id="rnd-1",
            submission_id="sub-clean",
            archive_bytes=clean_zip,
        )
        container.archive_store.save_archive(
            event_id="evt-lint",
            round_id="rnd-1",
            submission_id="sub-dirty",
            archive_bytes=dirty_zip,
        )
        with container.db.write_transaction() as session:
            repo = SubmissionRepository(session)
            for idx, sid in enumerate(("sub-clean", "sub-dirty"), start=1):
                repo.create_submission(
                    Submission(
                        submission_id=sid,
                        event_id="evt-lint",
                        round_id="rnd-1",
                        team_id="team-lint",
                        zone_id="zone-1",
                        source=SubmissionSource.TEAM_PORTAL,
                        status=SubmissionStatus.QUEUED,
                        archive_sha256="b" * 64,
                        compressed_bytes=len(clean_zip),
                        uncompressed_bytes=len(clean_zip) * 2,
                        file_count=1,
                        manifest_version="v1",
                        idempotency_key=f"idem-{sid}",
                        received_at_utc=_T0,
                        server_sequence=idx,
                    )
                )

        svc = ScoringIntegrationService(
            settings=settings,
            db=container.db,
            clock=FixedClock(_T0),
            archive_store=container.archive_store,
            identity_port=container.member_1_identity,
            round_port=container.member_2_round,
            sabotage_port=container.member_3_sabotage,
            manifest_port=container.member_5_manifest,
            test_bundles=_StubBundleProvider(),
            sandbox_runner=_StubExecutor(),
            lint_checker=RuffLintChecker(timeout_seconds=10),
        )
        clean_res = svc.score_submission(
            submission_id="sub-clean",
            runs_required=1,
            context=IntegratedScoringContext(baseline_archive_bytes=baseline_zip),
        )
        dirty_res = svc.score_submission(
            submission_id="sub-dirty",
            runs_required=1,
            context=IntegratedScoringContext(baseline_archive_bytes=baseline_zip),
        )

        clean_lint = [
            it.points_delta
            for it in clean_res.breakdown.items
            if it.event_type == ScoringEventType.LINT_CLEAN
        ]
        dirty_lint = [
            it.points_delta
            for it in dirty_res.breakdown.items
            if it.event_type == ScoringEventType.LINT_CLEAN
        ]
        assert clean_lint == [Decimal("5.00")]
        assert dirty_lint == []
    finally:
        container.dispose()
