#!/usr/bin/env python3
"""Manual USB-drop scoring fallback utility for judges (Among Us Live — Member 6).

SECURITY INVARIANT: Untrusted participant code is NEVER executed directly on the host.
Live execution always runs inside the hardened DockerSandboxRunner (non-root, no network,
read-only rootfs, dropped capabilities, seccomp allowlist, 256 MB / 1 CPU / 128 PIDs / 20 s).
Use `--dry-run` to validate and pack a USB folder without invoking Docker.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from amongus_m6.domain.contracts import BugMetadata
from amongus_m6.domain.enums import BugKind, TeamRole, TeamStatus, TestOutcome
from amongus_m6.domain.manual_fallbacks import pack_usb_submission_folder
from amongus_m6.domain.scoring.calculator import ScoreCalculationInput, calculate_round_score
from amongus_m6.domain.scoring.median import aggregate_median_of_three
from amongus_m6.sandbox.bundle_builder import build_sandbox_bundle
from amongus_m6.sandbox.docker_runner import DockerSandboxRunner
from amongus_m6.sandbox.models import SandboxExecutionStatus, SandboxLimits


def _load_manifest(manifest_path: Path) -> tuple[list[str], dict[str, BugMetadata], int]:
    """Load allowlist paths and authoritative bug metadata from JSON (fail closed)."""
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Manifest JSON must be an object.")
    allowlist = raw.get("allowlist_paths")
    if not isinstance(allowlist, list) or not allowlist:
        raise ValueError("Manifest must contain a non-empty 'allowlist_paths' list.")
    round_number = int(raw.get("round_number", 1))
    round_id = str(raw.get("round_id", f"round-{round_number}"))
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()

    bugs_by_test: dict[str, BugMetadata] = {}
    for entry in raw.get("bugs", []):
        meta = BugMetadata(
            bug_id=entry["bug_id"],
            round_id=entry.get("round_id", round_id),
            module_id=entry["module_id"],
            bug_kind=BugKind(entry.get("bug_kind", "organic")),
            severity=int(entry["severity"]),
            hidden_test_ids=tuple(entry.get("hidden_test_ids", ())),
            visible_test_ids=tuple(entry.get("visible_test_ids", ())),
            is_double_time_marked=bool(entry.get("is_double_time_marked", False)),
            title=entry["title"],
            manifest_sha256=entry.get("manifest_sha256", manifest_sha),
        )
        for test_id in meta.hidden_test_ids:
            bugs_by_test[test_id] = meta
    return [str(p) for p in allowlist], bugs_by_test, round_number


def _load_pristine_tests(tests_dir: Path) -> dict[str, bytes]:
    if not tests_dir.exists() or not tests_dir.is_dir():
        raise FileNotFoundError(f"Pristine hidden tests directory not found: {tests_dir}")
    files: dict[str, bytes] = {}
    resolved = tests_dir.resolve()
    for path in sorted(resolved.rglob("*.py")):
        if path.is_symlink() or not path.is_file():
            continue
        rel = path.relative_to(resolved).as_posix()
        files[rel] = path.read_bytes()
    if not files:
        raise ValueError(f"No .py test files found under {tests_dir}")
    return files


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="score.py",
        description="Safely score a USB-drop team folder via the hardened Docker sandbox.",
    )
    parser.add_argument("--usb-dir", required=True, type=Path, help="Path to team USB folder")
    parser.add_argument("--manifest", required=True, type=Path, help="Path to manifest JSON")
    parser.add_argument(
        "--hidden-tests-dir",
        required=True,
        type=Path,
        help="Path to pristine hidden tests directory (overlaid in sandbox)",
    )
    parser.add_argument("--event-id", required=True, help="Event identifier")
    parser.add_argument("--round-id", required=True, help="Round identifier")
    parser.add_argument("--team-id", required=True, help="Team identifier")
    parser.add_argument("--zone-id", default="zone-1", help="Zone identifier")
    parser.add_argument(
        "--role",
        choices=[r.value for r in TeamRole],
        default=TeamRole.CREWMATE.value,
        help="Authoritative team role for scoring",
    )
    parser.add_argument("--ghost", action="store_true", help="Score team as ejected Ghost (50%%)")
    parser.add_argument("--double-time", action="store_true", help="Enable round-5 Double Time")
    parser.add_argument("--runs", type=int, default=3, choices=[1, 3, 5], help="Sandbox runs")
    parser.add_argument(
        "--sandbox-image",
        default="amongus-m6-sandbox:local",
        help="Hardened Docker sandbox runner image",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and pack USB folder without invoking Docker",
    )
    parser.add_argument("--output", type=Path, help="Optional path to write JSON score report")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    allowlist, bugs_by_test, round_number = _load_manifest(args.manifest)
    packed = pack_usb_submission_folder(args.usb_dir, allowlist_paths=allowlist)
    pristine_tests = _load_pristine_tests(args.hidden_tests_dir)

    report: dict[str, Any] = {
        "event_id": args.event_id,
        "round_id": args.round_id,
        "team_id": args.team_id,
        "zone_id": args.zone_id,
        "role": args.role,
        "is_ghost": bool(args.ghost),
        "archive_sha256": packed.archive_sha256,
        "included_files": list(packed.included_files),
        "skipped_files": list(packed.skipped_files),
        "pristine_test_files": sorted(pristine_tests.keys()),
        "evaluated_at_utc": datetime.now(UTC).isoformat(),
    }

    if args.dry_run:
        report["mode"] = "dry_run"
        report["sandbox_executed"] = False
        rendered = json.dumps(report, indent=2, sort_keys=True)
        if args.output:
            args.output.write_text(rendered + "\n", encoding="utf-8")
        print(rendered)
        return 0

    runner = DockerSandboxRunner(image=args.sandbox_image, limits=SandboxLimits())
    health = runner.health_check()
    if not health.reachable:
        print(
            "ERROR: Docker sandbox is unreachable or permission denied. "
            "Refusing to execute untrusted participant code on the host machine.",
            file=sys.stderr,
        )
        return 2

    run_outcomes: list[dict[str, TestOutcome]] = []
    integrity_errors = 0
    for _ in range(args.runs):
        nonce = secrets.token_hex(16)
        bundle = build_sandbox_bundle(
            archive_bytes=packed.archive_bytes,
            allowlist_paths=allowlist,
            pristine_tests=pristine_tests,
            result_nonce=nonce,
            timeout_seconds=20,
        )
        result = runner.execute_bundle(bundle, result_nonce=nonce)
        if result.status == SandboxExecutionStatus.INFRA_ERROR:
            print(f"ERROR: Sandbox infrastructure failure: {result.status.value}", file=sys.stderr)
            return 3
        if result.status == SandboxExecutionStatus.INTEGRITY_ERROR:
            integrity_errors += 1
        run_outcomes.append({item.test_id: item.outcome for item in result.outcomes})

    all_test_ids = sorted({tid for run in run_outcomes for tid in run} | set(bugs_by_test.keys()))
    median = aggregate_median_of_three(
        run_outcomes,
        expected_test_ids=tuple(all_test_ids),
        integrity_error_runs=integrity_errors,
    )
    if median.has_integrity_error:
        print("ERROR: Sandbox integrity error detected; refusing to score run.", file=sys.stderr)
        return 4
    passed_tests = tuple(
        sorted(
            tid
            for tid, outcome in median.outcome_by_test_id.items()
            if outcome == TestOutcome.PASSED
        )
    )

    organic_passed = tuple(
        tid
        for tid in passed_tests
        if tid in bugs_by_test and bugs_by_test[tid].bug_kind == BugKind.ORGANIC
    )
    breakdown = calculate_round_score(
        ScoreCalculationInput(
            event_id=args.event_id,
            round_id=args.round_id,
            round_number=round_number,
            team_id=args.team_id,
            role=TeamRole(args.role),
            team_status=TeamStatus.GHOST if args.ghost else TeamStatus.ACTIVE,
            passed_organic_test_ids=organic_passed,
            bug_metadata_by_test_id=bugs_by_test,
            is_double_time_active=bool(args.double_time),
        )
    )
    report.update(
        {
            "mode": "sandbox",
            "sandbox_executed": True,
            "runs": args.runs,
            "median_run_number": median.median_run_number,
            "passed_test_ids": list(passed_tests),
            "total_points": str(breakdown.total_points),
            "line_items": [
                {
                    "event_type": item.event_type.value,
                    "points_delta": str(item.points_delta),
                    "reason": item.reason,
                }
                for item in breakdown.items
            ],
        }
    )
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
