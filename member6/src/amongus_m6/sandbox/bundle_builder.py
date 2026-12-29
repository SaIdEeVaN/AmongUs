"""Builds validated in-memory tar bundles for zero-bind-mount sandbox execution.

Allowlisted participant source files are written under `src/`, and pristine test
files are validated and overlaid under `tests/` LAST so participant input can
never shadow, overwrite, or inject test suites.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from amongus_m6.sandbox.zip_validator import (
    ZipValidationError,
    ZipValidationLimits,
    validate_submission_zip,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

_SAFE_TEST_NAME_RE = re.compile(r"^[A-Za-z0-9_./-]+\.py$")


@dataclass(frozen=True, slots=True)
class SandboxBundle:
    """Validated tar stream ready to be piped over stdin to the runner container."""

    tar_bytes: bytes
    bundle_sha256: str
    source_files: tuple[str, ...]
    test_files: tuple[str, ...]


def _validate_test_path(raw_path: str) -> str:
    if not raw_path or "\\" in raw_path or raw_path.startswith("/"):
        raise ZipValidationError("INVALID_TEST_PATH", f"Unsafe test path: '{raw_path}'.")
    rel = PurePosixPath(raw_path)
    if ".." in rel.parts or any(part.startswith(".") for part in rel.parts):
        raise ZipValidationError("INVALID_TEST_PATH", f"Traversal/hidden test path: '{raw_path}'.")
    posix = rel.as_posix()
    if not _SAFE_TEST_NAME_RE.match(posix):
        raise ZipValidationError(
            "INVALID_TEST_PATH",
            f"Test file must be a plain .py path: '{raw_path}'.",
        )
    return posix


def _append_bytes(tf: tarfile.TarFile, arcname: str, data: bytes) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    info.mode = 0o444
    info.uid = 65534
    info.gid = 65534
    info.mtime = 0
    tf.addfile(info, io.BytesIO(data))


def build_sandbox_bundle(
    *,
    archive_bytes: bytes,
    allowlist_paths: Iterable[str],
    pristine_tests: Mapping[str, bytes],
    result_nonce: str,
    timeout_seconds: int = 20,
    limits: ZipValidationLimits | None = None,
) -> SandboxBundle:
    """Validate submission ZIP + pristine tests and emit a deterministic tar stream."""
    if not result_nonce or len(result_nonce) < 16:
        raise ValueError("result_nonce must be at least 16 characters")
    if not pristine_tests:
        raise ValueError("pristine_tests must be non-empty")

    validated = validate_submission_zip(
        archive_bytes,
        allowlist_paths=allowlist_paths,
        limits=limits,
    )

    validated_tests: list[tuple[str, bytes]] = []
    for raw_name, content in sorted(pristine_tests.items()):
        rel = _validate_test_path(raw_name)
        validated_tests.append((rel, content))

    tar_buf = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(archive_bytes), mode="r") as zf,
        tarfile.open(fileobj=tar_buf, mode="w", format=tarfile.PAX_FORMAT) as tf,
    ):
        # 1) Write participant allowlisted files ONLY under src/ (never tests/).
        for rel_path in validated.allowlisted_files:
            content = zf.read(rel_path)
            _append_bytes(tf, f"src/{rel_path}", content)

        # 2) Overlay pristine worker-supplied tests under tests/ LAST.
        for rel_test, content in validated_tests:
            _append_bytes(tf, f"tests/{rel_test}", content)

        # 3) Write per-run metadata containing nonce (never placed in container env).
        meta = json.dumps(
            {
                "result_nonce": result_nonce,
                "timeout_seconds": max(1, min(timeout_seconds, 20)),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        _append_bytes(tf, "meta.json", meta)

    tar_bytes = tar_buf.getvalue()
    return SandboxBundle(
        tar_bytes=tar_bytes,
        bundle_sha256=hashlib.sha256(tar_bytes).hexdigest(),
        source_files=validated.allowlisted_files,
        test_files=tuple(name for name, _ in validated_tests),
    )
