"""Append-only repository for hash-chain-ready audit events."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from amongus_m6.core.errors import ConflictError
from amongus_m6.db.models import AuditEventORM
from amongus_m6.domain.contracts import AuditEvent
from amongus_m6.domain.enums import AuditAction

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _to_audit_event(row: AuditEventORM) -> AuditEvent:
    return AuditEvent(
        audit_id=row.audit_id,
        event_id=row.event_id,
        action=AuditAction(row.action),
        actor_id=row.actor_id,
        actor_role=row.actor_role,
        resource_type=row.resource_type,
        resource_id=row.resource_id,
        reason=row.reason,
        request_id=row.request_id,
        metadata=dict(row.metadata_json),
        prev_hash=row.prev_hash,
        entry_hash=row.entry_hash,
        occurred_at_utc=row.occurred_at_utc,
    )


class AuditEventRepository:
    """Append-only audit repository — intentionally exposes NO update or delete methods."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_latest_hash_and_seq(self, event_id: str) -> tuple[int, str | None]:
        stmt = (
            select(AuditEventORM.seq, AuditEventORM.entry_hash)
            .where(AuditEventORM.event_id == event_id)
            .order_by(AuditEventORM.seq.desc())
            .limit(1)
        )
        row = self._session.execute(stmt).first()
        if row is None:
            return 0, None
        return int(row[0]), row[1]

    def append(self, event: AuditEvent) -> AuditEvent:
        max_seq_stmt = select(func.coalesce(func.max(AuditEventORM.seq), 0)).where(
            AuditEventORM.event_id == event.event_id
        )
        next_seq = int(self._session.execute(max_seq_stmt).scalar_one()) + 1

        row = AuditEventORM(
            audit_id=event.audit_id,
            event_id=event.event_id,
            seq=next_seq,
            action=event.action.value,
            actor_id=event.actor_id,
            actor_role=event.actor_role,
            resource_type=event.resource_type,
            resource_id=event.resource_id,
            reason=event.reason,
            request_id=event.request_id,
            metadata_json=dict(event.metadata),
            prev_hash=event.prev_hash,
            entry_hash=event.entry_hash,
            occurred_at_utc=event.occurred_at_utc,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError("Duplicate audit_id or audit sequence conflict.") from exc
        return _to_audit_event(row)

    def list_events(self, *, event_id: str, limit: int = 50) -> tuple[AuditEvent, ...]:
        bounded_limit = max(1, min(limit, 500))
        stmt = (
            select(AuditEventORM)
            .where(AuditEventORM.event_id == event_id)
            .order_by(AuditEventORM.seq.desc())
            .limit(bounded_limit)
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_audit_event(row) for row in rows)

    def list_all_events_ascending(self, *, event_id: str) -> tuple[AuditEvent, ...]:
        """Return the complete event audit chain from genesis (seq=1) to head."""
        stmt = (
            select(AuditEventORM)
            .where(AuditEventORM.event_id == event_id)
            .order_by(AuditEventORM.seq.asc())
        )
        rows = self._session.execute(stmt).scalars().all()
        return tuple(_to_audit_event(row) for row in rows)
