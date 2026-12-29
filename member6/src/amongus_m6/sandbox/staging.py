"""Safe unextracted archive storage for validated submissions (no host code extraction)."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,63}$")


def _check_segment(value: str, label: str) -> str:
    if not _SAFE_SEGMENT_RE.match(value):
        raise ValueError(f"Unsafe {label} path segment: '{value}'")
    return value


class SubmissionArchiveStore:
    """Stores validated ZIP archives atomically with restrictive permissions (0700/0600)."""

    def __init__(self, root_dir: str | Path) -> None:
        self._root = Path(root_dir).resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        os.chmod(self._root, 0o700)

    def _target_path(self, *, event_id: str, round_id: str, submission_id: str) -> Path:
        ev = _check_segment(event_id, "event_id")
        rd = _check_segment(round_id, "round_id")
        sub = _check_segment(submission_id, "submission_id")
        candidate = (self._root / ev / rd / sub / "archive.zip").resolve()
        if not candidate.is_relative_to(self._root):
            raise ValueError("Resolved staging path escapes staging root")
        return candidate

    def save_archive(
        self,
        *,
        event_id: str,
        round_id: str,
        submission_id: str,
        archive_bytes: bytes,
    ) -> Path:
        """Atomically persist validated archive bytes without extracting any files."""
        target = self._target_path(
            event_id=event_id,
            round_id=round_id,
            submission_id=submission_id,
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(target.parent, 0o700)

        fd, tmp_name = tempfile.mkstemp(prefix=".upload-", suffix=".tmp", dir=target.parent)
        tmp_path = Path(tmp_name)
        try:
            os.chmod(tmp_path, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(archive_bytes)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, target)
            return target
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

    def exists(self, *, event_id: str, round_id: str, submission_id: str) -> bool:
        target = self._target_path(
            event_id=event_id,
            round_id=round_id,
            submission_id=submission_id,
        )
        return target.is_file()

    def read_archive(
        self,
        *,
        event_id: str,
        round_id: str,
        submission_id: str,
        max_bytes: int | None = None,
    ) -> bytes:
        """Read staged validated archive bytes safely (verifying size cap if provided)."""
        target = self._target_path(
            event_id=event_id,
            round_id=round_id,
            submission_id=submission_id,
        )
        if not target.is_file():
            raise FileNotFoundError(f"Staged archive not found for submission '{submission_id}'.")
        size = target.stat().st_size
        if max_bytes is not None and size > max_bytes:
            raise ValueError(f"Staged archive exceeds expected limit ({size} > {max_bytes}).")
        return target.read_bytes()

    def delete_archive(self, *, event_id: str, round_id: str, submission_id: str) -> None:
        """Safely remove a staged archive (e.g. on DB rollback)."""
        target = self._target_path(
            event_id=event_id,
            round_id=round_id,
            submission_id=submission_id,
        )
        target.unlink(missing_ok=True)
        if target.parent.exists() and not any(target.parent.iterdir()):
            target.parent.rmdir()
