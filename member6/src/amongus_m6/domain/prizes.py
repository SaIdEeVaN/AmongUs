"""Pure post-round-5 prize, certificate, reproducibility, and CSV export engine.

Zero FastAPI, Docker, or SQLAlchemy imports. Uses exact Decimal and integer
cross-multiplication arithmetic. Never invents prize amounts or currency where
the specification leaves them unspecified (`None`).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Literal

from amongus_m6.domain.contracts import PrizeResult, PrizeWinnerSlot
from amongus_m6.domain.enums import (
    CertificateKind,
    PrizeBracket,
    TeamRole,
    TeamStatus,
    TieBreakStatus,
)
from amongus_m6.domain.rankings import (
    ComputedTeamStanding,
    JudgeTieBreakRuling,
    TeamTieBreakMetrics,
    rank_teams,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from amongus_m6.domain.contracts import ScoreTransaction, Team

_SHARE_QUANT = Decimal("0.000001")
_POINTS_QUANT = Decimal("0.01")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_PLAIN_DECIMAL_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


@dataclass(frozen=True, slots=True)
class PrizePolicy:
    """Configurable prize payout amounts and certificate scope flags.

    Defaults strictly reflect the specification:
    - `S < 20%` (CREWMATE_DOMINANT): 5,000 / 3,000 / 2,000 (currency unspecified -> None).
    - `S >= 60%` (IMPOSTOR_HIGH): amounts unspecified -> (None, None, None).
    - `20% <= S < 60%` (BALANCED): amounts unspecified -> (None, None, None).
    """

    crewmate_dominant_amounts: tuple[Decimal | None, Decimal | None, Decimal | None] = (
        Decimal("5000.00"),
        Decimal("3000.00"),
        Decimal("2000.00"),
    )
    impostor_high_amounts: tuple[Decimal | None, Decimal | None, Decimal | None] = (
        None,
        None,
        None,
    )
    balanced_amounts: tuple[Decimal | None, Decimal | None, Decimal | None] = (
        None,
        None,
        None,
    )
    currency: str | None = None
    top_team_in_zone_includes_impostors: bool = True
    best_detective_ranking_mode: Literal["overall_score"] = "overall_score"


DEFAULT_PRIZE_POLICY = PrizePolicy()


@dataclass(frozen=True, slots=True)
class PrizeSlotDetail:
    """Enriched prize slot metadata including tied candidates for judge review."""

    place: int
    target_role: TeamRole
    team_id: str | None
    team_name: str | None
    zone_id: str | None
    total_points: Decimal | None
    tie_break_status: TieBreakStatus
    tied_candidate_team_ids: tuple[str, ...]
    amount: Decimal | None
    currency: str | None


@dataclass(frozen=True, slots=True)
class ComputedPrizeEvaluation:
    """Reproducible prize evaluation output pairing canonical PrizeResult with details."""

    result: PrizeResult
    slot_details: tuple[PrizeSlotDetail, ...]
    tied_candidates_by_place: dict[int, tuple[str, ...]]
    calculation_sha256: str


@dataclass(frozen=True, slots=True)
class CertificateAward:
    """Single certificate eligibility row (tied rank-1 teams emit one row each)."""

    certificate_kind: CertificateKind
    team_id: str
    team_name: str
    zone_id: str | None
    tie_break_status: TieBreakStatus
    total_points: Decimal


@dataclass(frozen=True, slots=True)
class CertificateListEvaluation:
    """Reproducible certificate eligibility list."""

    event_id: str
    certificates: tuple[CertificateAward, ...]
    calculation_sha256: str


def _dedupe_teams(teams: Sequence[Team]) -> tuple[Team, ...]:
    by_id: dict[str, Team] = {}
    for team in teams:
        by_id.setdefault(team.team_id, team)
    return tuple(sorted(by_id.values(), key=lambda t: t.team_id))


def _canonical_input_digest(
    *,
    event_id: str,
    teams: Sequence[Team],
    transactions: Sequence[ScoreTransaction],
    metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None,
    judge_rulings: Sequence[JudgeTieBreakRuling],
    policy: PrizePolicy,
) -> str:
    """Compute a wall-clock-independent SHA-256 fingerprint over all calculation inputs."""
    deduped_txs: dict[str, ScoreTransaction] = {}
    for tx in transactions:
        deduped_txs.setdefault(tx.transaction_id, tx)

    metrics_map = metrics_by_team or {}
    payload = {
        "event_id": event_id,
        "teams": [
            {
                "team_id": t.team_id,
                "zone_id": t.zone_id,
                "role": t.role.value,
                "status": t.status.value,
                "hint_tokens_used": t.hint_tokens_used,
            }
            for t in teams
        ],
        "transactions": [
            {
                "transaction_id": tx.transaction_id,
                "team_id": tx.team_id,
                "round_id": tx.round_id,
                "points_delta": str(tx.points_delta.quantize(_POINTS_QUANT, ROUND_HALF_UP)),
            }
            for tx in sorted(deduped_txs.values(), key=lambda item: item.transaction_id)
        ],
        "metrics": {
            tid: {
                "round_5_hidden_tests_passed": m.round_5_hidden_tests_passed,
                "hint_tokens_used": m.hint_tokens_used,
                "final_submission_at_utc": (
                    m.final_submission_at_utc.astimezone(UTC).isoformat()
                    if m.final_submission_at_utc is not None
                    else None
                ),
                "rounds_survived": m.rounds_survived,
                "total_survival_share": str(m.total_survival_share),
            }
            for tid, m in sorted(metrics_map.items())
        },
        "judge_rulings": [
            {
                "ordered_team_ids": list(r.ordered_team_ids),
                "reason": r.reason,
            }
            for r in judge_rulings
        ],
        "policy": {
            "impostor_high_amounts": [
                str(a) if a is not None else None for a in policy.impostor_high_amounts
            ],
            "balanced_amounts": [
                str(a) if a is not None else None for a in policy.balanced_amounts
            ],
            "crewmate_dominant_amounts": [
                str(a) if a is not None else None for a in policy.crewmate_dominant_amounts
            ],
            "currency": policy.currency,
            "top_team_in_zone_includes_impostors": policy.top_team_in_zone_includes_impostors,
            "best_detective_ranking_mode": policy.best_detective_ranking_mode,
        },
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def calculate_surviving_impostor_share(teams: Sequence[Team]) -> tuple[int, int, Decimal]:
    """Calculate active Impostor count, total Impostor count, and exact surviving share S."""
    unique_teams = _dedupe_teams(teams)
    impostors = [team for team in unique_teams if team.role == TeamRole.IMPOSTOR]
    total_impostors = len(impostors)
    if total_impostors == 0:
        raise ValueError("Cannot evaluate prizes with zero Impostor teams.")
    active_impostors = sum(1 for team in impostors if team.status == TeamStatus.ACTIVE)
    share = (Decimal(active_impostors) / Decimal(total_impostors)).quantize(
        _SHARE_QUANT, rounding=ROUND_HALF_UP
    )
    return active_impostors, total_impostors, share


def determine_prize_bracket(active_impostors: int, total_impostors: int) -> PrizeBracket:
    """Classify surviving Impostor share S using exact integer cross-multiplication."""
    if total_impostors <= 0:
        raise ValueError("total_impostors must be positive.")
    if active_impostors < 0 or active_impostors > total_impostors:
        raise ValueError("active_impostors must satisfy 0 <= active <= total.")
    # S >= 0.60 <=> active / total >= 3 / 5 <=> active * 5 >= total * 3
    if active_impostors * 5 >= total_impostors * 3:
        return PrizeBracket.IMPOSTOR_HIGH
    # S >= 0.20 <=> active / total >= 1 / 5 <=> active * 5 >= total
    if active_impostors * 5 >= total_impostors:
        return PrizeBracket.BALANCED
    return PrizeBracket.CREWMATE_DOMINANT


def _bracket_slot_plan(
    bracket: PrizeBracket,
    policy: PrizePolicy,
) -> tuple[tuple[TeamRole, Decimal | None], ...]:
    if bracket == PrizeBracket.IMPOSTOR_HIGH:
        roles: tuple[TeamRole, TeamRole, TeamRole] = (
            TeamRole.IMPOSTOR,
            TeamRole.IMPOSTOR,
            TeamRole.CREWMATE,
        )
        amounts = policy.impostor_high_amounts
    elif bracket == PrizeBracket.BALANCED:
        roles = (TeamRole.IMPOSTOR, TeamRole.CREWMATE, TeamRole.CREWMATE)
        amounts = policy.balanced_amounts
    else:
        roles = (TeamRole.CREWMATE, TeamRole.CREWMATE, TeamRole.CREWMATE)
        amounts = policy.crewmate_dominant_amounts
    return tuple(zip(roles, amounts, strict=True))


def _resolve_role_slot(
    *,
    place: int,
    target_role: TeamRole,
    pool_standings: Sequence[ComputedTeamStanding],
    pool_index: int,
    amount: Decimal | None,
    currency: str | None,
) -> tuple[PrizeWinnerSlot, PrizeSlotDetail]:
    effective_currency = currency if amount is not None else None
    if pool_index >= len(pool_standings):
        slot = PrizeWinnerSlot(
            place=place,
            target_role=target_role,
            team_id=None,
            tie_break_status=TieBreakStatus.RESOLVED,
            amount=amount,
            currency=effective_currency,
        )
        detail = PrizeSlotDetail(
            place=place,
            target_role=target_role,
            team_id=None,
            team_name=None,
            zone_id=None,
            total_points=None,
            tie_break_status=TieBreakStatus.RESOLVED,
            tied_candidate_team_ids=(),
            amount=amount,
            currency=effective_currency,
        )
        return slot, detail

    candidate = pool_standings[pool_index]
    if candidate.tie_break_status == TieBreakStatus.PENDING_JUDGE:
        tied_ids = tuple(
            row.team_id
            for row in pool_standings
            if row.rank == candidate.rank and row.tie_break_status == TieBreakStatus.PENDING_JUDGE
        )
        slot = PrizeWinnerSlot(
            place=place,
            target_role=target_role,
            team_id=None,
            tie_break_status=TieBreakStatus.PENDING_JUDGE,
            amount=amount,
            currency=effective_currency,
        )
        detail = PrizeSlotDetail(
            place=place,
            target_role=target_role,
            team_id=None,
            team_name=None,
            zone_id=None,
            total_points=candidate.total_points,
            tie_break_status=TieBreakStatus.PENDING_JUDGE,
            tied_candidate_team_ids=tied_ids,
            amount=amount,
            currency=effective_currency,
        )
        return slot, detail

    slot = PrizeWinnerSlot(
        place=place,
        target_role=target_role,
        team_id=candidate.team_id,
        tie_break_status=candidate.tie_break_status,
        amount=amount,
        currency=effective_currency,
    )
    detail = PrizeSlotDetail(
        place=place,
        target_role=target_role,
        team_id=candidate.team_id,
        team_name=candidate.team_name,
        zone_id=candidate.zone_id,
        total_points=candidate.total_points,
        tie_break_status=candidate.tie_break_status,
        tied_candidate_team_ids=(),
        amount=amount,
        currency=effective_currency,
    )
    return slot, detail


def evaluate_prizes(
    *,
    event_id: str,
    teams: Sequence[Team],
    transactions: Sequence[ScoreTransaction],
    evaluated_at_utc: datetime,
    metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
    judge_rulings: Sequence[JudgeTieBreakRuling] = (),
    policy: PrizePolicy = DEFAULT_PRIZE_POLICY,
) -> ComputedPrizeEvaluation:
    """Compute reproducible post-round-5 prize brackets and eligible winner slots."""
    unique_teams = _dedupe_teams(teams)
    active_impostors, total_impostors, share = calculate_surviving_impostor_share(unique_teams)
    bracket = determine_prize_bracket(active_impostors, total_impostors)

    # Disqualified teams cannot win prizes; ejected/ghost teams retain earned scores.
    eligible_impostors = [
        t
        for t in unique_teams
        if t.role == TeamRole.IMPOSTOR and t.status != TeamStatus.DISQUALIFIED
    ]
    # Detective scores and competes in the Crewmate prize pool.
    eligible_crewmates = [
        t
        for t in unique_teams
        if t.role in (TeamRole.CREWMATE, TeamRole.DETECTIVE) and t.status != TeamStatus.DISQUALIFIED
    ]

    impostor_standings = rank_teams(
        teams=eligible_impostors,
        transactions=transactions,
        metrics_by_team=metrics_by_team,
        judge_rulings=judge_rulings,
    )
    crewmate_standings = rank_teams(
        teams=eligible_crewmates,
        transactions=transactions,
        metrics_by_team=metrics_by_team,
        judge_rulings=judge_rulings,
    )

    plan = _bracket_slot_plan(bracket, policy)
    impostor_cursor = 0
    crewmate_cursor = 0
    slots: list[PrizeWinnerSlot] = []
    details: list[PrizeSlotDetail] = []
    tied_by_place: dict[int, tuple[str, ...]] = {}

    for place_idx, (target_role, amount) in enumerate(plan, start=1):
        if target_role == TeamRole.IMPOSTOR:
            pool = impostor_standings
            cursor = impostor_cursor
            impostor_cursor += 1
        else:
            pool = crewmate_standings
            cursor = crewmate_cursor
            crewmate_cursor += 1

        slot, detail = _resolve_role_slot(
            place=place_idx,
            target_role=target_role,
            pool_standings=pool,
            pool_index=cursor,
            amount=amount,
            currency=policy.currency,
        )
        slots.append(slot)
        details.append(detail)
        if detail.tied_candidate_team_ids:
            tied_by_place[place_idx] = detail.tied_candidate_team_ids

    eval_ts = evaluated_at_utc.astimezone(UTC)
    result = PrizeResult(
        event_id=event_id,
        active_impostor_count=active_impostors,
        total_impostor_count=total_impostors,
        surviving_impostor_share=share,
        bracket=bracket,
        winners=tuple(slots),
        evaluated_at_utc=eval_ts,
    )
    digest = _canonical_input_digest(
        event_id=event_id,
        teams=unique_teams,
        transactions=transactions,
        metrics_by_team=metrics_by_team,
        judge_rulings=judge_rulings,
        policy=policy,
    )
    return ComputedPrizeEvaluation(
        result=result,
        slot_details=tuple(details),
        tied_candidates_by_place=tied_by_place,
        calculation_sha256=digest,
    )


def generate_certificate_list(
    *,
    event_id: str,
    teams: Sequence[Team],
    transactions: Sequence[ScoreTransaction],
    metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
    judge_rulings: Sequence[JudgeTieBreakRuling] = (),
    policy: PrizePolicy = DEFAULT_PRIZE_POLICY,
) -> CertificateListEvaluation:
    """Build reproducible certificate list: top team per zone and best Detective."""
    unique_teams = _dedupe_teams(teams)
    eligible = [t for t in unique_teams if t.status != TeamStatus.DISQUALIFIED]
    awards: list[CertificateAward] = []

    zone_ids = sorted({t.zone_id for t in eligible})
    for zone_id in zone_ids:
        zone_pool = [
            t
            for t in eligible
            if t.zone_id == zone_id
            and (policy.top_team_in_zone_includes_impostors or t.role != TeamRole.IMPOSTOR)
        ]
        if not zone_pool:
            continue
        zone_standings = rank_teams(
            teams=zone_pool,
            transactions=transactions,
            metrics_by_team=metrics_by_team,
            judge_rulings=judge_rulings,
            zone_id=zone_id,
        )
        for row in zone_standings:
            if row.rank != 1:
                break
            awards.append(
                CertificateAward(
                    certificate_kind=CertificateKind.TOP_TEAM_IN_ZONE,
                    team_id=row.team_id,
                    team_name=row.team_name,
                    zone_id=zone_id,
                    tie_break_status=row.tie_break_status,
                    total_points=row.total_points,
                )
            )

    detectives = [t for t in eligible if t.role == TeamRole.DETECTIVE]
    if detectives:
        detective_standings = rank_teams(
            teams=detectives,
            transactions=transactions,
            metrics_by_team=metrics_by_team,
            judge_rulings=judge_rulings,
        )
        for row in detective_standings:
            if row.rank != 1:
                break
            awards.append(
                CertificateAward(
                    certificate_kind=CertificateKind.BEST_DETECTIVE,
                    team_id=row.team_id,
                    team_name=row.team_name,
                    zone_id=row.zone_id,
                    tie_break_status=row.tie_break_status,
                    total_points=row.total_points,
                )
            )

    digest = _canonical_input_digest(
        event_id=event_id,
        teams=unique_teams,
        transactions=transactions,
        metrics_by_team=metrics_by_team,
        judge_rulings=judge_rulings,
        policy=policy,
    )
    return CertificateListEvaluation(
        event_id=event_id,
        certificates=tuple(awards),
        calculation_sha256=digest,
    )


def sanitize_csv_cell(value: str | int | Decimal | None) -> str:
    """Neutralize spreadsheet formula injection while preserving plain numeric literals."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in _FORMULA_PREFIXES and not _PLAIN_DECIMAL_RE.fullmatch(text):
        return f"'{text}"
    return text


def render_prizes_csv(evaluation: ComputedPrizeEvaluation) -> str:
    """Serialize reproducible prize evaluation results as formula-safe UTF-8 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "event_id",
            "bracket",
            "active_impostor_count",
            "total_impostor_count",
            "surviving_impostor_share",
            "place",
            "target_role",
            "team_id",
            "team_name",
            "zone_id",
            "total_points",
            "tie_break_status",
            "tied_candidate_team_ids",
            "amount",
            "currency",
            "calculation_sha256",
        ]
    )
    res = evaluation.result
    for detail in evaluation.slot_details:
        writer.writerow(
            [
                sanitize_csv_cell(res.event_id),
                sanitize_csv_cell(res.bracket.value),
                sanitize_csv_cell(res.active_impostor_count),
                sanitize_csv_cell(res.total_impostor_count),
                sanitize_csv_cell(res.surviving_impostor_share),
                sanitize_csv_cell(detail.place),
                sanitize_csv_cell(detail.target_role.value),
                sanitize_csv_cell(detail.team_id),
                sanitize_csv_cell(detail.team_name),
                sanitize_csv_cell(detail.zone_id),
                sanitize_csv_cell(detail.total_points),
                sanitize_csv_cell(detail.tie_break_status.value),
                sanitize_csv_cell("|".join(detail.tied_candidate_team_ids)),
                sanitize_csv_cell(detail.amount),
                sanitize_csv_cell(detail.currency),
                sanitize_csv_cell(evaluation.calculation_sha256),
            ]
        )
    return buf.getvalue()


def render_certificates_csv(evaluation: CertificateListEvaluation) -> str:
    """Serialize certificate eligibility results as formula-safe UTF-8 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "event_id",
            "certificate_kind",
            "zone_id",
            "team_id",
            "team_name",
            "tie_break_status",
            "total_points",
            "calculation_sha256",
        ]
    )
    for award in evaluation.certificates:
        writer.writerow(
            [
                sanitize_csv_cell(evaluation.event_id),
                sanitize_csv_cell(award.certificate_kind.value),
                sanitize_csv_cell(award.zone_id),
                sanitize_csv_cell(award.team_id),
                sanitize_csv_cell(award.team_name),
                sanitize_csv_cell(award.tie_break_status.value),
                sanitize_csv_cell(award.total_points),
                sanitize_csv_cell(evaluation.calculation_sha256),
            ]
        )
    return buf.getvalue()
