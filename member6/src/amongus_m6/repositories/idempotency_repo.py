"""Repository for generic API-level idempotency receipts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from amongus_m6.core.errors import ConflictError
from amongus_m6.db.models import IdempotencyKeyORM

if TYPE_CHECKING:
    from datetime import datetime

    from sqlalchemy.orm import Session


@dataclass(frozen=True, slots=True)
class IdempotencyReceipt:
    """Stored receipt for a previously processed idempotent request."""

    scope: str
    idempotency_key: str
    request_sha256: str
    resource_id: str | None
    status_code: int
    created_at_utc: datetime


class IdempotencyRepository:
    """Persists idempotency keys to protect state-changing endpoints against retries."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, *, scope: str, idempotency_key: str) -> IdempotencyReceipt | None:
        stmt = select(IdempotencyKeyORM).where(
            IdempotencyKeyORM.scope == scope,
            IdempotencyKeyORM.idempotency_key == idempotency_key,
        )
        row = self._session.execute(stmt).scalar_one_or_none()
        if row is None:
            return None
        return IdempotencyReceipt(
            scope=row.scope,
            idempotency_key=row.idempotency_key,
            request_sha256=row.request_sha256,
            resource_id=row.resource_id,
            status_code=row.status_code,
            created_at_utc=row.created_at_utc,
        )

    def record(self, receipt: IdempotencyReceipt) -> IdempotencyReceipt:
        row = IdempotencyKeyORM(
            scope=receipt.scope,
            idempotency_key=receipt.idempotency_key,
            request_sha256=receipt.request_sha256,
            resource_id=receipt.resource_id,
            status_code=receipt.status_code,
            created_at_utc=receipt.created_at_utc,
        )
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError("Idempotency key already recorded for this scope.") from exc
        return receipt
