"""Defense-in-depth ZIP validation preventing path traversal, bombs, and forbidden files.

Does NOT extract untrusted files onto the host filesystem. Validates the archive in
streamed memory chunks against strict byte budgets, Unix mode bits, CRC integrity,
and the explicit Member 5 source-file allowlist.
"""

from __future__ import annotations

import hashlib
import io
import re
import stat
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")

_FORBIDDEN_FILENAMES = frozenset(
    {
        "conftest.py",
        "sitecustomize.py",
        "usercustomize.py",
        "pytest.ini",
        "pyproject.toml",
        "setup.py",
        "setup.cfg",
        ".env",
    }
)
_FORBIDDEN_EXTENSIONS = frozenset(
    {
        ".pyc",
        ".pyo",
        ".pyd",
        ".so",
        ".dll",
        ".dylib",
        ".pth",
        ".whl",
        ".egg",
        ".zip",
        ".tar",
        ".gz",
        ".bz2",
        ".xz",
        ".7z",
        ".exe",
        ".sh",
    }
)
_FORBIDDEN_TOP_DIRS = frozenset({"tests", ".git", "__pycache__", ".venv", "venv"})
_READ_CHUNK_BYTES = 64 * 1024
_RATIO_CHECK_MIN_COMPRESSED = 1024


class ZipValidationError(ValueError):
    """Raised when an uploaded archive violates structural or security rules."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class ZipValidationLimits:
    """Configurable archive safety limits."""

    max_compressed_bytes: int = 5 * 1024 * 1024
    max_uncompressed_bytes: int = 25 * 1024 * 1024
    max_file_bytes: int = 5 * 1024 * 1024
    max_entries: int = 200
    max_compression_ratio: int = 50


@dataclass(frozen=True, slots=True)
class ValidatedArchive:
    """Summary of a validated (unextracted) submission ZIP archive."""

    archive_sha256: str
    compressed_bytes: int
    uncompressed_bytes: int
    file_count: int
    allowlisted_files: tuple[str, ...]


def _normalize_member_path(raw_name: str) -> str:
    if not raw_name or _CONTROL_CHAR_RE.search(raw_name):
        raise ZipValidationError("INVALID_PATH", "Archive entry name contains invalid characters.")
    if "\\" in raw_name or _DRIVE_PREFIX_RE.match(raw_name):
        raise ZipValidationError("PATH_TRAVERSAL", f"Disallowed path syntax: '{raw_name}'.")
    if raw_name.startswith("/"):
        raise ZipValidationError("PATH_TRAVERSAL", f"Absolute paths are forbidden: '{raw_name}'.")

    parts = raw_name.split("/")
    for part in parts:
        if part in ("..", ".") and raw_name != "./":
            raise ZipValidationError("PATH_TRAVERSAL", f"Traversal segment in '{raw_name}'.")
        if part == "":
            continue

    normalized = PurePosixPath(raw_name).as_posix()
    if normalized.startswith("/") or normalized == ".." or "/../" in f"/{normalized}/":
        raise ZipValidationError("PATH_TRAVERSAL", f"Escaping path rejected: '{raw_name}'.")
    if normalized in ("", "."):
        raise ZipValidationError("INVALID_PATH", "Empty or root archive entry rejected.")
    return normalized


def _is_forbidden_path(rel_path: str) -> str | None:
    posix = PurePosixPath(rel_path)
    lower_parts = [part.lower() for part in posix.parts]
    if any(part.startswith(".") for part in posix.parts):
        return "Dotfiles and hidden directories are forbidden"
    if lower_parts[0] in _FORBIDDEN_TOP_DIRS:
        return f"Directory '{lower_parts[0]}/' is forbidden"
    if posix.name.lower() in _FORBIDDEN_FILENAMES:
        return f"File '{posix.name}' is forbidden"
    if posix.suffix.lower() in _FORBIDDEN_EXTENSIONS:
        return f"Extension '{posix.suffix}' is forbidden"
    return None


def _check_unix_mode(info: zipfile.ZipInfo, rel_path: str) -> None:
    # external_attr stores POSIX st_mode in the upper 16 bits when created on Unix (or by tools).
    mode = info.external_attr >> 16
    if mode == 0:
        return
    file_type = stat.S_IFMT(mode)
    if file_type != 0 and file_type != stat.S_IFREG:
        raise ZipValidationError(
            "UNSAFE_FILE_TYPE",
            f"Non-regular archive entry rejected (symlink/device/FIFO): '{rel_path}'.",
        )
    if mode & (stat.S_ISUID | stat.S_ISGID):
        raise ZipValidationError(
            "UNSAFE_FILE_MODE",
            f"Setuid/setgid archive entry rejected: '{rel_path}'.",
        )


def validate_submission_zip(
    archive_bytes: bytes,
    *,
    allowlist_paths: Iterable[str],
    limits: ZipValidationLimits | None = None,
) -> ValidatedArchive:
    """Validate raw ZIP bytes without extracting untrusted files to disk."""
    cfg = limits or ZipValidationLimits()
    compressed_size = len(archive_bytes)
    if compressed_size == 0:
        raise ZipValidationError("EMPTY_UPLOAD", "Uploaded archive is empty.")
    if compressed_size > cfg.max_compressed_bytes:
        raise ZipValidationError(
            "UPLOAD_TOO_LARGE",
            f"Uploaded archive exceeds {cfg.max_compressed_bytes} bytes.",
        )

    normalized_allowlist = frozenset(_normalize_member_path(p) for p in allowlist_paths)
    if not normalized_allowlist:
        raise ZipValidationError(
            "EMPTY_ALLOWLIST",
            "Submission allowlist is empty; refusing upload (fail-closed).",
        )

    buf = io.BytesIO(archive_bytes)
    if not zipfile.is_zipfile(buf):
        raise ZipValidationError("INVALID_ZIP", "Uploaded payload is not a valid ZIP archive.")

    buf.seek(0)
    try:
        with zipfile.ZipFile(buf, mode="r") as zf:
            infos = zf.infolist()
            if len(infos) == 0:
                raise ZipValidationError("EMPTY_ZIP", "ZIP archive contains no entries.")
            if len(infos) > cfg.max_entries:
                raise ZipValidationError(
                    "TOO_MANY_ENTRIES",
                    f"ZIP archive contains {len(infos)} entries (limit {cfg.max_entries}).",
                )

            seen_lower: set[str] = set()
            accepted_files: list[str] = []
            total_actual_bytes = 0

            for info in infos:
                if info.flag_bits & 0x1:
                    raise ZipValidationError(
                        "ENCRYPTED_ENTRY",
                        f"Encrypted archive entry rejected: '{info.filename}'.",
                    )
                if info.is_dir():
                    # Validate directory names against traversal/hidden dirs too.
                    dir_path = info.filename.rstrip("/")
                    if dir_path:
                        normalized_dir = _normalize_member_path(dir_path)
                        dir_forbidden = _is_forbidden_path(normalized_dir)
                        if dir_forbidden is not None:
                            raise ZipValidationError(
                                "FORBIDDEN_FILE",
                                f"Unsupported directory '{normalized_dir}': {dir_forbidden}.",
                            )
                    continue

                rel_path = _normalize_member_path(info.filename)
                lower_path = rel_path.lower()
                if lower_path in seen_lower:
                    raise ZipValidationError(
                        "DUPLICATE_ENTRY",
                        f"Duplicate or case-colliding archive entry: '{rel_path}'.",
                    )
                seen_lower.add(lower_path)

                _check_unix_mode(info, rel_path)

                forbidden_reason = _is_forbidden_path(rel_path)
                if forbidden_reason is not None:
                    raise ZipValidationError(
                        "FORBIDDEN_FILE",
                        f"Unsupported file '{rel_path}': {forbidden_reason}.",
                    )

                if rel_path not in normalized_allowlist:
                    raise ZipValidationError(
                        "NOT_ALLOWLISTED",
                        f"File '{rel_path}' is not in the round source-file allowlist.",
                    )

                # Never trust info.file_size alone — stream-read with hard remaining caps.
                file_actual = 0
                with zf.open(info, mode="r") as stream:
                    while True:
                        chunk = stream.read(_READ_CHUNK_BYTES)
                        if not chunk:
                            break
                        file_actual += len(chunk)
                        total_actual_bytes += len(chunk)
                        if file_actual > cfg.max_file_bytes:
                            raise ZipValidationError(
                                "FILE_TOO_LARGE",
                                (
                                    f"Entry '{rel_path}' exceeds "
                                    f"{cfg.max_file_bytes} uncompressed bytes."
                                ),
                            )
                        if total_actual_bytes > cfg.max_uncompressed_bytes:
                            raise ZipValidationError(
                                "ZIP_BOMB",
                                "Archive uncompressed content exceeds allowed limit.",
                            )

                if (
                    info.compress_size >= _RATIO_CHECK_MIN_COMPRESSED
                    and file_actual > info.compress_size * cfg.max_compression_ratio
                ):
                    raise ZipValidationError(
                        "ZIP_BOMB",
                        f"Compression ratio for '{rel_path}' exceeds allowed limit.",
                    )

                accepted_files.append(rel_path)

            if not accepted_files:
                raise ZipValidationError(
                    "EMPTY_SUBMISSION",
                    "ZIP archive contains no allowlisted source files.",
                )
    except zipfile.BadZipFile as exc:
        raise ZipValidationError("INVALID_ZIP", "Uploaded payload is a corrupted ZIP.") from exc

    archive_sha256 = hashlib.sha256(archive_bytes).hexdigest()
    return ValidatedArchive(
        archive_sha256=archive_sha256,
        compressed_bytes=compressed_size,
        uncompressed_bytes=total_actual_bytes,
        file_count=len(accepted_files),
        allowlisted_files=tuple(sorted(accepted_files)),
    )
