"""Port abstraction isolating untrusted submission execution from the API tier."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SandboxHealth:
    """Non-sensitive sandbox readiness status."""

    enabled: bool
    runtime: str
    reachable: bool
    detail: str


class SandboxRunnerPort(Protocol):
    """Execution boundary implemented by hardened Docker worker runners in Phase 2."""

    def health_check(self) -> SandboxHealth:
        """Report sandbox configuration and daemon status without executing user code."""
        ...


class DisabledSandboxAdapter:
    """Phase 1 default adapter ensuring no untrusted code runs in the API process."""

    def health_check(self) -> SandboxHealth:
        return SandboxHealth(
            enabled=False,
            runtime="disabled",
            reachable=True,
            detail="Sandbox execution disabled in API foundation phase (Phase 2 worker plane).",
        )
