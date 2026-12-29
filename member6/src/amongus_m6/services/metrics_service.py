"""Loads persisted team tie-break metrics from submissions, test results, and ledger rows."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from amongus_m6.domain.enums import ScoringEventType, SubmissionStatus, TestOutcome, TestVisibility
from amongus_m6.domain.rankings import TeamTieBreakMetrics
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.repositories.submission_repo import SubmissionRepository

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from sqlalchemy.orm import Session

    from amongus_m6.domain.contracts import ScoreTransaction, Team
    from amongus_m6.integrations.ports import RoundLifecyclePort

_ZERO = Decimal("0.00")
_ZERO_SHARE = Decimal("0.000000")
_EXCLUDED_FINAL_STATUSES = frozenset(
    {SubmissionStatus.CANCELLED.value, SubmissionStatus.FAILED.value}
)


def _count_passed_hidden_tests(
    test_rows: Sequence[tuple[str, str, str, bool, str, bool, str | None]],
) -> dict[str, int]:
    """Count distinct hidden tests passing per submission, honoring judge overrides."""
    # Per (submission_id, test_id): judge override beats median-selected run.
    effective_by_key: dict[tuple[str, str], str] = {}
    overridden_keys: set[tuple[str, str]] = set()

    for sub_id, test_id, visibility, is_median, outcome, overridden, override_outcome in test_rows:
        if visibility != TestVisibility.HIDDEN.value:
            continue
        key = (sub_id, test_id)
        if overridden and override_outcome is not None:
            overridden_keys.add(key)
            effective_by_key[key] = override_outcome
        elif key not in overridden_keys and is_median:
            effective_by_key[key] = outcome

    counts: dict[str, int] = {}
    for (sub_id, _test_id), final_outcome in effective_by_key.items():
        if final_outcome == TestOutcome.PASSED.value:
            counts[sub_id] = counts.get(sub_id, 0) + 1
    return counts


def load_event_tie_break_metrics(
    session: Session,
    *,
    event_id: str,
    teams: Sequence[Team],
    round_port: RoundLifecyclePort | None = None,
    transactions: Sequence[ScoreTransaction] | None = None,
) -> dict[str, TeamTieBreakMetrics]:
    """Compute exact persisted tie-break metrics without regex-parsing prose reason fields.

    Note: `total_survival_share` remains `Decimal("0.000000")` until Member 3 supplies
    authoritative per-sabotage survival shares or a dedicated column/table is agreed.
    """
    txs = (
        ScoreLedgerRepository(session).list_event_transactions(event_id=event_id)
        if transactions is None
        else transactions
    )
    tx_by_id = {tx.transaction_id: tx for tx in txs}

    # Attribute reversals/voids to the originating transaction so net values reflect corrections.
    survival_net: dict[tuple[str, str], Decimal] = {}
    hint_net: dict[str, Decimal] = {}
    hint_team: dict[str, str] = {}

    for tx in txs:
        if tx.event_type == ScoringEventType.IMPOSTOR_ROUND_SURVIVAL and tx.round_id is not None:
            key = (tx.team_id, tx.round_id)
            survival_net[key] = survival_net.get(key, _ZERO) + tx.points_delta
        elif tx.event_type == ScoringEventType.HINT_TOKEN_COST:
            hint_net[tx.transaction_id] = hint_net.get(tx.transaction_id, _ZERO) + tx.points_delta
            hint_team[tx.transaction_id] = tx.team_id

    for tx in txs:
        if tx.reverses_transaction_id is None:
            continue
        origin = tx_by_id.get(tx.reverses_transaction_id)
        if origin is None:
            continue
        if (
            origin.event_type == ScoringEventType.IMPOSTOR_ROUND_SURVIVAL
            and origin.round_id is not None
        ):
            key = (origin.team_id, origin.round_id)
            survival_net[key] = survival_net.get(key, _ZERO) + tx.points_delta
        elif origin.event_type == ScoringEventType.HINT_TOKEN_COST:
            hint_net[origin.transaction_id] = (
                hint_net.get(origin.transaction_id, _ZERO) + tx.points_delta
            )

    rounds_survived_by_team: dict[str, int] = {}
    for (team_id, _round_id), net in survival_net.items():
        if net > _ZERO:
            rounds_survived_by_team[team_id] = rounds_survived_by_team.get(team_id, 0) + 1

    paid_hints_by_team: dict[str, int] = {}
    for tx_id, net in hint_net.items():
        if net < _ZERO:
            tid = hint_team[tx_id]
            paid_hints_by_team[tid] = paid_hints_by_team.get(tid, 0) + 1

    sub_repo = SubmissionRepository(session)
    sub_rows = sub_repo.list_event_submission_rows(event_id=event_id)

    final_sub_at: dict[str, datetime] = {}
    completed_non_reactor: list[tuple[str, str, str, datetime, int]] = []
    candidate_round_ids: set[str] = set()

    for sub_id, round_id, team_id, status, is_reactor, received_at, server_seq in sub_rows:
        if is_reactor:
            continue
        if status not in _EXCLUDED_FINAL_STATUSES:
            prev = final_sub_at.get(team_id)
            if prev is None or received_at > prev:
                final_sub_at[team_id] = received_at
        if status == SubmissionStatus.COMPLETED.value:
            completed_non_reactor.append((sub_id, round_id, team_id, received_at, server_seq))
            candidate_round_ids.add(round_id)

    # Identify Round 5 strictly via Member 2 round metadata (never by string-matching round IDs).
    r5_round_ids: set[str] = set()
    if round_port is not None and candidate_round_ids:
        for rid in candidate_round_ids:
            game_round = round_port.get_round(rid)
            if game_round is not None and game_round.round_number == 5:
                r5_round_ids.add(rid)

    latest_r5_sub: dict[str, tuple[datetime, int, str]] = {}
    if r5_round_ids:
        for sub_id, round_id, team_id, received_at, server_seq in completed_non_reactor:
            if round_id not in r5_round_ids:
                continue
            rank_key = (received_at, server_seq)
            current = latest_r5_sub.get(team_id)
            if current is None or rank_key > (current[0], current[1]):
                latest_r5_sub[team_id] = (received_at, server_seq, sub_id)

    r5_sub_ids = tuple(entry[2] for entry in latest_r5_sub.values())
    passed_hidden_by_sub = (
        _count_passed_hidden_tests(sub_repo.list_test_results_for_submissions(r5_sub_ids))
        if r5_sub_ids
        else {}
    )

    metrics: dict[str, TeamTieBreakMetrics] = {}
    for team in teams:
        tid = team.team_id
        r5_entry = latest_r5_sub.get(tid)
        r5_passed = passed_hidden_by_sub.get(r5_entry[2], 0) if r5_entry is not None else 0
        metrics[tid] = TeamTieBreakMetrics(
            round_5_hidden_tests_passed=r5_passed,
            hint_tokens_used=max(team.hint_tokens_used, paid_hints_by_team.get(tid, 0)),
            final_submission_at_utc=final_sub_at.get(tid),
            rounds_survived=rounds_survived_by_team.get(tid, 0),
            total_survival_share=_ZERO_SHARE,
        )
    return metrics
