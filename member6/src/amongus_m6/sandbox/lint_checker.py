"""Static-only Ruff lint-baseline verifier (never executes untrusted participant code)."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess  # nosec B404 — invoked strictly with shell=False and explicit args
import sys
import tempfile
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from amongus_m6.sandbox.zip_validator import (
    ZipValidationError,
    ZipValidationLimits,
    validate_submission_zip,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

WarningKey = tuple[str, str, str]  # (normalized_rel_path, rule_code, message)
_DEFAULT_SELECT = "E,F,W,B"


@dataclass(frozen=True, slots=True)
class LintCheckResult:
    """Explicit lint check result (never assumed clean when lint_ran=False)."""

    lint_ran: bool = False
    new_lint_warnings: int = 0


class LintCheckerPort(Protocol):
    """Port for static lint-baseline comparison against a submission ZIP."""

    def check_submission(
        self,
        *,
        archive_bytes: bytes,
        allowlist_paths: tuple[str, ...],
        baseline_archive_bytes: bytes | None = None,
        baseline_warnings: Mapping[WarningKey, int] | None = None,
        limits: ZipValidationLimits | None = None,
    ) -> LintCheckResult:
        """Compare static lint warnings in the submission against baseline."""
        ...


def _resolve_ruff_binary(configured: str | None) -> str | None:
    if configured:
        found = shutil.which(configured)
        if found:
            return str(Path(found).resolve())
        candidate = Path(configured)
        return str(candidate.resolve()) if candidate.is_file() else None
    # Do NOT resolve() sys.executable — inside a venv it symlinks to base Python outside .venv/bin.
    sibling = Path(sys.executable).parent / "ruff"
    if sibling.is_file() and os.access(sibling, os.X_OK):
        return str(sibling.resolve())
    found = shutil.which("ruff")
    return str(Path(found).resolve()) if found else None


def _extract_allowlisted_py_files(
    archive_bytes: bytes,
    allowlist_paths: tuple[str, ...],
    dest_dir: Path,
    limits: ZipValidationLimits | None,
) -> list[str]:
    validated = validate_submission_zip(
        archive_bytes,
        allowlist_paths=allowlist_paths,
        limits=limits,
    )
    py_files: list[str] = []
    dest_root = dest_dir.resolve()
    with zipfile.ZipFile(io.BytesIO(archive_bytes), mode="r") as zf:
        for rel_path in validated.allowlisted_files:
            if not rel_path.endswith(".py"):
                continue
            target = (dest_root / rel_path).resolve()
            if dest_root not in target.parents:
                raise ZipValidationError("PATH_TRAVERSAL", f"Escaping extract path: '{rel_path}'.")
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            target.write_bytes(zf.read(rel_path))
            os.chmod(target, 0o600)
            py_files.append(rel_path)
    return py_files


class RuffLintChecker:
    """Runs isolated `ruff check` purely for static AST lint comparison against baseline.

    Multiset difference `(current_counts - baseline_counts)` keyed by
    `(rel_path, code, message)` ensures that fixing one old warning while
    introducing one new warning still reports `new_lint_warnings=1`.
    Fails closed (`lint_ran=False`) if `ruff` is missing, times out, or errors.
    """

    def __init__(
        self,
        *,
        ruff_binary: str | None = None,
        select_rules: str = _DEFAULT_SELECT,
        timeout_seconds: int = 10,
    ) -> None:
        self._ruff_binary = ruff_binary
        self._select_rules = select_rules
        self._timeout_seconds = max(1, timeout_seconds)

    def _scan_archive(
        self,
        *,
        ruff_bin: str,
        archive_bytes: bytes,
        allowlist_paths: tuple[str, ...],
        limits: ZipValidationLimits | None,
    ) -> Counter[WarningKey] | None:
        with tempfile.TemporaryDirectory(prefix="amongus_lint_") as tmp:
            temp_root = Path(tmp)
            os.chmod(temp_root, 0o700)
            py_files = _extract_allowlisted_py_files(
                archive_bytes, allowlist_paths, temp_root, limits
            )
            if not py_files:
                return Counter()

            cmd = [
                ruff_bin,
                "check",
                "--isolated",
                "--no-cache",
                "--select",
                self._select_rules,
                "--output-format",
                "json",
                *py_files,
            ]
            # Strip host environment completely; static ruff analysis needs no secrets or PATH.
            env = {"PATH": "", "NO_COLOR": "1", "RUFF_NO_CACHE": "true"}
            proc = subprocess.run(  # noqa: S603  # nosec B603 — static AST tool, shell=False
                cmd,
                cwd=temp_root,
                env=env,
                shell=False,
                capture_output=True,
                text=True,
                timeout=self._timeout_seconds,
                check=False,
            )
            if proc.returncode not in (0, 1):
                return None

            raw = proc.stdout.strip()
            if not raw:
                return Counter() if proc.returncode == 0 else None
            payload = json.loads(raw)
            if not isinstance(payload, list):
                return None

            resolved_root = temp_root.resolve()
            counts: Counter[WarningKey] = Counter()
            for item in payload:
                if not isinstance(item, dict):
                    return None
                filename = str(item.get("filename", ""))
                code = str(item.get("code", "") or "UNKNOWN")
                message = str(item.get("message", "")).strip()
                try:
                    rel = Path(filename).resolve().relative_to(resolved_root).as_posix()
                except ValueError:
                    rel = filename
                counts[(rel, code, message)] += 1
            return counts

    def check_submission(
        self,
        *,
        archive_bytes: bytes,
        allowlist_paths: tuple[str, ...],
        baseline_archive_bytes: bytes | None = None,
        baseline_warnings: Mapping[WarningKey, int] | None = None,
        limits: ZipValidationLimits | None = None,
    ) -> LintCheckResult:
        """Scan submission (and optional baseline archive) with isolated Ruff; fail closed."""
        ruff_bin = _resolve_ruff_binary(self._ruff_binary)
        if ruff_bin is None:
            return LintCheckResult(lint_ran=False, new_lint_warnings=0)

        try:
            current_counts = self._scan_archive(
                ruff_bin=ruff_bin,
                archive_bytes=archive_bytes,
                allowlist_paths=allowlist_paths,
                limits=limits,
            )
            if current_counts is None:
                return LintCheckResult(lint_ran=False, new_lint_warnings=0)

            if baseline_archive_bytes is not None:
                base_counts = self._scan_archive(
                    ruff_bin=ruff_bin,
                    archive_bytes=baseline_archive_bytes,
                    allowlist_paths=allowlist_paths,
                    limits=limits,
                )
                if base_counts is None:
                    return LintCheckResult(lint_ran=False, new_lint_warnings=0)
            elif baseline_warnings is not None:
                base_counts = Counter(
                    {key: max(0, int(val)) for key, val in baseline_warnings.items()}
                )
            else:
                base_counts = Counter()
        except (OSError, subprocess.TimeoutExpired, ZipValidationError, ValueError):
            return LintCheckResult(lint_ran=False, new_lint_warnings=0)

        new_warnings = sum((current_counts - base_counts).values())
        return LintCheckResult(lint_ran=True, new_lint_warnings=new_warnings)
