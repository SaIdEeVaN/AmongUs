"""Append-only repository for centralized points ledger transactions."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from amongus_m6.core.errors import ConflictError
from amongus_m6.db.models import ScoreTransactionORM
from amongus_m6.domain.contracts import ScoreTransaction
from amongus_m6.domain.enums import LedgerSourceSystem, ScoringEventType

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _to_transaction(row: ScoreTransactionORM) -> ScoreTransaction:
    return ScoreTransaction(
        transaction_id=row.transaction_id,
        event_id=row.event_id,
        round_id=row.round_id,
        team_id=row.team_id,
        event_type=ScoringEventType(row.event_type),
        source_system=LedgerSourceSystem(row.source_system),
        points_delta=row.points_delta,
        reason=row.reason,
        actor_id=row.actor_id,
        reference_id=row.reference_id,
        reverses_transaction_id=row.reverses_transaction_id,
        idempotency_key=row.idempotency_key,
        created_at_utc=row.created_at_utc,
    )


class ScoreLedgerRepository:
    """Append-only repository — intentionally exposes NO update or delete methods."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, tx: ScoreTransaction) -> ScoreTransaction:
        row = ScoreTransactionORM(
            transaction_id=tx.transaction_id,
            event_id=tx.event_id,
            round_id=tx.round_id,
            team_id=tx.team_id,
            event_type=tx.event_type.value,
            source_system=tx.source_system.value,
            points_delta=tx.points_delta,
            reason=tx.reason,
            actor_id=tx.actor_id,
            reference_id=tx.reference_id,
            reverses_transaction_id=tx.reverses_transaction_id,
            idempotency_key=tx.idempotency_key,
            created_at_utc=tx.created_at_utc,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "Duplicate transaction ID, duplicate idempotency key, "
                "or invalid reversal reference."
            ) from exc
        return _to_transaction(row)

    def get_by_id(self, transaction_id: str) -> ScoreTransaction | None:
        row = self._session.get(ScoreTransactionORM, transaction_id)
        return _to_transaction(row) if row is not None else None

    def get_by_idempotency_key(
        self,
        *,
        event_id: str,
        idempotency_key: str,
    ) -> ScoreTransaction | None:
        stmt = select(ScoreTransactionORM).where(
            ScoreTransactionORM.event_id == event_id,
            ScoreTransactionORM.idempotency_key == idempotency_key,
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        return _to_transaction(row) if row is not None else None

    def list_team_transactions(
        self,
        *,
        event_id: str,
        team_id: str,
    ) -> tuple[ScoreTransaction, ...]:
        stmt = (
            select(ScoreTransactionORM)
            .where(
                ScoreTransactionORM.event_id == event_id,
                ScoreTransactionORM.team_id == team_id,
            )
            .order_by(
                ScoreTransactionORM.created_at_utc.asc(),
                ScoreTransactionORM.transaction_id.asc(),
            )
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_transaction(row) for row in rows)

    def list_team_round_transactions(
        self,
        *,
        event_id: str,
        round_id: str,
        team_id: str,
    ) -> tuple[ScoreTransaction, ...]:
        stmt = (
            select(ScoreTransactionORM)
            .where(
                ScoreTransactionORM.event_id == event_id,
                ScoreTransactionORM.round_id == round_id,
                ScoreTransactionORM.team_id == team_id,
            )
            .order_by(
                ScoreTransactionORM.created_at_utc.asc(),
                ScoreTransactionORM.transaction_id.asc(),
            )
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_transaction(row) for row in rows)

    def list_event_transactions(self, *, event_id: str) -> tuple[ScoreTransaction, ...]:
        """Return all immutable ledger transactions for an event (single-query aggregation)."""
        stmt = (
            select(ScoreTransactionORM)
            .where(ScoreTransactionORM.event_id == event_id)
            .order_by(
                ScoreTransactionORM.created_at_utc.asc(),
                ScoreTransactionORM.transaction_id.asc(),
            )
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_transaction(row) for row in rows)

    def list_event_score_rows(
        self,
        *,
        event_id: str,
    ) -> tuple[tuple[str, str, str | None, Decimal], ...]:
        """Fetch lightweight `(transaction_id, team_id, round_id, points_delta)` tuples.

        Skips ORM hydration and Pydantic re-validation on read-only leaderboard hot paths.
        """
        stmt = select(
            ScoreTransactionORM.transaction_id,
            ScoreTransactionORM.team_id,
            ScoreTransactionORM.round_id,
            ScoreTransactionORM.points_delta,
        ).where(ScoreTransactionORM.event_id == event_id)
        rows = self._session.execute(stmt).all()
        return tuple((row[0], row[1], row[2], row[3]) for row in rows)

    def list_reversals_for(
        self,
        *,
        event_id: str,
        transaction_ids: tuple[str, ...],
    ) -> tuple[ScoreTransaction, ...]:
        if not transaction_ids:
            return ()
        stmt = select(ScoreTransactionORM).where(
            ScoreTransactionORM.event_id == event_id,
            ScoreTransactionORM.reverses_transaction_id.in_(transaction_ids),
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_transaction(row) for row in rows)

    def sum_team_points(self, *, event_id: str, team_id: str) -> Decimal:
        """Sum exact Decimal ledger deltas in Python (immune to SQLite float rounding)."""
        stmt = select(ScoreTransactionORM.points_delta).where(
            ScoreTransactionORM.event_id == event_id,
            ScoreTransactionORM.team_id == team_id,
        )
        total = Decimal("0.00")
        for delta in self._session.execute(stmt).scalars().all():
            total += delta
        return total.quantize(Decimal("0.01"))

    def sum_team_strategy_points(self, *, event_id: str, team_id: str) -> Decimal:
        """Return cumulative judge_strategy_score points for enforcing the max-10 cap."""
        stmt = select(ScoreTransactionORM.points_delta).where(
            ScoreTransactionORM.event_id == event_id,
            ScoreTransactionORM.team_id == team_id,
            ScoreTransactionORM.event_type == ScoringEventType.JUDGE_STRATEGY_SCORE.value,
        )
        total = Decimal("0.00")
        for delta in self._session.execute(stmt).scalars().all():
            total += delta
        return total.quantize(Decimal("0.01"))
