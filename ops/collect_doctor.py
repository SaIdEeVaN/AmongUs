#!/usr/bin/env python3
"""Collect `ship doctor` JSON reports from many laptops into a summary table and CSV.

Usage:
  python ops/collect_doctor.py --dir E:/doctor-reports --csv data/doctor_summary.csv

Python 3.11+ standard library only. Works offline with no extra packages.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path


def load_reports(report_dir: Path) -> tuple[list[dict], list[tuple[str, str]]]:
    """Read all *.json doctor reports in report_dir. Returns (valid_rows, bad_files)."""
    report_dir = Path(report_dir)
    if not report_dir.is_dir():
        raise FileNotFoundError("Report folder does not exist: %s" % report_dir)

    rows: list[dict] = []
    bad: list[tuple[str, str]] = []
    for path in sorted(report_dir.glob("*.json")):
        if path.name.startswith("."):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("checks"), list):
                raise ValueError("missing 'checks' list")
        except (OSError, json.JSONDecodeError, ValueError) as error:
            bad.append((path.name, str(error)))
            continue

        failed = []
        warnings = []
        for check in data["checks"]:
            if not isinstance(check, dict):
                continue
            name = str(check.get("name") or "unknown")
            ok = bool(check.get("ok"))
            warn = bool(check.get("warn"))
            if not ok and not warn:
                failed.append(name)
            elif warn:
                warnings.append(name)

        laptop = str(data.get("laptop") or data.get("hostname") or path.stem)
        rows.append({
            "laptop": laptop,
            "file": path.name,
            "ok": bool(data.get("ok")) and not failed,
            "python": str(data.get("python") or ""),
            "os": str(data.get("os") or ""),
            "ship": str(data.get("ship") or ""),
            "collected_at": str(data.get("collected_at") or ""),
            "failed": failed,
            "warnings": warnings,
        })
    return rows, bad


def write_csv(rows: list[dict], csv_path: Path) -> None:
    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["laptop", "status", "failed_checks", "warnings", "python", "os", "ship", "collected_at", "file"]
    tmp = csv_path.with_suffix(".csv.tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({
                    "laptop": row["laptop"],
                    "status": "PASS" if row["ok"] else "FAIL",
                    "failed_checks": "; ".join(row["failed"]),
                    "warnings": "; ".join(row["warnings"]),
                    "python": row["python"],
                    "os": row["os"],
                    "ship": row["ship"],
                    "collected_at": row["collected_at"],
                    "file": row["file"],
                })
        tmp.replace(csv_path)
    finally:
        tmp.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge `ship doctor` JSON reports into a summary table and CSV.")
    parser.add_argument("--dir", dest="report_dir", type=Path, required=True, help="folder containing laptop *.json doctor reports")
    parser.add_argument("--csv", dest="csv_path", type=Path, help="optional output CSV path")
    args = parser.parse_args(argv)

    try:
        rows, bad = load_reports(args.report_dir)
    except FileNotFoundError as error:
        print("collect-doctor: %s" % error, file=sys.stderr)
        return 2

    passed = sum(1 for r in rows if r["ok"])
    failed = len(rows) - passed
    print("Laptops reported: %d  |  PASS: %d  |  FAIL: %d  |  Unreadable: %d" % (len(rows), passed, failed, len(bad)))
    if rows:
        print("\n%-20s %-6s %-26s %s" % ("LAPTOP", "RESULT", "FAILED CHECKS", "WARNINGS"))
        print("-" * 78)
        for row in rows:
            print("%-20s %-6s %-26s %s" % (
                row["laptop"][:20],
                "PASS" if row["ok"] else "FAIL",
                (", ".join(row["failed"]) or "-")[:26],
                ", ".join(row["warnings"]) or "-",
            ))
    for name, reason in bad:
        print("BAD FILE: %s (%s)" % (name, reason), file=sys.stderr)

    if args.csv_path:
        write_csv(rows, args.csv_path)
        print("\nWrote CSV summary: %s" % args.csv_path)

    return 1 if (failed or bad) else 0


if __name__ == "__main__":
    raise SystemExit(main())
