"""Pure voting tally, one-third floor, and bonus engine (zero FastAPI/Docker/DB imports).

Uses exact integer cross-multiplication (`top_votes * 3 >= total_valid_votes`) for the
one-third threshold and exact Decimal arithmetic for voting bonuses.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from amongus_m6.domain.contracts import Ballot, ScoreTransaction, VoteResult
from amongus_m6.domain.enums import (
    EjectionOutcome,
    LedgerSourceSystem,
    ScoringEventType,
    TeamRole,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import datetime

    from amongus_m6.domain.contracts import SabotageEvent

VOTE_CORRECT_IMPOSTOR_POINTS = Decimal("20.00")
VOTE_EVIDENCE_BONUS_POINTS = Decimal("5.00")


@dataclass(frozen=True, slots=True)
class VotingBonusPolicy:
    """Explicit policy flags for documented Module 4 voting-bonus nuances."""

    require_correct_impostor_for_evidence_bonus: bool = True
    award_bonuses_without_ejection: bool = True


def is_voting_window_open(
    *,
    now_utc: datetime,
    voting_open_at_utc: datetime,
    voting_close_at_utc: datetime,
) -> bool:
    """Return True iff server UTC time falls within [voting_open, voting_close)."""
    return voting_open_at_utc <= now_utc < voting_close_at_utc


def meets_one_third_floor(*, votes_for_candidate: int, total_valid_votes: int) -> bool:
    """Exact integer quorum check: `votes * 3 >= total_valid_votes` (zero float math)."""
    if total_valid_votes <= 0 or votes_for_candidate <= 0:
        return False
    return votes_for_candidate * 3 >= total_valid_votes


def tally_ballots(
    *,
    event_id: str,
    round_id: str,
    zone_id: str,
    ballots: Sequence[Ballot],
    tallied_at_utc: datetime,
) -> VoteResult:
    """Compute zone vote result enforcing Skip, tie, and exact one-third floor rules."""
    skip_votes = 0
    counts: dict[str, int] = {}

    for ballot in sorted(ballots, key=lambda b: b.ballot_id):
        if ballot.is_skip:
            skip_votes += 1
        elif ballot.suspect_team_id is not None:
            counts[ballot.suspect_team_id] = counts.get(ballot.suspect_team_id, 0) + 1

    total_valid = skip_votes + sum(counts.values())
    if total_valid == 0:
        return VoteResult(
            event_id=event_id,
            round_id=round_id,
            zone_id=zone_id,
            total_valid_votes=0,
            skip_votes=0,
            vote_counts_by_team={},
            one_third_threshold_met=False,
            outcome=EjectionOutcome.NO_QUORUM,
            selected_team_id=None,
            tallied_at_utc=tallied_at_utc,
        )

    max_team_votes = max(counts.values(), default=0)
    top_votes = max(skip_votes, max_team_votes)
    threshold_met = meets_one_third_floor(
        votes_for_candidate=top_votes,
        total_valid_votes=total_valid,
    )

    if skip_votes > max_team_votes:
        outcome = EjectionOutcome.SKIP_LED
        selected_team_id: str | None = None
    else:
        leading_teams = sorted(tid for tid, count in counts.items() if count == max_team_votes)
        if skip_votes == max_team_votes or len(leading_teams) > 1:
            outcome = EjectionOutcome.TIE
            selected_team_id = None
        elif not threshold_met:
            outcome = EjectionOutcome.NO_QUORUM
            selected_team_id = None
        else:
            outcome = EjectionOutcome.CANDIDATE_SELECTED
            selected_team_id = leading_teams[0]

    return VoteResult(
        event_id=event_id,
        round_id=round_id,
        zone_id=zone_id,
        total_valid_votes=total_valid,
        skip_votes=skip_votes,
        vote_counts_by_team=dict(sorted(counts.items())),
        one_third_threshold_met=threshold_met,
        outcome=outcome,
        selected_team_id=selected_team_id,
        tallied_at_utc=tallied_at_utc,
    )


def _vote_tx_idempotency_key(
    *,
    event_id: str,
    round_id: str,
    voter_team_id: str,
    event_type: ScoringEventType,
) -> str:
    canonical = f"{event_id}\x1f{round_id}\x1f{voter_team_id}\x1f{event_type.value}"
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:40]
    return f"vt:{digest}"


def calculate_voting_bonuses(
    *,
    event_id: str,
    round_id: str,
    ballots: Sequence[Ballot],
    team_roles: Mapping[str, TeamRole],
    round_sabotages: Sequence[SabotageEvent],
    ejected_team_id: str | None,
    created_at_utc: datetime,
    policy: VotingBonusPolicy | None = None,
    actor_id: str = "voting-engine",
) -> tuple[ScoreTransaction, ...]:
    """Compute idempotent +20 correct-Impostor and +5 evidence-bonus transactions."""
    cfg = policy or VotingBonusPolicy()
    real_sabotages = [s for s in round_sabotages if not s.is_red_herring]
    transactions: list[ScoreTransaction] = []

    for ballot in sorted(ballots, key=lambda b: b.voter_team_id):
        if ballot.is_skip or ballot.suspect_team_id is None:
            continue

        suspect_id = ballot.suspect_team_id
        suspect_role = team_roles.get(suspect_id)
        voted_true_impostor = suspect_role == TeamRole.IMPOSTOR
        if not cfg.award_bonuses_without_ejection and suspect_id != ejected_team_id:
            continue

        if voted_true_impostor:
            idem = _vote_tx_idempotency_key(
                event_id=event_id,
                round_id=round_id,
                voter_team_id=ballot.voter_team_id,
                event_type=ScoringEventType.VOTE_CORRECT_IMPOSTOR,
            )
            tx_digest = hashlib.sha256(idem.encode("utf-8")).hexdigest()[:32]
            transactions.append(
                ScoreTransaction(
                    transaction_id=f"tx-{tx_digest}",
                    event_id=event_id,
                    round_id=round_id,
                    team_id=ballot.voter_team_id,
                    event_type=ScoringEventType.VOTE_CORRECT_IMPOSTOR,
                    source_system=LedgerSourceSystem.MEMBER_6_VOTING,
                    points_delta=VOTE_CORRECT_IMPOSTOR_POINTS,
                    reason=f"Correctly voted Impostor team '{suspect_id}' in {round_id}",
                    actor_id=actor_id,
                    reference_id=ballot.ballot_id,
                    idempotency_key=idem,
                    created_at_utc=created_at_utc,
                )
            )

        evidence_eligible = (
            voted_true_impostor if cfg.require_correct_impostor_for_evidence_bonus else True
        )
        if (
            evidence_eligible
            and ballot.module_id is not None
            and ballot.drop_window is not None
            and any(
                sab.impostor_team_id == suspect_id
                and sab.zone_id == ballot.zone_id
                and sab.module_id == ballot.module_id
                and sab.drop_window == ballot.drop_window
                for sab in real_sabotages
            )
        ):
            ev_idem = _vote_tx_idempotency_key(
                event_id=event_id,
                round_id=round_id,
                voter_team_id=ballot.voter_team_id,
                event_type=ScoringEventType.VOTE_EVIDENCE_BONUS,
            )
            ev_digest = hashlib.sha256(ev_idem.encode("utf-8")).hexdigest()[:32]
            transactions.append(
                ScoreTransaction(
                    transaction_id=f"tx-{ev_digest}",
                    event_id=event_id,
                    round_id=round_id,
                    team_id=ballot.voter_team_id,
                    event_type=ScoringEventType.VOTE_EVIDENCE_BONUS,
                    source_system=LedgerSourceSystem.MEMBER_6_VOTING,
                    points_delta=VOTE_EVIDENCE_BONUS_POINTS,
                    reason=(
                        f"Evidence bonus: matched module '{ballot.module_id.value}' and "
                        f"window '{ballot.drop_window.value}' in {round_id}"
                    ),
                    actor_id=actor_id,
                    reference_id=ballot.ballot_id,
                    idempotency_key=ev_idem,
                    created_at_utc=created_at_utc,
                )
            )

    return tuple(transactions)
