"""Typed request/response models for isolated sandbox test execution."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from amongus_m6.domain.enums import TestOutcome


class SandboxExecutionStatus(StrEnum):
    """High-level execution outcome reported by a sandbox runner."""

    COMPLETED = "completed"
    TIMEOUT = "timeout"
    OOM_KILLED = "oom_killed"
    INTEGRITY_ERROR = "integrity_error"
    INFRA_ERROR = "infra_error"


@dataclass(frozen=True, slots=True)
class SandboxLimits:
    """Resource and safety limits enforced on every execution container."""

    memory_limit: str = "256m"
    cpu_limit: float = 1.0
    pids_limit: int = 128
    timeout_seconds: int = 20
    tmpfs_size: str = "64m"
    max_output_bytes: int = 256 * 1024
    nofile_limit: int = 256
    fsize_limit_bytes: int = 16 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class SandboxTestCaseOutcome:
    """Single parsed test outcome returned by the immutable container harness."""

    test_id: str
    outcome: TestOutcome
    duration_ms: int


@dataclass(frozen=True, slots=True)
class SandboxExecutionResult:
    """Structured result of one isolated container test run."""

    status: SandboxExecutionStatus
    exit_code: int | None
    timed_out: bool
    oom_killed: bool
    duration_ms: int
    stdout: str
    stderr: str
    stdout_truncated: bool
    stderr_truncated: bool
    outcomes: tuple[SandboxTestCaseOutcome, ...]
    container_name: str
    cleanup_succeeded: bool
    bundle_sha256: str
