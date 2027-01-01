"""Pure leaderboard, tie-break, zone aggregation, and pagination engine.

Zero FastAPI, Docker, or SQLAlchemy imports. Uses exact Decimal arithmetic and
never invents cross-role tie-break rules: unresolved ties (same-role identical
keys or cross-role equal points) are flagged `PENDING_JUDGE`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Literal

from amongus_m6.domain.enums import TeamRole, TieBreakStatus

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from amongus_m6.domain.contracts import ScoreTransaction, Team

_POINTS_QUANT = Decimal("0.01")
_MISSING_SUBMIT_SENTINEL = datetime.max.replace(tzinfo=UTC)
ZoneAggregationMethod = Literal["sum", "average"]


@dataclass(frozen=True, slots=True)
class TeamTieBreakMetrics:
    """Supplemental tie-break metrics gathered from submissions, Member 1, and Member 2/3."""

    round_5_hidden_tests_passed: int = 0
    hint_tokens_used: int = 0
    final_submission_at_utc: datetime | None = None
    rounds_survived: int = 0
    total_survival_share: Decimal = Decimal("0.000000")


@dataclass(frozen=True, slots=True)
class JudgeTieBreakRuling:
    """Explicit judge decision resolving a remaining tie with mandatory reason."""

    ordered_team_ids: tuple[str, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class ComputedTeamStanding:
    """Deterministic team leaderboard entry prior to anti-spoiler projection."""

    rank: int
    team_id: str
    team_name: str
    zone_id: str
    role: TeamRole
    total_points: Decimal
    round_points: dict[str | None, Decimal]
    tie_break_status: TieBreakStatus
    tie_break_reason: str | None
    round_5_hidden_tests_passed: int
    hint_tokens_used: int
    final_submission_at_utc: datetime | None
    rounds_survived: int
    total_survival_share: Decimal


@dataclass(frozen=True, slots=True)
class ZoneStanding:
    """Aggregated zone leaderboard row."""

    rank: int
    zone_id: str
    team_count: int
    aggregate_points: Decimal
    aggregation_method: ZoneAggregationMethod


@dataclass(frozen=True, slots=True)
class PageSlice:
    """Generic pagination slice metadata."""

    total: int
    page: int
    page_size: int
    has_next: bool


def _role_group(role: TeamRole) -> Literal["crew", "impostor"]:
    # Detective scores and breaks ties as Crewmate.
    return "impostor" if role == TeamRole.IMPOSTOR else "crew"


def aggregate_score_rows(
    rows: Sequence[tuple[str, str, str | None, Decimal]],
) -> tuple[dict[str, Decimal], dict[str, dict[str | None, Decimal]]]:
    """Sum `(transaction_id, team_id, round_id, points_delta)` rows without double counting."""
    seen_tx_ids: set[str] = set()
    raw_totals: dict[str, Decimal] = {}
    raw_by_round: dict[str, dict[str | None, Decimal]] = {}
    zero = Decimal("0.00")

    for tx_id, team_id, round_id, delta in rows:
        if tx_id in seen_tx_ids:
            continue
        seen_tx_ids.add(tx_id)
        raw_totals[team_id] = raw_totals.get(team_id, zero) + delta
        team_rounds = raw_by_round.setdefault(team_id, {})
        team_rounds[round_id] = team_rounds.get(round_id, zero) + delta

    totals = {
        tid: val.quantize(_POINTS_QUANT, rounding=ROUND_HALF_UP) for tid, val in raw_totals.items()
    }
    by_round = {
        tid: {rid: val.quantize(_POINTS_QUANT, rounding=ROUND_HALF_UP) for rid, val in rmap.items()}
        for tid, rmap in raw_by_round.items()
    }
    return totals, by_round


def aggregate_team_scores(
    transactions: Sequence[ScoreTransaction],
) -> tuple[dict[str, Decimal], dict[str, dict[str | None, Decimal]]]:
    """Sum immutable ledger transactions per team & per round, deduplicating by transaction_id."""
    return aggregate_score_rows(
        [(tx.transaction_id, tx.team_id, tx.round_id, tx.points_delta) for tx in transactions]
    )


def _same_role_tie_key(role: TeamRole, metrics: TeamTieBreakMetrics) -> tuple[object, ...]:
    if _role_group(role) == "impostor":
        return (
            -metrics.rounds_survived,
            -metrics.total_survival_share,
        )
    # Crewmate & Detective: R5 hidden tests desc, fewer hints asc, earlier final submission asc.
    missing_ts = 1 if metrics.final_submission_at_utc is None else 0
    ts_value = (
        metrics.final_submission_at_utc.astimezone(UTC)
        if metrics.final_submission_at_utc is not None
        else _MISSING_SUBMIT_SENTINEL
    )
    return (
        -metrics.round_5_hidden_tests_passed,
        metrics.hint_tokens_used,
        missing_ts,
        ts_value,
    )


def _exact_comparison_signature(
    role: TeamRole,
    total_points: Decimal,
    metrics: TeamTieBreakMetrics,
) -> tuple[object, ...]:
    """Signature defining whether two teams are truly still tied after automatic rules."""
    if _role_group(role) == "impostor":
        return (
            total_points,
            "impostor",
            metrics.rounds_survived,
            metrics.total_survival_share,
        )
    return (
        total_points,
        "crew",
        metrics.round_5_hidden_tests_passed,
        metrics.hint_tokens_used,
        metrics.final_submission_at_utc,
    )


def _sort_tied_point_group(
    group: list[tuple[Team, Decimal, dict[str | None, Decimal], TeamTieBreakMetrics]],
    judge_rulings: Sequence[JudgeTieBreakRuling],
) -> list[
    tuple[
        Team,
        Decimal,
        dict[str | None, Decimal],
        TeamTieBreakMetrics,
        int,
        TieBreakStatus,
        str | None,
    ]
]:
    """Order teams sharing identical `total_points`, flagging unresolved ties for judges."""
    if len(group) == 1:
        t, pts, rnd, m = group[0]
        return [(t, pts, rnd, m, 0, TieBreakStatus.RESOLVED, None)]

    # Check if an explicit judge ruling covers all teams in this tied group.
    group_ids = {entry[0].team_id for entry in group}
    for ruling in judge_rulings:
        ruling_set = set(ruling.ordered_team_ids)
        if group_ids.issubset(ruling_set):
            pos = {tid: idx for idx, tid in enumerate(ruling.ordered_team_ids)}
            ordered = sorted(group, key=lambda e: pos[e[0].team_id])
            return [
                (t, pts, rnd, m, idx, TieBreakStatus.JUDGE_RESOLVED, ruling.reason)
                for idx, (t, pts, rnd, m) in enumerate(ordered)
            ]

    role_groups = {_role_group(entry[0].role) for entry in group}
    if len(role_groups) > 1:
        # Cross-role tie on total_points: spec defines no cross-role rule -> flag for judges.
        ordered = sorted(group, key=lambda e: e[0].team_id)
        return [
            (t, pts, rnd, m, 0, TieBreakStatus.PENDING_JUDGE, None) for t, pts, rnd, m in ordered
        ]

    # Single role group: apply official role-specific tie-break chain deterministically.
    ordered = sorted(
        group,
        key=lambda e: (*_same_role_tie_key(e[0].role, e[3]), e[0].team_id),
    )
    sig_counts: dict[tuple[object, ...], int] = {}
    for t, pts, _, m in ordered:
        sig = _exact_comparison_signature(t.role, pts, m)
        sig_counts[sig] = sig_counts.get(sig, 0) + 1

    # Assign sub-ranks (dense offset inside equal total_points) so equal sigs share rank.
    result: list[
        tuple[
            Team,
            Decimal,
            dict[str | None, Decimal],
            TeamTieBreakMetrics,
            int,
            TieBreakStatus,
            str | None,
        ]
    ] = []
    current_offset = 0
    prev_sig: tuple[object, ...] | None = None
    for idx, (t, pts, rnd, m) in enumerate(ordered):
        sig = _exact_comparison_signature(t.role, pts, m)
        if prev_sig is not None and sig != prev_sig:
            current_offset = idx
        prev_sig = sig
        status = TieBreakStatus.PENDING_JUDGE if sig_counts[sig] > 1 else TieBreakStatus.RESOLVED
        result.append((t, pts, rnd, m, current_offset, status, None))
    return result


def rank_teams_from_rows(
    *,
    teams: Sequence[Team],
    score_rows: Sequence[tuple[str, str, str | None, Decimal]],
    metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
    judge_rulings: Sequence[JudgeTieBreakRuling] = (),
    zone_id: str | None = None,
) -> tuple[ComputedTeamStanding, ...]:
    """Compute deduplicated, tie-broken team standings from lightweight score tuples."""
    totals, by_round = aggregate_score_rows(score_rows)
    return _rank_with_totals(
        teams=teams,
        totals=totals,
        by_round=by_round,
        metrics_by_team=metrics_by_team,
        judge_rulings=judge_rulings,
        zone_id=zone_id,
    )


def rank_teams(
    *,
    teams: Sequence[Team],
    transactions: Sequence[ScoreTransaction],
    metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
    judge_rulings: Sequence[JudgeTieBreakRuling] = (),
    zone_id: str | None = None,
) -> tuple[ComputedTeamStanding, ...]:
    """Compute deduplicated, tie-broken team standings for global or single-zone views."""
    totals, by_round = aggregate_team_scores(transactions)
    return _rank_with_totals(
        teams=teams,
        totals=totals,
        by_round=by_round,
        metrics_by_team=metrics_by_team,
        judge_rulings=judge_rulings,
        zone_id=zone_id,
    )


def _rank_with_totals(
    *,
    teams: Sequence[Team],
    totals: Mapping[str, Decimal],
    by_round: Mapping[str, Mapping[str | None, Decimal]],
    metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None,
    judge_rulings: Sequence[JudgeTieBreakRuling],
    zone_id: str | None,
) -> tuple[ComputedTeamStanding, ...]:
    # Deduplicate teams by team_id so duplicate roster entries can never double-appear.
    unique_teams: dict[str, Team] = {}
    for team in teams:
        if zone_id is not None and team.zone_id != zone_id:
            continue
        unique_teams.setdefault(team.team_id, team)

    metrics_map = metrics_by_team or {}

    # Group by exact total_points descending.
    grouped: dict[
        Decimal, list[tuple[Team, Decimal, dict[str | None, Decimal], TeamTieBreakMetrics]]
    ] = {}
    for team in unique_teams.values():
        pts = totals.get(team.team_id, Decimal("0.00"))
        rnd = dict(by_round.get(team.team_id, {}))
        base_metrics = metrics_map.get(team.team_id, TeamTieBreakMetrics())
        # Authoritative hint token count from Team if metrics omitted hints.
        effective_metrics = TeamTieBreakMetrics(
            round_5_hidden_tests_passed=base_metrics.round_5_hidden_tests_passed,
            hint_tokens_used=max(base_metrics.hint_tokens_used, team.hint_tokens_used),
            final_submission_at_utc=base_metrics.final_submission_at_utc,
            rounds_survived=base_metrics.rounds_survived,
            total_survival_share=base_metrics.total_survival_share,
        )
        grouped.setdefault(pts, []).append((team, pts, rnd, effective_metrics))

    standings: list[ComputedTeamStanding] = []
    base_rank = 1
    for pts in sorted(grouped.keys(), reverse=True):
        resolved_group = _sort_tied_point_group(grouped[pts], judge_rulings)
        for team, total_pts, rnd_pts, metrics, offset, status, reason in resolved_group:
            standings.append(
                ComputedTeamStanding(
                    rank=base_rank + offset,
                    team_id=team.team_id,
                    team_name=team.team_name,
                    zone_id=team.zone_id,
                    role=team.role,
                    total_points=total_pts,
                    round_points=rnd_pts,
                    tie_break_status=status,
                    tie_break_reason=reason,
                    round_5_hidden_tests_passed=metrics.round_5_hidden_tests_passed,
                    hint_tokens_used=metrics.hint_tokens_used,
                    final_submission_at_utc=metrics.final_submission_at_utc,
                    rounds_survived=metrics.rounds_survived,
                    total_survival_share=metrics.total_survival_share,
                )
            )
        base_rank += len(resolved_group)

    return tuple(standings)


def build_zone_leaderboard_from_rows(
    *,
    teams: Sequence[Team],
    score_rows: Sequence[tuple[str, str, str | None, Decimal]],
    aggregation_method: ZoneAggregationMethod = "sum",
) -> tuple[ZoneStanding, ...]:
    """Compute zone standings from lightweight score tuples using exact Decimal math."""
    totals, _ = aggregate_score_rows(score_rows)
    return _build_zones_from_totals(
        teams=teams,
        totals=totals,
        aggregation_method=aggregation_method,
    )


def build_zone_leaderboard(
    *,
    teams: Sequence[Team],
    transactions: Sequence[ScoreTransaction],
    aggregation_method: ZoneAggregationMethod = "sum",
) -> tuple[ZoneStanding, ...]:
    """Compute zone standings using exact Decimal sum or mean aggregation."""
    totals, _ = aggregate_team_scores(transactions)
    return _build_zones_from_totals(
        teams=teams,
        totals=totals,
        aggregation_method=aggregation_method,
    )


def _build_zones_from_totals(
    *,
    teams: Sequence[Team],
    totals: Mapping[str, Decimal],
    aggregation_method: ZoneAggregationMethod,
) -> tuple[ZoneStanding, ...]:
    unique_teams: dict[str, Team] = {}
    for team in teams:
        unique_teams.setdefault(team.team_id, team)

    zone_team_totals: dict[str, list[Decimal]] = {}
    for team in unique_teams.values():
        zone_team_totals.setdefault(team.zone_id, []).append(
            totals.get(team.team_id, Decimal("0.00"))
        )

    rows: list[tuple[str, int, Decimal]] = []
    for zone_id, values in zone_team_totals.items():
        zone_sum = sum(values, Decimal("0.00"))
        agg = (
            zone_sum.quantize(_POINTS_QUANT, rounding=ROUND_HALF_UP)
            if aggregation_method == "sum"
            else (zone_sum / Decimal(len(values))).quantize(_POINTS_QUANT, rounding=ROUND_HALF_UP)
        )
        rows.append((zone_id, len(values), agg))

    rows.sort(key=lambda r: (-r[2], r[0]))
    standings: list[ZoneStanding] = []
    current_rank = 1
    prev_pts: Decimal | None = None
    for idx, (zone_id, count, agg) in enumerate(rows):
        if prev_pts is not None and agg != prev_pts:
            current_rank = idx + 1
        prev_pts = agg
        standings.append(
            ZoneStanding(
                rank=current_rank,
                zone_id=zone_id,
                team_count=count,
                aggregate_points=agg,
                aggregation_method=aggregation_method,
            )
        )
    return tuple(standings)


def paginate_items[ItemT](
    items: Sequence[ItemT],
    *,
    page: int,
    page_size: int,
) -> tuple[tuple[ItemT, ...], PageSlice]:
    """Deterministically slice a sequence for paginated API responses."""
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    total = len(items)
    start = (safe_page - 1) * safe_size
    end = start + safe_size
    window = tuple(items[start:end])
    return window, PageSlice(
        total=total,
        page=safe_page,
        page_size=safe_size,
        has_next=end < total,
    )
