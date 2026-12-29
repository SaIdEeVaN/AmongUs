"""Repository for immutable judge tie-break rulings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError

from amongus_m6.core.errors import ConflictError
from amongus_m6.db.models import TieBreakRulingORM
from amongus_m6.domain.rankings import JudgeTieBreakRuling

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class PersistedTieBreakRuling:
    """Stored judge tie-break ruling record."""

    ruling_id: str
    event_id: str
    tied_team_ids: tuple[str, ...]
    ordered_winner_ids: tuple[str, ...]
    reason: str
    decided_by: str
    idempotency_key: str
    created_at_utc: datetime

    def to_domain(self) -> JudgeTieBreakRuling:
        """Convert persisted record to pure domain ruling used by ranking/prize engines."""
        return JudgeTieBreakRuling(
            ordered_team_ids=self.ordered_winner_ids,
            reason=self.reason,
        )


def _to_record(row: TieBreakRulingORM) -> PersistedTieBreakRuling:
    return PersistedTieBreakRuling(
        ruling_id=row.ruling_id,
        event_id=row.event_id,
        tied_team_ids=tuple(row.tied_team_ids_json),
        ordered_winner_ids=tuple(row.ordered_winner_ids_json),
        reason=row.reason,
        decided_by=row.decided_by,
        idempotency_key=row.idempotency_key,
        created_at_utc=row.created_at_utc,
    )


class TieBreakRepository:
    """Persists and queries append-only judge tie-break decisions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, ruling: PersistedTieBreakRuling) -> PersistedTieBreakRuling:
        row = TieBreakRulingORM(
            ruling_id=ruling.ruling_id,
            event_id=ruling.event_id,
            tied_team_ids_json=sorted(ruling.tied_team_ids),
            ordered_winner_ids_json=list(ruling.ordered_winner_ids),
            reason=ruling.reason,
            decided_by=ruling.decided_by,
            idempotency_key=ruling.idempotency_key,
            created_at_utc=ruling.created_at_utc,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "A tie-break ruling with this idempotency key already exists."
            ) from exc
        return _to_record(row)

    def get_by_idempotency_key(
        self,
        *,
        event_id: str,
        idempotency_key: str,
    ) -> PersistedTieBreakRuling | None:
        stmt = select(TieBreakRulingORM).where(
            TieBreakRulingORM.event_id == event_id,
            TieBreakRulingORM.idempotency_key == idempotency_key,
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        return _to_record(row) if row is not None else None

    def list_event_rulings(self, *, event_id: str) -> tuple[JudgeTieBreakRuling, ...]:
        """Return rulings newest-first so superseding judge rulings take precedence."""
        stmt = (
            select(TieBreakRulingORM)
            .where(TieBreakRulingORM.event_id == event_id)
            .order_by(desc(TieBreakRulingORM.created_at_utc), desc(TieBreakRulingORM.ruling_id))
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_record(row).to_domain() for row in rows)
