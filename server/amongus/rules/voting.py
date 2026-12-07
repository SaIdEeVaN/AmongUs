"""Vote rule: plurality with a floor. Most votes wins, provided it holds at least one third of
the valid votes. A tie for most votes means no ejection. Skip is a valid vote but cannot eject.

Over 50% would let a bloc of four Impostor teams block every ejection (Crew would need 7 of 8
votes); plurality with a floor removes that.
"""
from collections import Counter
from dataclasses import dataclass, field

from .. import config


@dataclass
class Tally:
    ejected: object = None  # team id or None
    reason: str = "no_votes"  # ejected | tie | floor | skip | no_votes
    valid: int = 0
    skips: int = 0
    counts: dict = field(default_factory=dict)
    top: int = 0

    def as_dict(self):
        return {"ejected": self.ejected, "reason": self.reason, "valid": self.valid, "skips": self.skips,
                "counts": dict(sorted(self.counts.items())), "top": self.top}


def tally(ballots):
    """ballots: iterable of (voter, target) where target is a team id or None for skip.

    Callers pass only ballots from teams allowed to vote (ejected teams cannot vote).
    """
    ballots = list(ballots)
    skips = sum(1 for _voter, target in ballots if target is None)
    counts = Counter(target for _voter, target in ballots if target is not None)
    result = Tally(valid=len(ballots), skips=skips, counts=dict(counts))
    if not ballots:
        return result
    top = max(counts.values(), default=0)
    result.top = top
    leaders = [team for team, votes in counts.items() if votes == top]
    if top == 0 or skips >= top:
        result.reason = "skip" if skips > top or top == 0 else "tie"
        return result
    if len(leaders) > 1:
        result.reason = "tie"
        return result
    if top * config.VOTE_FLOOR_DENOMINATOR < result.valid * config.VOTE_FLOOR_NUMERATOR:
        result.reason = "floor"
        return result
    result.ejected = leaders[0]
    result.reason = "ejected"
    return result
