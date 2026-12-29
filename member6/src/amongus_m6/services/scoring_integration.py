"""End-to-end scoring integration connecting submissions, sandbox, median, engine, and ledger."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from amongus_m6.core.errors import NotFoundError
from amongus_m6.domain.contracts import BugMetadata, ScoreTransaction, TestResult
from amongus_m6.domain.enums import (
    BugKind,
    SubmissionStatus,
    TeamRole,
    TeamStatus,
    TestOutcome,
    TestVisibility,
)
from amongus_m6.domain.scoring import (
    ImpostorSabotageOutcome,
    MissingBugMetadataError,
    RoundScoreBreakdown,
    SabotageFixClaim,
    ScoreCalculationInput,
    ScoringPolicy,
    calculate_round_score,
    to_score_transactions,
)
from amongus_m6.domain.scoring.median import MedianRunAggregation, aggregate_median_of_three
from amongus_m6.repositories.submission_repo import SubmissionRepository
from amongus_m6.sandbox.bundle_builder import SandboxBundle, build_sandbox_bundle
from amongus_m6.sandbox.docker_runner import generate_result_nonce
from amongus_m6.sandbox.lint_checker import LintCheckerPort, WarningKey
from amongus_m6.sandbox.lint_checker import LintCheckResult as LintCheckResult
from amongus_m6.sandbox.models import SandboxExecutionResult, SandboxExecutionStatus
from amongus_m6.sandbox.zip_validator import ZipValidationLimits
from amongus_m6.workers.scoring_worker import JobProcessingOutcome

if TYPE_CHECKING:
    from collections.abc import Mapping

    from amongus_m6.core.clock import Clock
    from amongus_m6.core.config import Settings
    from amongus_m6.db.session import DatabaseManager
    from amongus_m6.domain.contracts import SubmissionJob
    from amongus_m6.integrations.ports import (
        IdentityAndTeamPort,
        RoundLifecyclePort,
        SabotageEventsPort,
        TestManifestPort,
    )
    from amongus_m6.sandbox.staging import SubmissionArchiveStore


class BundleExecutorPort(Protocol):
    """Port implemented by DockerSandboxRunner (or deterministic mock runner in tests)."""

    def execute_bundle(
        self,
        bundle: SandboxBundle,
        *,
        result_nonce: str,
    ) -> SandboxExecutionResult:
        """Execute one validated tar bundle inside an isolated container."""
        ...


class PristineTestBundleProvider(Protocol):
    """Provides pristine worker-owned test files for a round or Reactor check."""

    def get_round_tests(self, round_id: str) -> Mapping[str, bytes]:
        """Return `{relative_py_path: file_bytes}` for visible + hidden tests."""
        ...

    def get_reactor_tests(self, round_id: str, sabotage_id: str) -> Mapping[str, bytes]:
        """Return pristine hidden test files for one specific Reactor Meltdown."""
        ...


@dataclass(frozen=True, slots=True)
class IntegratedScoringContext:
    """External authoritative context supplied at scoring time (round end / worker run)."""

    lint_result: LintCheckResult = field(default_factory=LintCheckResult)
    baseline_archive_bytes: bytes | None = None
    baseline_warnings: Mapping[WarningKey, int] | None = None
    survived_round: bool = False
    sabotage_fixer_ranks_by_id: Mapping[str, int] | None = None
    impostor_sabotage_outcomes: tuple[ImpostorSabotageOutcome, ...] = ()
    ejected_crewmate_count: int = 0


@dataclass(frozen=True, slots=True)
class IntegratedScoringResult:
    """Complete auditable scoring breakdown for one submission."""

    submission_id: str
    job_id: str | None
    event_id: str
    round_id: str
    team_id: str
    role: TeamRole
    team_status: TeamStatus
    runs_executed: int
    median_run_number: int
    passed_tests: tuple[str, ...]
    failed_tests: tuple[str, ...]
    missing_tests: tuple[str, ...]
    fixed_bug_ids: tuple[str, ...]
    unfixed_bug_ids: tuple[str, ...]
    breakdown: RoundScoreBreakdown
    transactions: tuple[ScoreTransaction, ...]
    integrity_flagged: bool
    infra_failed: bool


@dataclass(frozen=True, slots=True)
class ReactorCheckResult:
    """Independent on-demand Reactor Meltdown check outcome (does not score organic/bonuses)."""

    submission_id: str
    round_id: str
    sabotage_id: str
    runs_executed: int
    passed: bool
    integrity_flagged: bool
    infra_failed: bool
    median_outcomes: dict[str, TestOutcome]


def _normalize_test_id(test_id: str) -> str:
    return test_id.strip().lstrip("./")


def _extract_run_outcomes(
    exec_result: SandboxExecutionResult,
    expected_test_ids: tuple[str, ...],
) -> tuple[dict[str, TestOutcome] | None, str | None]:
    """Map one sandbox execution result to per-test outcomes or an error flag."""
    if exec_result.status == SandboxExecutionStatus.INTEGRITY_ERROR:
        return None, "integrity"
    if exec_result.status == SandboxExecutionStatus.INFRA_ERROR:
        return None, "infra"
    if exec_result.status == SandboxExecutionStatus.TIMEOUT:
        return dict.fromkeys(expected_test_ids, TestOutcome.TIMEOUT), None
    if exec_result.status == SandboxExecutionStatus.OOM_KILLED:
        return dict.fromkeys(expected_test_ids, TestOutcome.ERROR), None

    mapped: dict[str, TestOutcome] = {}
    for outcome in exec_result.outcomes:
        mapped[_normalize_test_id(outcome.test_id)] = outcome.outcome
    return mapped, None


def _build_bug_metadata_map(bugs: tuple[BugMetadata, ...]) -> dict[str, BugMetadata]:
    """Map authoritative BugMetadata by normalized hidden_test_id (never inferred from names)."""
    by_test: dict[str, BugMetadata] = {}
    for bug in bugs:
        for tid in bug.hidden_test_ids:
            norm = _normalize_test_id(tid)
            if norm in by_test and by_test[norm].bug_id != bug.bug_id:
                raise ValueError(f"Conflicting authoritative BugMetadata mapping for test '{norm}'")
            by_test[norm] = bug
    return by_test


def _classify_bugs(
    bugs: tuple[BugMetadata, ...],
    median_outcomes: Mapping[str, TestOutcome],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Mark a bug fixed ONLY when ALL of its authoritative hidden_test_ids exist and PASSED."""
    fixed: list[str] = []
    unfixed: list[str] = []
    for bug in sorted(bugs, key=lambda b: b.bug_id):
        if bug.bug_kind == BugKind.RED_HERRING:
            continue
        if bug.hidden_test_ids and all(
            median_outcomes.get(_normalize_test_id(tid)) == TestOutcome.PASSED
            for tid in bug.hidden_test_ids
        ):
            fixed.append(bug.bug_id)
        else:
            unfixed.append(bug.bug_id)
    return tuple(fixed), tuple(unfixed)


class ScoringIntegrationService:
    """Connects SubmissionArchiveStore, TestManifestPort, SandboxRunner, Median, and Scoring."""

    def __init__(
        self,
        *,
        settings: Settings,
        db: DatabaseManager,
        clock: Clock,
        archive_store: SubmissionArchiveStore,
        identity_port: IdentityAndTeamPort,
        round_port: RoundLifecyclePort,
        sabotage_port: SabotageEventsPort,
        manifest_port: TestManifestPort,
        test_bundles: PristineTestBundleProvider,
        sandbox_runner: BundleExecutorPort,
        lint_checker: LintCheckerPort | None = None,
        policy: ScoringPolicy | None = None,
    ) -> None:
        self._settings = settings
        self._db = db
        self._clock = clock
        self._archive_store = archive_store
        self._identity = identity_port
        self._rounds = round_port
        self._sabotages = sabotage_port
        self._manifests = manifest_port
        self._test_bundles = test_bundles
        self._runner = sandbox_runner
        self._lint_checker = lint_checker
        self._policy = policy or ScoringPolicy()

    def _run_n_times(
        self,
        *,
        archive_bytes: bytes,
        allowlist_paths: tuple[str, ...],
        pristine_tests: Mapping[str, bytes],
        expected_test_ids: tuple[str, ...],
        runs_required: int,
    ) -> tuple[
        list[dict[str, TestOutcome]],
        list[SandboxExecutionResult],
        int,
        int,
    ]:
        zip_limits = ZipValidationLimits(
            max_compressed_bytes=self._settings.max_upload_bytes,
            max_uncompressed_bytes=self._settings.max_uncompressed_bytes,
            max_file_bytes=self._settings.max_zip_file_bytes,
            max_entries=self._settings.max_zip_entries,
            max_compression_ratio=self._settings.max_zip_compression_ratio,
        )
        run_maps: list[dict[str, TestOutcome]] = []
        raw_results: list[SandboxExecutionResult] = []
        integrity_errors = 0
        infra_errors = 0

        for _ in range(runs_required):
            nonce = generate_result_nonce()
            bundle = build_sandbox_bundle(
                archive_bytes=archive_bytes,
                allowlist_paths=allowlist_paths,
                pristine_tests=pristine_tests,
                result_nonce=nonce,
                timeout_seconds=self._settings.sandbox_timeout_seconds,
                limits=zip_limits,
            )
            result = self._runner.execute_bundle(bundle, result_nonce=nonce)
            raw_results.append(result)
            mapped, flag = _extract_run_outcomes(result, expected_test_ids)
            if flag == "integrity":
                integrity_errors += 1
                break
            if flag == "infra":
                infra_errors += 1
                continue
            if mapped is not None:
                run_maps.append(mapped)

        return run_maps, raw_results, integrity_errors, infra_errors

    def _persist_test_results(
        self,
        *,
        submission_id: str,
        raw_results: list[SandboxExecutionResult],
        aggregation: MedianRunAggregation,
        visible_set: frozenset[str],
        bug_by_test: Mapping[str, BugMetadata],
    ) -> None:
        with self._db.write_transaction() as session:
            repo = SubmissionRepository(session)
            for run_idx, exec_res in enumerate(raw_results, start=1):
                is_median = run_idx == aggregation.median_run_number
                seen_ids: set[str] = set()
                for outcome in exec_res.outcomes:
                    norm_id = _normalize_test_id(outcome.test_id)
                    if norm_id in seen_ids:
                        continue
                    seen_ids.add(norm_id)
                    bug = bug_by_test.get(norm_id)
                    visibility = (
                        TestVisibility.VISIBLE
                        if norm_id in visible_set
                        else TestVisibility.REACTOR_HIDDEN
                        if bug is not None and bug.bug_kind == BugKind.REACTOR
                        else TestVisibility.HIDDEN
                    )
                    repo.add_test_result(
                        TestResult(
                            submission_id=submission_id,
                            test_id=norm_id,
                            visibility=visibility,
                            bug_id=bug.bug_id if bug is not None else None,
                            run_number=run_idx,
                            outcome=outcome.outcome,
                            duration_ms=outcome.duration_ms,
                            is_median_selected=is_median,
                            is_double_time_marked=bug.is_double_time_marked if bug else False,
                        )
                    )

    def score_submission(
        self,
        *,
        submission_id: str,
        job_id: str | None = None,
        runs_required: int = 3,
        context: IntegratedScoringContext | None = None,
    ) -> IntegratedScoringResult:
        """Load submission, manifest, and metadata; run 3x; aggregate median; score & persist."""
        ctx = context or IntegratedScoringContext()
        with self._db.read_session() as session:
            submission = SubmissionRepository(session).get_submission(submission_id)
        if submission is None:
            raise NotFoundError(f"Submission '{submission_id}' not found.")

        team = self._identity.get_team(submission.team_id)
        if team is None:
            raise NotFoundError(f"Team '{submission.team_id}' not found.")

        game_round = self._rounds.get_round(submission.round_id)
        if game_round is None:
            raise NotFoundError(f"Round '{submission.round_id}' not found.")

        manifest = self._manifests.get_manifest(submission.round_id)
        if manifest is None:
            raise NotFoundError(f"Test manifest for round '{submission.round_id}' not found.")

        bugs = self._manifests.list_bugs(submission.round_id)
        bug_by_test = _build_bug_metadata_map(bugs)

        hidden_ids = tuple(sorted({_normalize_test_id(t) for t in manifest.hidden_test_ids}))
        visible_ids = tuple(sorted({_normalize_test_id(t) for t in manifest.visible_test_ids}))
        visible_set = frozenset(visible_ids)
        expected_ids = tuple(sorted(set(hidden_ids) | set(visible_ids)))

        # Require authoritative BugMetadata for every declared non-sabotage hidden test.
        sabotages = self._sabotages.list_round_sabotages(
            submission.round_id,
            zone_id=team.zone_id,
        )
        sabotage_test_ids = {
            _normalize_test_id(t)
            for sab in sabotages
            if not sab.is_red_herring
            for t in sab.hidden_test_ids
        }
        for hid in hidden_ids:
            if hid not in sabotage_test_ids and hid not in bug_by_test:
                raise MissingBugMetadataError(
                    f"Missing authoritative BugMetadata for hidden test '{hid}' "
                    f"in round '{submission.round_id}'."
                )

        archive_bytes = self._archive_store.read_archive(
            event_id=submission.event_id,
            round_id=submission.round_id,
            submission_id=submission.submission_id,
            max_bytes=self._settings.max_upload_bytes,
        )
        pristine_tests = self._test_bundles.get_round_tests(submission.round_id)

        run_maps, raw_results, integrity_errors, infra_errors = self._run_n_times(
            archive_bytes=archive_bytes,
            allowlist_paths=manifest.allowlist_paths,
            pristine_tests=pristine_tests,
            expected_test_ids=expected_ids,
            runs_required=runs_required,
        )

        # Transient infra failures (all runs errored without integrity breach) -> retryable!
        if not run_maps and integrity_errors == 0 and infra_errors > 0:
            empty_breakdown = calculate_round_score(
                ScoreCalculationInput(
                    event_id=submission.event_id,
                    round_id=submission.round_id,
                    round_number=game_round.round_number,
                    team_id=team.team_id,
                    role=team.role,
                    team_status=TeamStatus.DISQUALIFIED,
                )
            )
            return IntegratedScoringResult(
                submission_id=submission.submission_id,
                job_id=job_id,
                event_id=submission.event_id,
                round_id=submission.round_id,
                team_id=team.team_id,
                role=team.role,
                team_status=team.status,
                runs_executed=len(raw_results),
                median_run_number=0,
                passed_tests=(),
                failed_tests=(),
                missing_tests=expected_ids,
                fixed_bug_ids=(),
                unfixed_bug_ids=tuple(sorted(b.bug_id for b in bugs)),
                breakdown=empty_breakdown,
                transactions=(),
                integrity_flagged=False,
                infra_failed=True,
            )

        aggregation = aggregate_median_of_three(
            run_maps,
            expected_test_ids=expected_ids,
            integrity_error_runs=integrity_errors,
        )
        self._persist_test_results(
            submission_id=submission.submission_id,
            raw_results=raw_results,
            aggregation=aggregation,
            visible_set=visible_set,
            bug_by_test=bug_by_test,
        )

        if aggregation.has_integrity_error:
            zero_breakdown = calculate_round_score(
                ScoreCalculationInput(
                    event_id=submission.event_id,
                    round_id=submission.round_id,
                    round_number=game_round.round_number,
                    team_id=team.team_id,
                    role=team.role,
                    team_status=TeamStatus.DISQUALIFIED,
                )
            )
            return IntegratedScoringResult(
                submission_id=submission.submission_id,
                job_id=job_id,
                event_id=submission.event_id,
                round_id=submission.round_id,
                team_id=team.team_id,
                role=team.role,
                team_status=team.status,
                runs_executed=aggregation.runs_count,
                median_run_number=aggregation.median_run_number,
                passed_tests=(),
                failed_tests=expected_ids,
                missing_tests=(),
                fixed_bug_ids=(),
                unfixed_bug_ids=tuple(sorted(b.bug_id for b in bugs)),
                breakdown=zero_breakdown,
                transactions=(),
                integrity_flagged=True,
                infra_failed=False,
            )

        observed_ids = {tid for run in run_maps for tid in run}
        missing_tests = tuple(sorted(tid for tid in expected_ids if tid not in observed_ids))
        passed_tests = tuple(
            sorted(
                tid
                for tid in expected_ids
                if tid not in missing_tests
                and aggregation.outcome_by_test_id.get(tid) == TestOutcome.PASSED
            )
        )
        failed_tests = tuple(
            sorted(
                tid
                for tid in expected_ids
                if tid not in missing_tests
                and aggregation.outcome_by_test_id.get(tid) != TestOutcome.PASSED
            )
        )

        fixed_bug_ids, unfixed_bug_ids = _classify_bugs(bugs, aggregation.outcome_by_test_id)

        # Organic passed tests exclude sabotage tests (preventing double-scoring).
        passed_organic_ids = tuple(
            tid
            for tid in passed_tests
            if tid in bug_by_test
            and bug_by_test[tid].bug_kind == BugKind.ORGANIC
            and tid not in sabotage_test_ids
        )
        visible_passed_count = sum(1 for tid in visible_ids if tid in passed_tests)

        rank_lookup = ctx.sabotage_fixer_ranks_by_id or {}
        sabotage_claims: list[SabotageFixClaim] = []
        for sab in sabotages:
            if sab.is_red_herring:
                continue
            sab_tests = tuple(_normalize_test_id(t) for t in sab.hidden_test_ids)
            sab_passed = bool(sab_tests) and all(
                tid not in missing_tests
                and aggregation.outcome_by_test_id.get(tid) == TestOutcome.PASSED
                for tid in sab_tests
            )
            dt_marked = any(
                bug_by_test[tid].is_double_time_marked for tid in sab_tests if tid in bug_by_test
            )
            sabotage_claims.append(
                SabotageFixClaim(
                    sabotage_id=sab.sabotage_id,
                    passed=sab_passed,
                    is_red_herring=False,
                    fixer_rank_in_zone=rank_lookup.get(sab.sabotage_id),
                    is_double_time_marked=dt_marked,
                )
            )

        effective_lint = ctx.lint_result
        if not effective_lint.lint_ran and self._lint_checker is not None:
            zip_limits = ZipValidationLimits(
                max_compressed_bytes=self._settings.max_upload_bytes,
                max_uncompressed_bytes=self._settings.max_uncompressed_bytes,
                max_file_bytes=self._settings.max_zip_file_bytes,
                max_entries=self._settings.max_zip_entries,
                max_compression_ratio=self._settings.max_zip_compression_ratio,
            )
            effective_lint = self._lint_checker.check_submission(
                archive_bytes=archive_bytes,
                allowlist_paths=manifest.allowlist_paths,
                baseline_archive_bytes=ctx.baseline_archive_bytes,
                baseline_warnings=ctx.baseline_warnings,
                limits=zip_limits,
            )

        breakdown = calculate_round_score(
            ScoreCalculationInput(
                event_id=submission.event_id,
                round_id=submission.round_id,
                round_number=game_round.round_number,
                team_id=team.team_id,
                role=team.role,
                team_status=team.status,
                passed_organic_test_ids=passed_organic_ids,
                bug_metadata_by_test_id=bug_by_test,
                sabotage_claims=tuple(sabotage_claims),
                impostor_sabotage_outcomes=ctx.impostor_sabotage_outcomes,
                visible_tests_total=len(visible_ids),
                visible_tests_passed=visible_passed_count,
                lint_ran=effective_lint.lint_ran,
                new_lint_warnings=effective_lint.new_lint_warnings,
                survived_round=ctx.survived_round,
                ejected_crewmate_count=ctx.ejected_crewmate_count,
                is_double_time_active=game_round.is_double_time,
            ),
            policy=self._policy,
        )
        transactions = to_score_transactions(
            breakdown,
            created_at_utc=self._clock.now_utc(),
            actor_id="scoring-integration",
        )
        return IntegratedScoringResult(
            submission_id=submission.submission_id,
            job_id=job_id,
            event_id=submission.event_id,
            round_id=submission.round_id,
            team_id=team.team_id,
            role=team.role,
            team_status=team.status,
            runs_executed=aggregation.runs_count,
            median_run_number=aggregation.median_run_number,
            passed_tests=passed_tests,
            failed_tests=failed_tests,
            missing_tests=missing_tests,
            fixed_bug_ids=fixed_bug_ids,
            unfixed_bug_ids=unfixed_bug_ids,
            breakdown=breakdown,
            transactions=transactions,
            integrity_flagged=False,
            infra_failed=False,
        )

    def run_reactor_fix_check(
        self,
        *,
        submission_id: str,
        sabotage_id: str,
        runs_required: int = 3,
    ) -> ReactorCheckResult:
        """Execute an independent Reactor Meltdown hidden-test check (no organic/bonus scoring)."""
        with self._db.read_session() as session:
            submission = SubmissionRepository(session).get_submission(submission_id)
        if submission is None:
            raise NotFoundError(f"Submission '{submission_id}' not found.")

        manifest = self._manifests.get_manifest(submission.round_id)
        if manifest is None:
            raise NotFoundError(f"Test manifest for round '{submission.round_id}' not found.")

        sabotages = self._sabotages.list_round_sabotages(submission.round_id)
        target = next((s for s in sabotages if s.sabotage_id == sabotage_id and s.is_reactor), None)
        if target is None:
            raise NotFoundError(f"Reactor sabotage '{sabotage_id}' not found.")

        expected = tuple(sorted({_normalize_test_id(t) for t in target.hidden_test_ids}))
        archive_bytes = self._archive_store.read_archive(
            event_id=submission.event_id,
            round_id=submission.round_id,
            submission_id=submission.submission_id,
            max_bytes=self._settings.max_upload_bytes,
        )
        reactor_tests = self._test_bundles.get_reactor_tests(submission.round_id, sabotage_id)

        run_maps, raw_results, integrity_errors, infra_errors = self._run_n_times(
            archive_bytes=archive_bytes,
            allowlist_paths=manifest.allowlist_paths,
            pristine_tests=reactor_tests,
            expected_test_ids=expected,
            runs_required=runs_required,
        )
        if not run_maps and integrity_errors == 0 and infra_errors > 0:
            return ReactorCheckResult(
                submission_id=submission_id,
                round_id=submission.round_id,
                sabotage_id=sabotage_id,
                runs_executed=len(raw_results),
                passed=False,
                integrity_flagged=False,
                infra_failed=True,
                median_outcomes={},
            )

        agg = aggregate_median_of_three(
            run_maps,
            expected_test_ids=expected,
            integrity_error_runs=integrity_errors,
        )
        all_passed = (
            not agg.has_integrity_error
            and bool(expected)
            and all(agg.outcome_by_test_id.get(tid) == TestOutcome.PASSED for tid in expected)
        )
        return ReactorCheckResult(
            submission_id=submission_id,
            round_id=submission.round_id,
            sabotage_id=sabotage_id,
            runs_executed=agg.runs_count,
            passed=all_passed,
            integrity_flagged=agg.has_integrity_error,
            infra_failed=False,
            median_outcomes=agg.outcome_by_test_id,
        )


class SandboxJobProcessor:
    """Adapter connecting ScoringIntegrationService to Phase 8's ScoringWorkerPool."""

    def __init__(
        self,
        integration: ScoringIntegrationService,
        *,
        context_provider: Mapping[str, IntegratedScoringContext] | None = None,
    ) -> None:
        self._integration = integration
        self._contexts = context_provider or {}

    def process(self, job: SubmissionJob) -> JobProcessingOutcome:
        ctx = self._contexts.get(job.submission_id, IntegratedScoringContext())
        res = self._integration.score_submission(
            submission_id=job.submission_id,
            job_id=job.job_id,
            runs_required=job.runs_required,
            context=ctx,
        )
        if res.infra_failed:
            return JobProcessingOutcome(
                succeeded=False,
                retryable=True,
                error_code="SANDBOX_INFRA_ERROR",
            )
        if res.integrity_flagged:
            return JobProcessingOutcome(
                succeeded=False,
                retryable=False,
                error_code="SANDBOX_INTEGRITY_ERROR",
            )
        return JobProcessingOutcome(
            succeeded=True,
            submission_status=SubmissionStatus.COMPLETED,
            score_transactions=res.transactions,
            event_id=res.event_id,
        )
