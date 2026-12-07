"""The round clock: absolute timestamps, a time scale, pause support. Pure, no I/O."""
from dataclasses import dataclass
from typing import Optional

from . import config


@dataclass(frozen=True)
class RoundClock:
    started_at: Optional[float] = None  # server epoch seconds when the round began
    paused_total: float = 0.0  # real seconds spent paused so far
    paused_at: Optional[float] = None  # set while paused
    scale: float = 1.0  # round seconds per real second

    def round_time(self, now):
        """Round seconds elapsed, frozen while paused, capped at the round length."""
        if self.started_at is None:
            return 0.0
        until = self.paused_at if self.paused_at is not None else now
        real = max(0.0, until - self.started_at - self.paused_total)
        return min(real * self.scale, float(config.ROUND_SECONDS))

    def real_time_of(self, round_seconds):
        """Server epoch at which `round_seconds` will be reached (ignores future pauses)."""
        if self.started_at is None:
            return None
        return self.started_at + self.paused_total + round_seconds / self.scale


def phase_at(round_seconds):
    for name, start, end in config.PHASES:
        if start <= round_seconds < end:
            return name
    return "ended" if round_seconds >= config.ROUND_SECONDS else "live"


def windows_passed(round_seconds):
    """How many of the three drop windows have opened (0-3)."""
    return sum(1 for moment in config.DROP_WINDOWS if round_seconds >= moment)


def next_window(round_seconds):
    """(window number 1-3, round second) of the next drop window, or None once all have dropped."""
    for number, moment in enumerate(config.DROP_WINDOWS, start=1):
        if round_seconds < moment:
            return number, moment
    return None


def window_label(window):
    """'between minute 4 and minute 9' for window 2; window 1 opens at the start of the round."""
    ends = [m // 60 for m in config.DROP_WINDOWS]
    starts = [0] + ends[:-1]
    return "between minute %d and minute %d" % (starts[window - 1], ends[window - 1])


def mmss(round_seconds):
    seconds = int(round_seconds)
    return "%02d:%02d" % (seconds // 60, seconds % 60)
