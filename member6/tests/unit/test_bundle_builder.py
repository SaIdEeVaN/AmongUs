"""Unit tests for zero-bind-mount tar bundle builder and test path validation."""

from __future__ import annotations

import io
import json
import tarfile
import zipfile

import pytest

from amongus_m6.sandbox import build_sandbox_bundle
from amongus_m6.sandbox.zip_validator import ZipValidationError

pytestmark = pytest.mark.unit


def _make_zip(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_bundle_overlays_pristine_tests_separately_from_source() -> None:
    archive = _make_zip({"orbit_mart/billing.py": b"def total(a, b): return a + b\n"})
    bundle = build_sandbox_bundle(
        archive_bytes=archive,
        allowlist_paths=("orbit_mart/billing.py",),
        pristine_tests={"test_billing.py": b"def test_ok(): assert True\n"},
        result_nonce="n" * 32,
        timeout_seconds=20,
    )
    assert len(bundle.bundle_sha256) == 64

    with tarfile.open(fileobj=io.BytesIO(bundle.tar_bytes), mode="r:*") as tf:
        names = tf.getnames()
        assert names == [
            "src/orbit_mart/billing.py",
            "tests/test_billing.py",
            "meta.json",
        ]
        for member in tf.getmembers():
            assert member.isfile()
            assert member.mode == 0o444
            assert member.uid == 65534
        meta_raw = tf.extractfile("meta.json")
        assert meta_raw is not None
        meta = json.loads(meta_raw.read().decode("utf-8"))
        assert meta == {"result_nonce": "n" * 32, "timeout_seconds": 20}


@pytest.mark.parametrize(
    "bad_test_path",
    [
        "../escape.py",
        "/etc/evil.py",
        "sub\\test.py",
        ".hidden.py",
        "test_notes.txt",
    ],
)
def test_bundle_rejects_unsafe_pristine_test_paths(bad_test_path: str) -> None:
    archive = _make_zip({"orbit_mart/billing.py": b"x = 1\n"})
    with pytest.raises(ZipValidationError) as exc_info:
        build_sandbox_bundle(
            archive_bytes=archive,
            allowlist_paths=("orbit_mart/billing.py",),
            pristine_tests={bad_test_path: b"pass\n"},
            result_nonce="n" * 32,
        )
    assert exc_info.value.code == "INVALID_TEST_PATH"


def test_bundle_rejects_short_nonce_and_empty_tests() -> None:
    archive = _make_zip({"orbit_mart/billing.py": b"x = 1\n"})
    with pytest.raises(ValueError, match="result_nonce"):
        build_sandbox_bundle(
            archive_bytes=archive,
            allowlist_paths=("orbit_mart/billing.py",),
            pristine_tests={"test_a.py": b"pass\n"},
            result_nonce="short",
        )
    with pytest.raises(ValueError, match="pristine_tests"):
        build_sandbox_bundle(
            archive_bytes=archive,
            allowlist_paths=("orbit_mart/billing.py",),
            pristine_tests={},
            result_nonce="n" * 32,
        )
