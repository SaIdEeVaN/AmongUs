"""Deterministic scoring calculator orchestrating Crewmate, Detective, Ghost, and Impostor rules.

Zero FastAPI, Docker, or SQLAlchemy imports — reusable directly by API services and score.py.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from amongus_m6.domain.contracts import ScoreTransaction
from amongus_m6.domain.enums import LedgerSourceSystem, TeamRole, TeamStatus
from amongus_m6.domain.scoring.crewmate import (
    CrewmateRoundInput,
    SabotageFixClaim,
    calculate_crewmate_round_items,
    calculate_detective_round_items,
)
from amongus_m6.domain.scoring.ghost import calculate_ghost_round_items
from amongus_m6.domain.scoring.impostor import (
    ImpostorRoundInput,
    ImpostorSabotageOutcome,
    calculate_impostor_round_items,
)
from amongus_m6.domain.scoring.scoring_rules import (
    ScoreLineItem,
    ScoringPolicy,
    ScoringRuleError,
    quantize_points,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from amongus_m6.domain.contracts import BugMetadata


@dataclass(frozen=True, slots=True)
class ScoreCalculationInput:
    """Unified immutable input for scoring a single team in a single round."""

    event_id: str
    round_id: str
    round_number: int
    team_id: str
    role: TeamRole
    team_status: TeamStatus
    passed_organic_test_ids: tuple[str, ...] = ()
    bug_metadata_by_test_id: Mapping[str, BugMetadata] | None = None
    sabotage_claims: tuple[SabotageFixClaim, ...] = ()
    impostor_sabotage_outcomes: tuple[ImpostorSabotageOutcome, ...] = ()
    visible_tests_total: int = 0
    visible_tests_passed: int = 0
    lint_ran: bool = False
    new_lint_warnings: int = 0
    survived_round: bool = False
    ejected_crewmate_count: int = 0
    is_double_time_active: bool = False


@dataclass(frozen=True, slots=True)
class RoundScoreBreakdown:
    """Deterministic scoring summary containing itemized exact-Decimal line items."""

    event_id: str
    round_id: str
    team_id: str
    role: TeamRole
    team_status: TeamStatus
    items: tuple[ScoreLineItem, ...]
    total_points: Decimal


def _dedupe_line_items(items: list[ScoreLineItem]) -> tuple[ScoreLineItem, ...]:
    """Defensively deduplicate by deterministic idempotency_key and sort stably."""
    by_key: dict[str, ScoreLineItem] = {}
    for item in items:
        existing = by_key.get(item.idempotency_key)
        if existing is not None:
            if existing.points_delta != item.points_delta:
                raise ScoringRuleError(
                    f"Conflicting duplicate line item for key '{item.idempotency_key}'"
                )
            continue
        by_key[item.idempotency_key] = item
    return tuple(sorted(by_key.values(), key=lambda i: (i.event_type.value, i.reference_key)))


def calculate_round_score(
    data: ScoreCalculationInput,
    *,
    policy: ScoringPolicy | None = None,
) -> RoundScoreBreakdown:
    """Compute a team's deterministic round score using exact Decimal arithmetic."""
    if data.team_status == TeamStatus.DISQUALIFIED:
        return RoundScoreBreakdown(
            event_id=data.event_id,
            round_id=data.round_id,
            team_id=data.team_id,
            role=data.role,
            team_status=data.team_status,
            items=(),
            total_points=Decimal("0.00"),
        )

    metadata = data.bug_metadata_by_test_id or {}

    if data.role == TeamRole.IMPOSTOR:
        raw_items = calculate_impostor_round_items(
            ImpostorRoundInput(
                event_id=data.event_id,
                round_id=data.round_id,
                round_number=data.round_number,
                team_id=data.team_id,
                sabotage_outcomes=data.impostor_sabotage_outcomes,
                survived_round=data.survived_round and data.team_status == TeamStatus.ACTIVE,
                ejected_crewmate_count=data.ejected_crewmate_count,
                passed_organic_test_ids=data.passed_organic_test_ids,
                bug_metadata_by_test_id=metadata,
                is_double_time_active=data.is_double_time_active,
            ),
            policy=policy,
        )
    else:
        crew_input = CrewmateRoundInput(
            event_id=data.event_id,
            round_id=data.round_id,
            round_number=data.round_number,
            team_id=data.team_id,
            passed_organic_test_ids=data.passed_organic_test_ids,
            bug_metadata_by_test_id=metadata,
            sabotage_claims=data.sabotage_claims,
            visible_tests_total=data.visible_tests_total,
            visible_tests_passed=data.visible_tests_passed,
            lint_ran=data.lint_ran,
            new_lint_warnings=data.new_lint_warnings,
            survived_round=(data.survived_round and data.team_status == TeamStatus.ACTIVE),
            is_double_time_active=data.is_double_time_active,
        )
        if data.team_status in (TeamStatus.GHOST, TeamStatus.EJECTED):
            raw_items = calculate_ghost_round_items(crew_input, policy=policy)
        elif data.role == TeamRole.DETECTIVE:
            raw_items = calculate_detective_round_items(crew_input, policy=policy)
        elif data.role == TeamRole.CREWMATE:
            raw_items = calculate_crewmate_round_items(crew_input, policy=policy)
        else:
            raise ScoringRuleError(f"Unsupported role: {data.role}")

    deduped = _dedupe_line_items(raw_items)
    total = Decimal("0.00")
    for item in deduped:
        total += item.points_delta
    return RoundScoreBreakdown(
        event_id=data.event_id,
        round_id=data.round_id,
        team_id=data.team_id,
        role=data.role,
        team_status=data.team_status,
        items=deduped,
        total_points=quantize_points(total),
    )


def to_score_transactions(
    breakdown: RoundScoreBreakdown,
    *,
    created_at_utc: datetime,
    actor_id: str = "scoring-engine",
) -> tuple[ScoreTransaction, ...]:
    """Convert itemized scoring output into immutable ledger ScoreTransaction records."""
    transactions: list[ScoreTransaction] = []
    for item in breakdown.items:
        tx_digest = hashlib.sha256(item.idempotency_key.encode("utf-8")).hexdigest()[:32]
        transactions.append(
            ScoreTransaction(
                transaction_id=f"tx-{tx_digest}",
                event_id=item.event_id,
                round_id=item.round_id,
                team_id=item.team_id,
                event_type=item.event_type,
                source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                points_delta=item.points_delta,
                reason=item.reason,
                actor_id=actor_id,
                reference_id=item.reference_id,
                idempotency_key=item.idempotency_key,
                created_at_utc=created_at_utc,
            )
        )
    return tuple(transactions)
