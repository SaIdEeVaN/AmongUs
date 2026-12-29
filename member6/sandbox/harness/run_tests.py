"""Minimal immutable runner harness executed inside the isolated Docker sandbox container.

Reads a length-bounded tar bundle from stdin containing:
- `src/<allowlisted files>` (participant code)
- `tests/<pristine hidden/visible tests>` (overlaid by worker, never participant-supplied)
- `meta.json` (per-run result nonce, timeout, test target)

Extracts strictly regular files into /work (tmpfs), runs pytest with isolated flags,
and emits one framed JSON result packet delimited by the per-run nonce on stdout.

Security note: participant Python code still shares an interpreter process with pytest
inside this container; combine with dual-UID/microVM isolation on the worker host.
"""

from __future__ import annotations

import io
import json
import os
import stat
import sys
import tarfile
import time
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

_WORK_ROOT = Path("/work")
_MAX_STDIN_BYTES = 32 * 1024 * 1024
_MAX_MEMBER_BYTES = 10 * 1024 * 1024
_MAX_TOTAL_BYTES = 32 * 1024 * 1024
_RESULT_START_PREFIX = "__AMONGUS_RESULT_START__"
_RESULT_END_PREFIX = "__AMONGUS_RESULT_END__"


def _safe_extract_tar(raw_tar: bytes, dest_root: Path) -> dict[str, Any]:
    meta: dict[str, Any] = {}
    total_extracted = 0

    with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:*") as tf:
        for member in tf.getmembers():
            # Reject symlinks, hardlinks, FIFOs, devices, and non-regular files.
            if not member.isfile():
                raise ValueError(f"Non-regular tar member rejected: {member.name}")
            if member.size < 0 or member.size > _MAX_MEMBER_BYTES:
                raise ValueError(f"Oversized tar member rejected: {member.name}")
            total_extracted += member.size
            if total_extracted > _MAX_TOTAL_BYTES:
                raise ValueError("Extracted bundle exceeds maximum byte budget")

            rel = PurePosixPath(member.name)
            if rel.is_absolute() or ".." in rel.parts or member.name.startswith("\\"):
                raise ValueError(f"Unsafe tar member path rejected: {member.name}")

            extracted = tf.extractfile(member)
            if extracted is None:
                raise ValueError(f"Unreadable tar member: {member.name}")
            content = extracted.read(_MAX_MEMBER_BYTES + 1)
            if len(content) > _MAX_MEMBER_BYTES:
                raise ValueError(f"Member expanded past limit: {member.name}")

            if member.name == "meta.json":
                meta = json.loads(content.decode("utf-8"))
                continue

            if not (member.name.startswith("src/") or member.name.startswith("tests/")):
                raise ValueError(f"Unexpected bundle prefix: {member.name}")

            target = (dest_root / rel).resolve()
            if not target.is_relative_to(dest_root.resolve()):
                raise ValueError(f"Target escapes /work: {member.name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "wb") as handle:
                handle.write(content)
            # Mark read-only best-effort (owner can still chmod inside same UID).
            os.chmod(target, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)

    return meta


class _ResultCollectorPlugin:
    def __init__(self) -> None:
        self.outcomes: list[dict[str, Any]] = []

    def pytest_runtest_logreport(self, report: Any) -> None:
        duration_ms = round(float(getattr(report, "duration", 0.0)) * 1000.0)
        if report.when == "call":
            outcome = "passed" if report.passed else "failed" if report.failed else "skipped"
            self.outcomes.append(
                {
                    "test_id": str(report.nodeid),
                    "outcome": outcome,
                    "duration_ms": max(0, duration_ms),
                }
            )
        elif report.when == "setup" and report.failed:
            self.outcomes.append(
                {
                    "test_id": str(report.nodeid),
                    "outcome": "error",
                    "duration_ms": max(0, duration_ms),
                }
            )
        elif report.when == "setup" and report.skipped:
            self.outcomes.append(
                {
                    "test_id": str(report.nodeid),
                    "outcome": "skipped",
                    "duration_ms": max(0, duration_ms),
                }
            )


def main() -> int:
    raw = sys.stdin.buffer.read(_MAX_STDIN_BYTES + 1)
    if len(raw) > _MAX_STDIN_BYTES or not raw:
        sys.stderr.write("Invalid or oversized stdin bundle.\n")
        return 2

    meta = _safe_extract_tar(raw, _WORK_ROOT)
    nonce = str(meta.get("result_nonce", ""))
    per_test_timeout = int(meta.get("timeout_seconds", 20))
    if not nonce:
        sys.stderr.write("Missing result nonce in bundle metadata.\n")
        return 2

    src_dir = _WORK_ROOT / "src"
    tests_dir = _WORK_ROOT / "tests"
    src_dir.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(src_dir))
    plugin = _ResultCollectorPlugin()
    start = time.monotonic()
    exit_code = int(
        pytest.main(
            [
                "-q",
                "--no-header",
                "-p",
                "no:cacheprovider",
                "-o",
                "addopts=",
                "--rootdir",
                str(tests_dir),
                f"--timeout={max(1, min(per_test_timeout, 20))}",
                str(tests_dir),
            ],
            plugins=[plugin],
        )
    )
    elapsed_ms = round((time.monotonic() - start) * 1000.0)

    packet = {
        "exit_code": exit_code,
        "duration_ms": max(0, elapsed_ms),
        "outcomes": plugin.outcomes,
    }
    sys.stdout.write(f"\n{_RESULT_START_PREFIX}:{nonce}\n")
    sys.stdout.write(json.dumps(packet, separators=(",", ":")))
    sys.stdout.write(f"\n{_RESULT_END_PREFIX}:{nonce}\n")
    sys.stdout.flush()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
