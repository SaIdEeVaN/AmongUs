"""Per-test median-of-three aggregation (pure Python — zero FastAPI, Docker, or DB imports).

For binary pass/fail across 3 runs, the mathematical median equals majority pass
(`passed_count * 2 > total_runs`, i.e. at least 2 of 3 runs PASSED). Exact integer
cross-multiplication avoids floating-point rounding.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from amongus_m6.domain.enums import TestOutcome
from amongus_m6.domain.scoring.scoring_rules import ScoringRuleError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

# Deterministic tie-break priority when selecting a non-pass median outcome.
_NON_PASS_PRIORITY: dict[TestOutcome, int] = {
    TestOutcome.INTEGRITY_ERROR: 0,
    TestOutcome.TIMEOUT: 1,
    TestOutcome.ERROR: 2,
    TestOutcome.FAILED: 3,
    TestOutcome.SKIPPED: 4,
}


@dataclass(frozen=True, slots=True)
class MedianRunAggregation:
    """Deterministic aggregate of N (normally 3) sandbox test runs."""

    runs_count: int
    median_run_number: int  # 1-indexed representative run whose passed count is the median
    outcome_by_test_id: dict[str, TestOutcome]
    per_run_passed_counts: tuple[int, ...]
    has_integrity_error: bool


def aggregate_median_of_three(
    runs: Sequence[Mapping[str, TestOutcome]],
    *,
    expected_test_ids: Sequence[str] = (),
    integrity_error_runs: int = 0,
) -> MedianRunAggregation:
    """Aggregate multiple sandbox runs using consistent per-test median (majority pass)."""
    if not runs and integrity_error_runs == 0:
        raise ScoringRuleError("At least one sandbox run is required for median aggregation")

    has_integrity = integrity_error_runs > 0 or any(
        outcome == TestOutcome.INTEGRITY_ERROR for run in runs for outcome in run.values()
    )

    total_runs = len(runs)
    all_test_ids = sorted(set(expected_test_ids) | {test_id for run in runs for test_id in run})

    if has_integrity:
        return MedianRunAggregation(
            runs_count=total_runs + integrity_error_runs,
            median_run_number=1,
            outcome_by_test_id=dict.fromkeys(all_test_ids, TestOutcome.INTEGRITY_ERROR),
            per_run_passed_counts=tuple(0 for _ in runs),
            has_integrity_error=True,
        )

    outcome_by_test_id: dict[str, TestOutcome] = {}
    for test_id in all_test_ids:
        observed = [run.get(test_id, TestOutcome.ERROR) for run in runs]
        passed_count = sum(1 for item in observed if item == TestOutcome.PASSED)
        # Exact integer median threshold for binary pass: strictly more than half passed.
        if passed_count * 2 > total_runs:
            outcome_by_test_id[test_id] = TestOutcome.PASSED
        else:
            non_pass = [item for item in observed if item != TestOutcome.PASSED]
            counts = Counter(non_pass)
            # Pick highest frequency, tie-broken deterministically by _NON_PASS_PRIORITY.
            winner = min(
                counts.keys(),
                key=lambda o: (-counts[o], _NON_PASS_PRIORITY.get(o, 99)),
            )
            outcome_by_test_id[test_id] = winner

    per_run_passed = tuple(
        sum(1 for outcome in run.values() if outcome == TestOutcome.PASSED) for run in runs
    )
    ranked_runs = sorted(
        ((passed, idx + 1) for idx, passed in enumerate(per_run_passed)),
        key=lambda pair: (pair[0], pair[1]),
    )
    median_run_number = ranked_runs[len(ranked_runs) // 2][1]

    return MedianRunAggregation(
        runs_count=total_runs,
        median_run_number=median_run_number,
        outcome_by_test_id=outcome_by_test_id,
        per_run_passed_counts=per_run_passed,
        has_integrity_error=False,
    )
