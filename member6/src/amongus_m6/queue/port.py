"""Queue port abstraction for durable submission dispatch (DB lease & Redis adapters)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class QueueHealth:
    """Non-sensitive queue readiness status."""

    backend: str
    reachable: bool
    pending_depth: int | None = None


class QueuePort(Protocol):
    """Port implemented by DB-backed lease queue and optional Redis Streams adapter."""

    def health_check(self) -> QueueHealth:
        """Verify queue connectivity without mutating queued jobs."""
        ...


class NoopQueueAdapter:
    """Phase 1 placeholder queue adapter before durable job tables are added in Phase 2."""

    def __init__(self, backend: str = "db") -> None:
        self._backend = backend

    def health_check(self) -> QueueHealth:
        return QueueHealth(backend=self._backend, reachable=True, pending_depth=0)
