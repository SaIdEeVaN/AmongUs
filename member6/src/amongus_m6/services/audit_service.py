"""Hash-chained append-only audit service sharing caller DB transactions."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from amongus_m6.domain.contracts import AuditEvent
from amongus_m6.repositories.audit_repo import AuditEventRepository

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.orm import Session

    from amongus_m6.domain.enums import AuditAction


def compute_audit_hash(
    *,
    prev_hash: str | None,
    audit_id: str,
    event_id: str,
    action: str,
    actor_id: str,
    actor_role: str,
    resource_type: str,
    resource_id: str,
    reason: str | None,
    metadata: dict[str, Any],
    occurred_at_utc: datetime,
) -> str:
    """Compute a deterministic SHA-256 chain hash over canonical audit fields."""
    payload = {
        "prev_hash": prev_hash,
        "audit_id": audit_id,
        "event_id": event_id,
        "action": action,
        "actor_id": actor_id,
        "actor_role": actor_role,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "reason": reason,
        "metadata": metadata,
        "occurred_at_utc": occurred_at_utc.isoformat(),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class AuditChainVerification:
    """Outcome of verifying an event's audit hash chain."""

    event_id: str
    event_count: int
    valid: bool
    broken_audit_id: str | None = None


class AuditService:
    """Records and verifies tamper-evident hash-chained audit events."""

    @staticmethod
    def append_in_session(
        session: Session,
        *,
        event_id: str,
        action: AuditAction,
        actor_id: str,
        actor_role: str,
        resource_type: str,
        resource_id: str,
        occurred_at_utc: datetime,
        reason: str | None = None,
        request_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        audit_id: str | None = None,
    ) -> AuditEvent:
        """Append one hash-chained audit record inside an active write transaction."""
        repo = AuditEventRepository(session)
        _, prev_hash = repo.get_latest_hash_and_seq(event_id)
        final_id = audit_id or f"aud-{uuid.uuid4().hex}"
        safe_metadata = dict(metadata or {})
        entry_hash = compute_audit_hash(
            prev_hash=prev_hash,
            audit_id=final_id,
            event_id=event_id,
            action=action.value,
            actor_id=actor_id,
            actor_role=actor_role,
            resource_type=resource_type,
            resource_id=resource_id,
            reason=reason,
            metadata=safe_metadata,
            occurred_at_utc=occurred_at_utc,
        )
        event = AuditEvent(
            audit_id=final_id,
            event_id=event_id,
            action=action,
            actor_id=actor_id,
            actor_role=actor_role,
            resource_type=resource_type,
            resource_id=resource_id,
            reason=reason,
            request_id=request_id,
            metadata=safe_metadata,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
            occurred_at_utc=occurred_at_utc,
        )
        return repo.append(event)

    @staticmethod
    def verify_chain(
        session: Session, *, event_id: str, limit: int | None = None
    ) -> AuditChainVerification:
        """Verify linkage and SHA-256 integrity across the full chain (or newest `limit` tail)."""
        repo = AuditEventRepository(session)
        if limit is None:
            events = repo.list_all_events_ascending(event_id=event_id)
        else:
            # Repo returns newest-first; reverse to verify tail oldest -> newest.
            events = tuple(reversed(repo.list_events(event_id=event_id, limit=limit)))
        expected_prev: str | None = None
        for idx, ev in enumerate(events):
            if (idx == 0 and limit is None and ev.prev_hash is not None) or (
                idx > 0 and ev.prev_hash != expected_prev
            ):
                return AuditChainVerification(
                    event_id=event_id,
                    event_count=len(events),
                    valid=False,
                    broken_audit_id=ev.audit_id,
                )
            recomputed = compute_audit_hash(
                prev_hash=ev.prev_hash,
                audit_id=ev.audit_id,
                event_id=ev.event_id,
                action=ev.action.value,
                actor_id=ev.actor_id,
                actor_role=ev.actor_role,
                resource_type=ev.resource_type,
                resource_id=ev.resource_id,
                reason=ev.reason,
                metadata=ev.metadata,
                occurred_at_utc=ev.occurred_at_utc,
            )
            if ev.entry_hash != recomputed:
                return AuditChainVerification(
                    event_id=event_id,
                    event_count=len(events),
                    valid=False,
                    broken_audit_id=ev.audit_id,
                )
            expected_prev = ev.entry_hash
        return AuditChainVerification(event_id=event_id, event_count=len(events), valid=True)
