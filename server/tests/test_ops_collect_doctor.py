"""Tests for ops/collect_doctor.py (merging `ship doctor` JSON reports)."""
import csv
import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "ops" / "collect_doctor.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("collect_doctor", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_collects_pass_fail_and_ignores_corrupt_files_without_crashing(tmp_path: Path):
    mod = _load_module()
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "T01-LAP1.json").write_text(json.dumps({
        "laptop": "T01",
        "ok": True,
        "python": "3.12.5",
        "os": "Windows-11",
        "ship": "0.1.0",
        "checks": [
            {"name": "python", "ok": True, "warn": False, "detail": "Python 3.12"},
            {"name": "no internet", "ok": True, "warn": True, "detail": "online"},
        ],
    }), encoding="utf-8")
    (reports / "T02-LAP2.json").write_text(json.dumps({
        "laptop": "T02",
        "ok": False,
        "python": "3.11.9",
        "os": "Windows-10",
        "ship": "0.1.0",
        "checks": [
            {"name": "git", "ok": False, "warn": False, "detail": "missing"},
            {"name": "VS Code profile", "ok": False, "warn": False, "detail": "AI ext found"},
        ],
    }), encoding="utf-8")
    (reports / "bad.json").write_text("{not valid json", encoding="utf-8")

    csv_out = tmp_path / "summary.csv"
    rc = mod.main(["--dir", str(reports), "--csv", str(csv_out)])
    assert rc == 1
    assert csv_out.is_file()

    with csv_out.open("r", encoding="utf-8", newline="") as handle:
        data = list(csv.DictReader(handle))
    assert len(data) == 2
    by_laptop = {row["laptop"]: row for row in data}
    assert by_laptop["T01"]["status"] == "PASS"
    assert by_laptop["T01"]["warnings"] == "no internet"
    assert by_laptop["T02"]["status"] == "FAIL"
    assert "git" in by_laptop["T02"]["failed_checks"]
    assert "VS Code profile" in by_laptop["T02"]["failed_checks"]


def test_returns_zero_when_all_laptops_pass(tmp_path: Path):
    mod = _load_module()
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "T01.json").write_text(json.dumps({
        "laptop": "T01",
        "ok": True,
        "checks": [{"name": "python", "ok": True, "warn": False, "detail": "ok"}],
    }), encoding="utf-8")
    assert mod.main(["--dir", str(reports)]) == 0
