"""Generic repository protocol establishing the Phase 1 data-access boundary."""

from __future__ import annotations

from typing import Protocol, TypeVar

EntityT = TypeVar("EntityT", covariant=True)
IdT = TypeVar("IdT", contravariant=True)


class ReadRepository(Protocol[EntityT, IdT]):
    """Read-only repository interface."""

    def get_by_id(self, entity_id: IdT) -> EntityT | None:
        """Fetch an entity by identifier, or None if absent."""
        ...
