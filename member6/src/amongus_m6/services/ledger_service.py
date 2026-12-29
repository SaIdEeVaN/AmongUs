"""Centralized append-only points ledger service (used by Members 1, 2, 3, 6, and 8).

Enforces:
- Immutability (never edits/deletes historical entries; corrections compensate).
- Mandatory non-empty reasons on every transaction.
- Role-based authorization (AuthPrincipal checks).
- Idempotency (exact retry returns existing tx; conflicting payload raises 409).
- Strategy score cumulative cap (max 10.00 per team per game, serialized).
- Transactional hash-chained audit logging on every mutation.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Literal

from amongus_m6.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationFailedError,
)
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import ScoreTransaction
from amongus_m6.domain.enums import AuditAction, LedgerSourceSystem, ScoringEventType
from amongus_m6.domain.scoring.scoring_rules import quantize_points
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.services.audit_service import AuditService

if TYPE_CHECKING:
    from amongus_m6.core.clock import Clock
    from amongus_m6.db.session import DatabaseManager

# Fixed amounts from the specification and Dec 2026 allocation PDF.
HINT_TOKEN_COST_POINTS = Decimal("-5.00")
SMEAR_TIP_COST_POINTS = Decimal("-15.00")
REACTOR_UNFIXED_PENALTY_POINTS = Decimal("-10.00")
REACTOR_FIRST_THREE_BONUS_POINTS = Decimal("10.00")
CHEATING_SANCTION_PENALTY_POINTS = Decimal("-20.00")
MAX_STRATEGY_SCORE_PER_GAME = Decimal("10.00")

# Role-based event types eligible for role-leak voiding.
ROLE_BASED_EVENT_TYPES: frozenset[ScoringEventType] = frozenset(
    {
        ScoringEventType.SABOTAGE_BUG_FIX,
        ScoringEventType.SABOTAGE_FIRST_THREE_BONUS,
        ScoringEventType.ROUND_SURVIVAL_CREWMATE,
        ScoringEventType.REACTOR_UNFIXED_PENALTY,
        ScoringEventType.REACTOR_FIRST_THREE_BONUS,
        ScoringEventType.IMPOSTOR_SABOTAGE,
        ScoringEventType.IMPOSTOR_CASCADE_BONUS,
        ScoringEventType.IMPOSTOR_ROUND_SURVIVAL,
        ScoringEventType.IMPOSTOR_EJECTION_CREDIT,
        ScoringEventType.IMPOSTOR_ORGANIC_FIX,
        ScoringEventType.VOTE_CORRECT_IMPOSTOR,
        ScoringEventType.VOTE_EVIDENCE_BONUS,
    }
)

_PRIVILEGED_MANUAL_ROLES = frozenset({PrincipalRole.JUDGE, PrincipalRole.ADMIN})
_SERVICE_OR_ADMIN_ROLES = frozenset({PrincipalRole.SERVICE_INTERNAL, PrincipalRole.ADMIN})
_ADMIN_ONLY_ROLES = frozenset({PrincipalRole.ADMIN})


@dataclass(frozen=True, slots=True)
class LedgerReconciliation:
    """Reconciliation snapshot derived purely by replaying immutable ledger history."""

    event_id: str
    team_id: str
    transaction_count: int
    total_points: Decimal
    strategy_points_total: Decimal
    round_totals: dict[str | None, Decimal]
    category_totals: dict[ScoringEventType, Decimal]
    reconciled: bool
    orphaned_reversals: tuple[str, ...]


def _require_role(principal: AuthPrincipal, allowed: frozenset[PrincipalRole], action: str) -> None:
    if principal.role not in allowed:
        raise ForbiddenError(
            f"Role '{principal.role.value}' is not authorized to perform '{action}'."
        )


def _matches_idempotent_request(
    existing: ScoreTransaction,
    *,
    team_id: str,
    round_id: str | None,
    event_type: ScoringEventType,
    points_delta: Decimal,
    reason: str,
    reverses_transaction_id: str | None,
) -> bool:
    return (
        existing.team_id == team_id
        and existing.round_id == round_id
        and existing.event_type == event_type
        and existing.points_delta == points_delta
        and existing.reason == reason.strip()
        and existing.reverses_transaction_id == reverses_transaction_id
    )


class LedgerService:
    """Centralized transactional points ledger enforcing immutability, RBAC, and auditability."""

    def __init__(self, db: DatabaseManager, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    def _post_in_session(
        self,
        session_repo: ScoreLedgerRepository,
        session: object,
        *,
        principal: AuthPrincipal,
        event_id: str,
        team_id: str,
        round_id: str | None,
        event_type: ScoringEventType,
        source_system: LedgerSourceSystem,
        points_delta: Decimal,
        reason: str,
        idempotency_key: str,
        reference_id: str | None = None,
        reverses_transaction_id: str | None = None,
        audit_action: AuditAction = AuditAction.LEDGER_TRANSACTION_POSTED,
        request_id: str | None = None,
    ) -> ScoreTransaction:
        quantized_delta = quantize_points(points_delta)
        existing = session_repo.get_by_idempotency_key(
            event_id=event_id,
            idempotency_key=idempotency_key,
        )
        if existing is not None:
            if _matches_idempotent_request(
                existing,
                team_id=team_id,
                round_id=round_id,
                event_type=event_type,
                points_delta=quantized_delta,
                reason=reason,
                reverses_transaction_id=reverses_transaction_id,
            ):
                return existing
            raise ConflictError(
                f"Idempotency key '{idempotency_key}' was already used with a different payload."
            )

        if event_type == ScoringEventType.JUDGE_STRATEGY_SCORE:
            if quantized_delta <= Decimal("0.00"):
                raise ValidationFailedError("Strategy score delta must be positive.")
            current_strategy = session_repo.sum_team_strategy_points(
                event_id=event_id,
                team_id=team_id,
            )
            if current_strategy + quantized_delta > MAX_STRATEGY_SCORE_PER_GAME:
                raise ConflictError(
                    f"Strategy score would exceed max {MAX_STRATEGY_SCORE_PER_GAME} per game "
                    f"(current: {current_strategy}, requested: {quantized_delta})."
                )

        now = self._clock.now_utc()
        tx = ScoreTransaction(
            transaction_id=f"tx-{uuid.uuid4().hex}",
            event_id=event_id,
            round_id=round_id,
            team_id=team_id,
            event_type=event_type,
            source_system=source_system,
            points_delta=quantized_delta,
            reason=reason,
            actor_id=principal.subject_id,
            reference_id=reference_id,
            reverses_transaction_id=reverses_transaction_id,
            idempotency_key=idempotency_key,
            created_at_utc=now,
        )
        saved = session_repo.append(tx)
        AuditService.append_in_session(
            session,  # type: ignore[arg-type]
            event_id=event_id,
            action=audit_action,
            actor_id=principal.subject_id,
            actor_role=principal.role.value,
            resource_type="score_transaction",
            resource_id=saved.transaction_id,
            occurred_at_utc=now,
            reason=saved.reason,
            request_id=request_id,
            metadata={
                "team_id": saved.team_id,
                "round_id": saved.round_id,
                "event_type": saved.event_type.value,
                "source_system": saved.source_system.value,
                "points_delta": format(saved.points_delta, "f"),
                "reverses_transaction_id": saved.reverses_transaction_id,
            },
        )
        return saved

    def post_transaction(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        team_id: str,
        round_id: str | None,
        event_type: ScoringEventType,
        source_system: LedgerSourceSystem,
        points_delta: Decimal,
        reason: str,
        idempotency_key: str,
        reference_id: str | None = None,
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Generic authorized centralized ledger posting entrypoint."""
        if event_type == ScoringEventType.REVERSAL:
            raise ValidationFailedError("Use reverse_transaction() for compensating reversals.")
        if event_type == ScoringEventType.ROLE_LEAK_VOID:
            raise ValidationFailedError("Use void_role_leak_points() for role-leak voiding.")
        if event_type == ScoringEventType.JUDGE_STRATEGY_SCORE:
            _require_role(principal, _PRIVILEGED_MANUAL_ROLES, event_type.value)
            audit_action = AuditAction.STRATEGY_SCORE_POSTED
        elif event_type in (
            ScoringEventType.MANUAL_ADJUSTMENT,
            ScoringEventType.FLAKY_TEST_OVERRIDE,
        ):
            _require_role(principal, _PRIVILEGED_MANUAL_ROLES, event_type.value)
            audit_action = AuditAction.LEDGER_TRANSACTION_POSTED
        else:
            _require_role(principal, _SERVICE_OR_ADMIN_ROLES, event_type.value)
            audit_action = AuditAction.LEDGER_TRANSACTION_POSTED

        with self._db.write_transaction() as session:
            return self._post_in_session(
                ScoreLedgerRepository(session),
                session,
                principal=principal,
                event_id=event_id,
                team_id=team_id,
                round_id=round_id,
                event_type=event_type,
                source_system=source_system,
                points_delta=points_delta,
                reason=reason,
                idempotency_key=idempotency_key,
                reference_id=reference_id,
                audit_action=audit_action,
                request_id=request_id,
            )

    def charge_hint_token(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        round_id: str,
        team_id: str,
        idempotency_key: str,
        is_moderator_free_hint: bool = False,
        reason: str | None = None,
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Debit -5 pts for a Hint Token (or 0.00 for the moderator minute-10 free hint)."""
        delta = Decimal("0.00") if is_moderator_free_hint else HINT_TOKEN_COST_POINTS
        final_reason = reason or (
            "Moderator free hint granted (minute 10, round 1)"
            if is_moderator_free_hint
            else "Hint Token purchase (-5 pts)"
        )
        return self.post_transaction(
            principal=principal,
            event_id=event_id,
            team_id=team_id,
            round_id=round_id,
            event_type=ScoringEventType.HINT_TOKEN_COST,
            source_system=LedgerSourceSystem.MEMBER_1_PLATFORM,
            points_delta=delta,
            reason=final_reason,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )

    def charge_smear_tip(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        round_id: str,
        team_id: str,
        idempotency_key: str,
        reason: str = "Smear Tip purchase (-15 pts)",
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Debit -15 pts for a Smear Tip (Member 3)."""
        return self.post_transaction(
            principal=principal,
            event_id=event_id,
            team_id=team_id,
            round_id=round_id,
            event_type=ScoringEventType.SMEAR_TIP_COST,
            source_system=LedgerSourceSystem.MEMBER_3_SABOTAGE,
            points_delta=SMEAR_TIP_COST_POINTS,
            reason=reason,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )

    def apply_reactor_unfixed_penalty(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        round_id: str,
        team_id: str,
        sabotage_id: str,
        idempotency_key: str,
        reason: str = "Reactor Meltdown unfixed at zero (-10 pts)",
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Debit -10 pts for Crewmate team in zone when Reactor expires unfixed (Member 2)."""
        return self.post_transaction(
            principal=principal,
            event_id=event_id,
            team_id=team_id,
            round_id=round_id,
            event_type=ScoringEventType.REACTOR_UNFIXED_PENALTY,
            source_system=LedgerSourceSystem.MEMBER_2_ROUND_ENGINE,
            points_delta=REACTOR_UNFIXED_PENALTY_POINTS,
            reason=reason,
            reference_id=sabotage_id,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )

    def award_reactor_first_three_bonus(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        round_id: str,
        team_id: str,
        sabotage_id: str,
        idempotency_key: str,
        reason: str = "Reactor Meltdown first-three fixer bonus (+10 pts)",
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Credit +10 pts to one of the first three Reactor fixers in a zone (Member 2)."""
        return self.post_transaction(
            principal=principal,
            event_id=event_id,
            team_id=team_id,
            round_id=round_id,
            event_type=ScoringEventType.REACTOR_FIRST_THREE_BONUS,
            source_system=LedgerSourceSystem.MEMBER_2_ROUND_ENGINE,
            points_delta=REACTOR_FIRST_THREE_BONUS_POINTS,
            reason=reason,
            reference_id=sabotage_id,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )

    def apply_cheating_sanction(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        round_id: str | None,
        team_id: str,
        reason: str,
        idempotency_key: str,
        reference_id: str | None = None,
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Debit -20 pts cheating ladder penalty (Member 1 / Admin)."""
        return self.post_transaction(
            principal=principal,
            event_id=event_id,
            team_id=team_id,
            round_id=round_id,
            event_type=ScoringEventType.CHEATING_SANCTION_PENALTY,
            source_system=LedgerSourceSystem.MEMBER_1_PLATFORM,
            points_delta=CHEATING_SANCTION_PENALTY_POINTS,
            reason=reason,
            reference_id=reference_id,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )

    def post_manual_adjustment(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        round_id: str | None,
        team_id: str,
        points_delta: Decimal,
        reason: str,
        idempotency_key: str,
        reference_id: str | None = None,
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Post an authorized Judge/Admin manual adjustment with mandatory reason."""
        return self.post_transaction(
            principal=principal,
            event_id=event_id,
            team_id=team_id,
            round_id=round_id,
            event_type=ScoringEventType.MANUAL_ADJUSTMENT,
            source_system=LedgerSourceSystem.MEMBER_8_JUDGE_ADMIN,
            points_delta=points_delta,
            reason=reason,
            reference_id=reference_id,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )

    def award_strategy_score(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        team_id: str,
        points: Decimal,
        reason: str,
        idempotency_key: str,
        round_id: str | None = None,
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Award judge strategy points enforcing the cumulative 10.00/game cap."""
        return self.post_transaction(
            principal=principal,
            event_id=event_id,
            team_id=team_id,
            round_id=round_id,
            event_type=ScoringEventType.JUDGE_STRATEGY_SCORE,
            source_system=LedgerSourceSystem.MEMBER_8_JUDGE_ADMIN,
            points_delta=points,
            reason=reason,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )

    def reverse_transaction(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        target_transaction_id: str,
        reason: str,
        idempotency_key: str,
        request_id: str | None = None,
    ) -> ScoreTransaction:
        """Create an immutable compensating reversal (never modifies the original row)."""
        _require_role(principal, _PRIVILEGED_MANUAL_ROLES, "reverse_transaction")
        with self._db.write_transaction() as session:
            repo = ScoreLedgerRepository(session)
            target = repo.get_by_id(target_transaction_id)
            if target is None or target.event_id != event_id:
                raise NotFoundError(f"Transaction '{target_transaction_id}' not found.")

            existing_by_key = repo.get_by_idempotency_key(
                event_id=event_id,
                idempotency_key=idempotency_key,
            )
            if existing_by_key is not None:
                if _matches_idempotent_request(
                    existing_by_key,
                    team_id=target.team_id,
                    round_id=target.round_id,
                    event_type=ScoringEventType.REVERSAL,
                    points_delta=-target.points_delta,
                    reason=reason,
                    reverses_transaction_id=target.transaction_id,
                ):
                    return existing_by_key
                raise ConflictError(
                    f"Idempotency key '{idempotency_key}' conflicts with an existing transaction."
                )

            prior_reversals = repo.list_reversals_for(
                event_id=event_id,
                transaction_ids=(target.transaction_id,),
            )
            if prior_reversals:
                raise ConflictError(
                    f"Transaction '{target.transaction_id}' has already been reversed or voided."
                )

            return self._post_in_session(
                repo,
                session,
                principal=principal,
                event_id=event_id,
                team_id=target.team_id,
                round_id=target.round_id,
                event_type=ScoringEventType.REVERSAL,
                source_system=LedgerSourceSystem.MEMBER_8_JUDGE_ADMIN,
                points_delta=-target.points_delta,
                reason=reason,
                reference_id=target.transaction_id,
                reverses_transaction_id=target.transaction_id,
                idempotency_key=idempotency_key,
                audit_action=AuditAction.LEDGER_TRANSACTION_POSTED,
                request_id=request_id,
            )

    def void_role_leak_points(
        self,
        *,
        principal: AuthPrincipal,
        event_id: str,
        team_id: str,
        scope: Literal["round", "game", "selected_transactions"],
        reason: str,
        idempotency_key: str,
        round_id: str | None = None,
        transaction_ids: tuple[str, ...] = (),
        role_based_only: bool = True,
        request_id: str | None = None,
    ) -> tuple[ScoreTransaction, ...]:
        """Void eligible role-based transactions via compensating ROLE_LEAK_VOID entries."""
        _require_role(principal, _ADMIN_ONLY_ROLES, "void_role_leak_points")
        if scope == "round" and round_id is None:
            raise ValidationFailedError("round_id is required when scope='round'.")
        if scope == "selected_transactions" and not transaction_ids:
            raise ValidationFailedError(
                "transaction_ids must be non-empty when scope='selected_transactions'."
            )

        with self._db.write_transaction() as session:
            repo = ScoreLedgerRepository(session)
            if scope == "game":
                candidates = repo.list_team_transactions(event_id=event_id, team_id=team_id)
            elif scope == "round":
                candidates = repo.list_team_round_transactions(
                    event_id=event_id,
                    round_id=round_id or "",
                    team_id=team_id,
                )
            else:
                selected: list[ScoreTransaction] = []
                for tx_id in transaction_ids:
                    found = repo.get_by_id(tx_id)
                    if found is None or found.event_id != event_id or found.team_id != team_id:
                        raise NotFoundError(
                            f"Transaction '{tx_id}' not found for team '{team_id}'."
                        )
                    selected.append(found)
                candidates = tuple(selected)

            candidate_ids = tuple(tx.transaction_id for tx in candidates)
            already_reversed = {
                rev.reverses_transaction_id
                for rev in repo.list_reversals_for(
                    event_id=event_id,
                    transaction_ids=candidate_ids,
                )
                if rev.reverses_transaction_id is not None
            }

            voided: list[ScoreTransaction] = []
            for tx in candidates:
                if tx.event_type in (ScoringEventType.ROLE_LEAK_VOID, ScoringEventType.REVERSAL):
                    continue
                if role_based_only and tx.event_type not in ROLE_BASED_EVENT_TYPES:
                    continue
                if tx.transaction_id in already_reversed:
                    continue
                digest = hashlib.sha256(
                    f"{idempotency_key}\x1f{tx.transaction_id}".encode()
                ).hexdigest()[:40]
                per_tx_key = f"vl:{digest}"
                voided.append(
                    self._post_in_session(
                        repo,
                        session,
                        principal=principal,
                        event_id=event_id,
                        team_id=team_id,
                        round_id=tx.round_id,
                        event_type=ScoringEventType.ROLE_LEAK_VOID,
                        source_system=LedgerSourceSystem.MEMBER_8_JUDGE_ADMIN,
                        points_delta=-tx.points_delta,
                        reason=reason,
                        reference_id=tx.transaction_id,
                        reverses_transaction_id=tx.transaction_id,
                        idempotency_key=per_tx_key,
                        audit_action=AuditAction.ROLE_LEAK_VOIDED,
                        request_id=request_id,
                    )
                )
            return tuple(voided)

    def get_team_balance(self, *, event_id: str, team_id: str) -> Decimal:
        """Compute exact current team balance purely from immutable ledger entries."""
        with self._db.read_session() as session:
            return ScoreLedgerRepository(session).sum_team_points(
                event_id=event_id,
                team_id=team_id,
            )

    def list_team_history(self, *, event_id: str, team_id: str) -> tuple[ScoreTransaction, ...]:
        """Return recoverable immutable transaction history ordered chronologically."""
        with self._db.read_session() as session:
            return ScoreLedgerRepository(session).list_team_transactions(
                event_id=event_id,
                team_id=team_id,
            )

    def reconcile_team_balance(self, *, event_id: str, team_id: str) -> LedgerReconciliation:
        """Reconcile stored balance against chronological replay of immutable history."""
        with self._db.read_session() as session:
            repo = ScoreLedgerRepository(session)
            history = repo.list_team_transactions(event_id=event_id, team_id=team_id)
            stored_sum = repo.sum_team_points(event_id=event_id, team_id=team_id)
            strategy_sum = repo.sum_team_strategy_points(event_id=event_id, team_id=team_id)

        known_ids = {tx.transaction_id for tx in history}
        replay_total = Decimal("0.00")
        round_totals: dict[str | None, Decimal] = {}
        category_totals: dict[ScoringEventType, Decimal] = {}
        orphaned: list[str] = []

        for tx in history:
            replay_total += tx.points_delta
            round_totals[tx.round_id] = (
                round_totals.get(tx.round_id, Decimal("0.00")) + tx.points_delta
            ).quantize(Decimal("0.01"))
            category_totals[tx.event_type] = (
                category_totals.get(tx.event_type, Decimal("0.00")) + tx.points_delta
            ).quantize(Decimal("0.01"))
            if (
                tx.reverses_transaction_id is not None
                and tx.reverses_transaction_id not in known_ids
            ):
                orphaned.append(tx.transaction_id)

        replay_total = replay_total.quantize(Decimal("0.01"))
        sum_by_round = sum(round_totals.values(), Decimal("0.00")).quantize(Decimal("0.01"))
        sum_by_cat = sum(category_totals.values(), Decimal("0.00")).quantize(Decimal("0.01"))
        reconciled = replay_total == stored_sum == sum_by_round == sum_by_cat and not orphaned
        return LedgerReconciliation(
            event_id=event_id,
            team_id=team_id,
            transaction_count=len(history),
            total_points=replay_total,
            strategy_points_total=strategy_sum,
            round_totals=round_totals,
            category_totals=category_totals,
            reconciled=reconciled,
            orphaned_reversals=tuple(orphaned),
        )
