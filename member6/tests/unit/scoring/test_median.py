"""Unit tests for per-test median-of-three aggregation and boundary conditions."""

from __future__ import annotations

import pytest

from amongus_m6.domain.enums import TestOutcome
from amongus_m6.domain.scoring import ScoringRuleError, aggregate_median_of_three

pytestmark = pytest.mark.unit


def test_median_of_three_majority_pass_and_flaky_resolution() -> None:
    agg = aggregate_median_of_three(
        [
            {
                "t_stable": TestOutcome.PASSED,
                "t_flaky_pass": TestOutcome.PASSED,
                "t_flaky_fail": TestOutcome.PASSED,
            },
            {
                "t_stable": TestOutcome.PASSED,
                "t_flaky_pass": TestOutcome.FAILED,
                "t_flaky_fail": TestOutcome.FAILED,
            },
            {
                "t_stable": TestOutcome.PASSED,
                "t_flaky_pass": TestOutcome.PASSED,
                "t_flaky_fail": TestOutcome.TIMEOUT,
            },
        ]
    )
    assert agg.runs_count == 3
    assert agg.has_integrity_error is False
    assert agg.outcome_by_test_id["t_stable"] == TestOutcome.PASSED
    assert agg.outcome_by_test_id["t_flaky_pass"] == TestOutcome.PASSED  # 2/3 passed
    assert (
        agg.outcome_by_test_id["t_flaky_fail"] == TestOutcome.TIMEOUT
    )  # 1/3 passed; tie TIMEOUT < FAILED
    assert agg.per_run_passed_counts == (3, 1, 2)
    assert agg.median_run_number == 3  # sorted passed counts: (1, r2), (2, r3), (3, r1)


def test_missing_test_treated_as_error_not_passed() -> None:
    agg = aggregate_median_of_three(
        [{"t_a": TestOutcome.PASSED}, {}, {}],
        expected_test_ids=("t_a", "t_missing"),
    )
    assert agg.outcome_by_test_id["t_a"] == TestOutcome.ERROR  # 1 pass, 2 missing/error
    assert agg.outcome_by_test_id["t_missing"] == TestOutcome.ERROR


def test_integrity_error_propagates_to_all_tests() -> None:
    agg = aggregate_median_of_three(
        [{"t_a": TestOutcome.PASSED}],
        expected_test_ids=("t_a", "t_b"),
        integrity_error_runs=1,
    )
    assert agg.has_integrity_error is True
    assert agg.outcome_by_test_id == {
        "t_a": TestOutcome.INTEGRITY_ERROR,
        "t_b": TestOutcome.INTEGRITY_ERROR,
    }


def test_empty_runs_rejected() -> None:
    with pytest.raises(ScoringRuleError, match="At least one sandbox run"):
        aggregate_median_of_three([])
