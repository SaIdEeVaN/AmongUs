"""Injectable UTC clock abstraction for deterministic time checks and tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    """Protocol providing the current timezone-aware UTC timestamp."""

    def now_utc(self) -> datetime:
        """Return the current time in UTC."""
        ...


class SystemClock:
    """Production clock backed by system UTC time."""

    def now_utc(self) -> datetime:
        return datetime.now(UTC)


class FixedClock:
    """Deterministic clock for unit and integration testing."""

    def __init__(self, initial: datetime) -> None:
        if initial.tzinfo is None:
            raise ValueError("FixedClock requires a timezone-aware datetime")
        self._current = initial.astimezone(UTC)

    def now_utc(self) -> datetime:
        return self._current

    def advance(self, delta: timedelta) -> datetime:
        self._current += delta
        return self._current
