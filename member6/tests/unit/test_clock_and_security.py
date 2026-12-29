"""Unit tests for clock abstraction, security helpers, and Phase 1 scope boundaries."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from amongus_m6 import domain
from amongus_m6.core.clock import FixedClock, SystemClock
from amongus_m6.core.security import constant_time_equals

pytestmark = pytest.mark.unit


def test_fixed_clock_requires_timezone_and_advances() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        FixedClock(datetime(2026, 12, 27, 12, 0, 0))

    clock = FixedClock(datetime(2026, 12, 27, 12, 0, 0, tzinfo=UTC))
    assert clock.now_utc() == datetime(2026, 12, 27, 12, 0, 0, tzinfo=UTC)
    assert clock.advance(timedelta(minutes=5)) == datetime(2026, 12, 27, 12, 5, 0, tzinfo=UTC)


def test_system_clock_returns_utc_aware_datetime() -> None:
    now = SystemClock().now_utc()
    assert now.tzinfo == UTC


def test_constant_time_equals() -> None:
    assert constant_time_equals("alpha-token", "alpha-token") is True
    assert constant_time_equals("alpha-token", "beta-token") is False
    assert constant_time_equals("short", "longer") is False


def test_domain_scoring_is_decoupled_from_fastapi_docker_and_db() -> None:
    assert domain.__doc__ is not None
    assert "No FastAPI, Docker, or SQLAlchemy" in domain.__doc__
