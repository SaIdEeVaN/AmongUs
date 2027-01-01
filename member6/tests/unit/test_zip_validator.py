"""Security and validation unit tests for ZIP archive intake (no host extraction)."""

from __future__ import annotations

import io
import stat
import zipfile

import pytest

from amongus_m6.sandbox.zip_validator import (
    ZipValidationError,
    ZipValidationLimits,
    validate_submission_zip,
)

pytestmark = pytest.mark.unit

_ALLOWLIST = ("orbit_mart/billing.py", "orbit_mart/inventory.py")


def _build_zip(
    entries: list[tuple[str, bytes, int | None, int | None]],
    *,
    compression: int = zipfile.ZIP_DEFLATED,
) -> bytes:
    """Create an in-memory ZIP with optional custom POSIX mode and flag_bits."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=compression) as zf:
        for name, content, mode, flags in entries:
            info = zipfile.ZipInfo(name)
            info.compress_type = compression
            if mode is not None:
                info.external_attr = mode << 16
            if flags is not None:
                info.flag_bits |= flags
            zf.writestr(info, content)
    return buf.getvalue()


def test_valid_allowlisted_zip_passes() -> None:
    payload = _build_zip(
        [
            ("orbit_mart/", b"", stat.S_IFDIR | 0o755, None),
            ("orbit_mart/billing.py", b"def total(x): return x\n", stat.S_IFREG | 0o644, None),
        ]
    )
    validated = validate_submission_zip(payload, allowlist_paths=_ALLOWLIST)
    assert validated.file_count == 1
    assert validated.allowlisted_files == ("orbit_mart/billing.py",)
    assert len(validated.archive_sha256) == 64


@pytest.mark.parametrize(
    ("entries", "expected_code"),
    [
        # Path traversal & absolute paths
        ([("../evil.py", b"x", None, None)], "PATH_TRAVERSAL"),
        ([("orbit_mart/../../evil.py", b"x", None, None)], "PATH_TRAVERSAL"),
        ([("/etc/passwd", b"x", None, None)], "PATH_TRAVERSAL"),
        ([("orbit_mart\\billing.py", b"x", None, None)], "PATH_TRAVERSAL"),
        ([("C:orbit_mart/billing.py", b"x", None, None)], "PATH_TRAVERSAL"),
        # Control char
        ([("orbit_mart/bil\nling.py", b"x", None, None)], "INVALID_PATH"),
        # Symlink, FIFO, setuid
        (
            [("orbit_mart/billing.py", b"target", stat.S_IFLNK | 0o777, None)],
            "UNSAFE_FILE_TYPE",
        ),
        (
            [("orbit_mart/billing.py", b"", stat.S_IFIFO | 0o644, None)],
            "UNSAFE_FILE_TYPE",
        ),
        (
            [("orbit_mart/billing.py", b"x", stat.S_IFREG | stat.S_ISUID | 0o755, None)],
            "UNSAFE_FILE_MODE",
        ),
        # Forbidden files/dirs/extensions
        ([("tests/test_x.py", b"x", None, None)], "FORBIDDEN_FILE"),
        ([(".env", b"SECRET=1", None, None)], "FORBIDDEN_FILE"),
        ([(".git/config", b"x", None, None)], "FORBIDDEN_FILE"),
        ([("conftest.py", b"x", None, None)], "FORBIDDEN_FILE"),
        ([("orbit_mart/evil.so", b"x", None, None)], "FORBIDDEN_FILE"),
        ([("nested.zip", b"x", None, None)], "FORBIDDEN_FILE"),
        ([("tests/", b"", stat.S_IFDIR | 0o755, None)], "FORBIDDEN_FILE"),
        # Non-allowlisted valid-looking Python file
        ([("orbit_mart/reports.py", b"x=1\n", None, None)], "NOT_ALLOWLISTED"),
        # Case-colliding duplicates
        (
            [
                ("orbit_mart/billing.py", b"x=1\n", None, None),
                ("orbit_mart/BILLING.py", b"x=2\n", None, None),
            ],
            "DUPLICATE_ENTRY",
        ),
        # Directory-only ZIP
        ([("orbit_mart/", b"", stat.S_IFDIR | 0o755, None)], "EMPTY_SUBMISSION"),
    ],
)
def test_zip_validator_blocks_unsafe_entries(
    entries: list[tuple[str, bytes, int | None, int | None]],
    expected_code: str,
) -> None:
    payload = _build_zip(entries)
    with pytest.raises(ZipValidationError) as exc_info:
        validate_submission_zip(payload, allowlist_paths=_ALLOWLIST)
    assert exc_info.value.code == expected_code


def test_zip_validator_blocks_empty_invalid_oversized_and_bombs() -> None:
    with pytest.raises(ZipValidationError, match="empty") as exc_empty:
        validate_submission_zip(b"", allowlist_paths=_ALLOWLIST)
    assert exc_empty.value.code == "EMPTY_UPLOAD"

    with pytest.raises(ZipValidationError) as exc_bad:
        validate_submission_zip(b"not a zip file at all", allowlist_paths=_ALLOWLIST)
    assert exc_bad.value.code == "INVALID_ZIP"

    with pytest.raises(ZipValidationError) as exc_allow:
        validate_submission_zip(
            _build_zip([("orbit_mart/billing.py", b"x=1\n", None, None)]),
            allowlist_paths=(),
        )
    assert exc_allow.value.code == "EMPTY_ALLOWLIST"

    # Uncompressed bomb: highly compressible zeros exceeding max_uncompressed_bytes
    bomb = _build_zip([("orbit_mart/billing.py", b"A" * 200_000, None, None)])
    with pytest.raises(ZipValidationError) as exc_bomb:
        validate_submission_zip(
            bomb,
            allowlist_paths=_ALLOWLIST,
            limits=ZipValidationLimits(
                max_compressed_bytes=100_000,
                max_uncompressed_bytes=50_000,
                max_file_bytes=200_000,
            ),
        )
    assert exc_bomb.value.code == "ZIP_BOMB"

    # Compression-ratio bomb (> 50:1 when compressed_size >= 1024)
    ratio_bomb = _build_zip([("orbit_mart/billing.py", b"0123456789abcdef" * 80_000, None, None)])
    with pytest.raises(ZipValidationError) as exc_ratio:
        validate_submission_zip(
            ratio_bomb,
            allowlist_paths=_ALLOWLIST,
            limits=ZipValidationLimits(
                max_compressed_bytes=5_000_000,
                max_uncompressed_bytes=5_000_000,
                max_file_bytes=5_000_000,
                max_compression_ratio=50,
            ),
        )
    assert exc_ratio.value.code == "ZIP_BOMB"

    # Too many entries
    many = _build_zip(
        [(f"orbit_mart/f{i}.py", b"x", None, None) for i in range(5)],
    )
    with pytest.raises(ZipValidationError) as exc_many:
        validate_submission_zip(
            many,
            allowlist_paths=_ALLOWLIST,
            limits=ZipValidationLimits(max_entries=3),
        )
    assert exc_many.value.code == "TOO_MANY_ENTRIES"

    # Compressed upload too large
    with pytest.raises(ZipValidationError) as exc_big:
        validate_submission_zip(
            b"x" * 200,
            allowlist_paths=_ALLOWLIST,
            limits=ZipValidationLimits(max_compressed_bytes=100),
        )
    assert exc_big.value.code == "UPLOAD_TOO_LARGE"

    # Encrypted entry (flip general-purpose bit flag 0x1 in local & central headers)
    raw = bytearray(_build_zip([("orbit_mart/billing.py", b"x = 1\n", None, None)]))
    local_idx = raw.index(b"PK\x03\x04")
    raw[local_idx + 6] |= 0x1
    central_idx = raw.index(b"PK\x01\x02")
    raw[central_idx + 8] |= 0x1
    with pytest.raises(ZipValidationError) as exc_enc:
        validate_submission_zip(bytes(raw), allowlist_paths=_ALLOWLIST)
    assert exc_enc.value.code == "ENCRYPTED_ENTRY"
