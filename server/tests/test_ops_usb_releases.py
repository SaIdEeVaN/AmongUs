"""Tests for ops/build_usb_releases.py (team-safe per-round USB zips)."""
import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "ops" / "build_usb_releases.py"
PACK = REPO / "pack"


def _load_module():
    spec = importlib.util.spec_from_file_location("build_usb_releases", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_fake_pack(tmp_path: Path, extra_r1_files: dict[str, bytes] | None = None, tamper_sha: bool = False) -> Path:
    pack = tmp_path / "pack"
    (pack / "releases").mkdir(parents=True)
    (pack / "hidden").mkdir()
    (pack / "hidden" / "test_secret_edge.py").write_text("def test_secret(): pass\n", encoding="utf-8")

    r1_zip = pack / "releases" / "R1.zip"
    with zipfile.ZipFile(r1_zip, "w") as zf:
        zf.writestr("README.md", "# Round 1\n")
        zf.writestr("pytest.ini", "[pytest]\n")
        zf.writestr("orbitmart/__init__.py", "")
        zf.writestr("orbitmart/billing.py", "def tax(): return 0\n")
        zf.writestr("tests/conftest.py", "")
        zf.writestr("tests/test_r1_only.py", "def test_ok(): assert True\n")
        for name, data in (extra_r1_files or {}).items():
            zf.writestr(name, data)

    r2_zip = pack / "releases" / "R2.zip"
    with zipfile.ZipFile(r2_zip, "w") as zf:
        zf.writestr("README.md", "# Round 2\n")
        zf.writestr("pytest.ini", "[pytest]\n")
        zf.writestr("orbitmart/__init__.py", "")
        zf.writestr("orbitmart/billing.py", "def tax(): return 0\n")
        zf.writestr("tests/conftest.py", "")
        zf.writestr("tests/test_r2_only.py", "def test_ok(): assert True\n")

    r1_sha = hashlib.sha256(r1_zip.read_bytes()).hexdigest()
    if tamper_sha:
        r1_sha = "0" * 64
    r2_sha = hashlib.sha256(r2_zip.read_bytes()).hexdigest()
    manifest = {
        "editable_files": ["orbitmart/billing.py"],
        "rounds": {
            "1": {
                "zip": "releases/R1.zip",
                "zip_sha256": r1_sha,
                "visible_ids": ["tests/test_r1_only.py::test_ok"],
                "hidden_suite": ["hidden/test_secret_edge.py::test_secret"],
            },
            "2": {
                "zip": "releases/R2.zip",
                "zip_sha256": r2_sha,
                "visible_ids": ["tests/test_r2_only.py::test_ok"],
                "hidden_suite": ["hidden/test_secret_edge.py::test_secret"],
            },
        },
    }
    (pack / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return pack


def test_exports_all_sample_pack_rounds_separately(tmp_path: Path):
    mod = _load_module()
    out = tmp_path / "usb"
    assert mod.main(["--pack", str(PACK), "--all-separate", "--out", str(out)]) == 0
    for round_no in (1, 2, 3, 4, 5):
        round_dir = out / f"R{round_no}"
        zip_file = round_dir / f"R{round_no}.zip"
        sha_file = round_dir / f"R{round_no}.sha256"
        note_file = round_dir / "README_USB.txt"
        assert zip_file.is_file()
        assert sha_file.is_file()
        assert note_file.is_file()
        expected_sha = hashlib.sha256(zip_file.read_bytes()).hexdigest()
        assert sha_file.read_text(encoding="utf-8").startswith(expected_sha)
        with zipfile.ZipFile(zip_file, "r") as zf:
            assert zf.testzip() is None
            names = zf.namelist()
            assert not any("hidden" in n or "solution" in n or "patch" in n for n in names)
            assert "manifest.json" not in names


def test_dry_run_writes_nothing(tmp_path: Path):
    mod = _load_module()
    out = tmp_path / "usb"
    assert mod.main(["--pack", str(PACK), "--round", "1", "--out", str(out), "--dry-run"]) == 0
    assert not out.exists()


@pytest.mark.parametrize("bad_path", [
    "hidden/test_secret_edge.py",
    "tests/test_secret_edge.py",
    "solutions/R1/billing.py",
    "patches/R1/sabotage.patch",
    "manifest.json",
    "secrets.json",
    "tests/test_r2_only.py",
    "../escape.py",
    "orbitmart/extra_unlisted.py",
])
def test_rejects_unsafe_or_leaked_files(tmp_path: Path, bad_path: str):
    mod = _load_module()
    pack = _make_fake_pack(tmp_path, extra_r1_files={bad_path: b"nope"})
    with pytest.raises(mod.ReleaseError):
        mod.export_round(pack, tmp_path / "out", 1)
    assert not (tmp_path / "out").exists()


def test_rejects_corrupted_source_sha256(tmp_path: Path):
    mod = _load_module()
    pack = _make_fake_pack(tmp_path, tamper_sha=True)
    with pytest.raises(mod.ReleaseError, match="SHA-256 mismatch"):
        mod.export_round(pack, tmp_path / "out", 1)
