"""Unit tests for manual fallbacks: USB packer, Google Forms CSV, Sheets export, and score.py."""

from __future__ import annotations

import ast
import csv
import importlib.util
import io
import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from amongus_m6.domain.contracts import VoteResult
from amongus_m6.domain.enums import DropWindow, EjectionOutcome, OrbitMartModule, TestOutcome
from amongus_m6.domain.manual_fallbacks import (
    MAX_FORMS_CSV_BYTES,
    pack_usb_submission_folder,
    parse_google_forms_votes_csv,
    render_votes_sheets_csv,
)
from amongus_m6.sandbox.models import (
    SandboxExecutionResult,
    SandboxExecutionStatus,
    SandboxTestCaseOutcome,
)
from amongus_m6.sandbox.port import SandboxHealth

pytestmark = pytest.mark.unit

_NOW = datetime(2026, 12, 28, 12, 28, tzinfo=UTC)
_SCORE_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "score.py"


def _load_score_module() -> object:
    spec = importlib.util.spec_from_file_location("score_cli", _SCORE_SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_manual_fallbacks_domain_has_no_infra_imports() -> None:
    source = Path("src/amongus_m6/domain/manual_fallbacks.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    banned = {"fastapi", "starlette", "sqlalchemy", "docker", "subprocess"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in banned
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in banned


def test_google_forms_csv_parser_valid_and_deterministic() -> None:
    csv_text = (
        "Timestamp,Your Team,Who do you vote for?,Module,Time Window\n"
        "2026-12-28T12:28:10Z,team-1,team-3,billing,09:00\n"
        "2026-12-28T12:28:20Z,team-2,SKIP,,\n"
    )
    zone_teams = {"team-1", "team-2", "team-3"}
    res1 = parse_google_forms_votes_csv(
        csv_text,
        event_id="evt-13",
        round_id="round-2",
        zone_id="zone-1",
        default_cast_at_utc=_NOW,
        active_voter_team_ids=zone_teams,
        zone_team_ids=zone_teams,
    )
    res2 = parse_google_forms_votes_csv(
        csv_text,
        event_id="evt-13",
        round_id="round-2",
        zone_id="zone-1",
        default_cast_at_utc=_NOW,
        active_voter_team_ids=zone_teams,
        zone_team_ids=zone_teams,
    )
    assert res1.errors == ()
    assert len(res1.ballots) == 2
    assert res1.ballots == res2.ballots
    assert res1.ballots[0].suspect_team_id == "team-3"
    assert res1.ballots[0].module_id == OrbitMartModule.BILLING
    assert res1.ballots[0].drop_window == DropWindow.W_09_00
    assert res1.ballots[1].is_skip is True
    assert res1.ballots[1].suspect_team_id is None


def test_google_forms_csv_parser_rejects_invalid_rows_and_oversize() -> None:
    oversized = "a" * (MAX_FORMS_CSV_BYTES + 1)
    assert (
        parse_google_forms_votes_csv(
            oversized,
            event_id="evt-13",
            round_id="round-1",
            zone_id="zone-1",
            default_cast_at_utc=_NOW,
            active_voter_team_ids={"t1"},
            zone_team_ids={"t1"},
        )
        .errors[0]
        .code
        == "CSV_TOO_LARGE"
    )

    bad_headers = parse_google_forms_votes_csv(
        "foo,bar\n1,2\n",
        event_id="evt-13",
        round_id="round-1",
        zone_id="zone-1",
        default_cast_at_utc=_NOW,
        active_voter_team_ids={"t1"},
        zone_team_ids={"t1"},
    )
    assert {e.code for e in bad_headers.errors} == {
        "MISSING_VOTER_COLUMN",
        "MISSING_CHOICE_COLUMN",
    }

    bad_rows = (
        "voter_team_id,suspect_team_id,module_id,drop_window,timestamp\n"
        "ghost-1,team-2,,\n"  # inactive voter
        "team-1,team-1,,\n"  # self vote
        "team-2,team-3,badmod,09:00,\n"  # invalid module
        "team-2,team-3,billing,99:00,\n"  # invalid window
        "team-2,team-3,billing,09:00,not-a-date\n"  # invalid timestamp
        "team-3,unknown,,\n"  # unknown suspect
        "team-3,Skip,,\n"  # valid
        "team-3,Skip,,\n"  # duplicate voter
    )
    res = parse_google_forms_votes_csv(
        bad_rows,
        event_id="evt-13",
        round_id="round-1",
        zone_id="zone-1",
        default_cast_at_utc=_NOW,
        active_voter_team_ids={"team-1", "team-2", "team-3"},
        zone_team_ids={"team-1", "team-2", "team-3", "ghost-1"},
    )
    codes = {err.code for err in res.errors}
    assert {
        "INELIGIBLE_VOTER",
        "SELF_VOTE",
        "INVALID_MODULE",
        "INVALID_WINDOW",
        "INVALID_TIMESTAMP",
        "UNKNOWN_SUSPECT",
        "DUPLICATE_VOTER",
    }.issubset(codes)


def test_render_votes_sheets_csv_sanitizes_formulas() -> None:
    parsed = parse_google_forms_votes_csv(
        "voter_team_id,suspect_team_id,module_id,drop_window\n"
        "team-1,team-2,billing,04:00\n"
        "team-2,Skip,,\n",
        event_id="evt-13",
        round_id="round-1",
        zone_id="zone-1",
        default_cast_at_utc=_NOW,
        active_voter_team_ids={"team-1", "team-2"},
        zone_team_ids={"team-1", "team-2"},
    )
    vr = VoteResult(
        event_id="evt-13",
        round_id="round-1",
        zone_id="zone-1",
        total_valid_votes=2,
        skip_votes=1,
        vote_counts_by_team={"team-2": 1},
        one_third_threshold_met=True,
        outcome=EjectionOutcome.TIE,
        selected_team_id=None,
        tallied_at_utc=_NOW,
    )
    text = render_votes_sheets_csv(
        event_id="=evt-13",
        round_id="round-1",
        zone_id="zone-1",
        ballots=parsed.ballots,
        vote_result=vr,
    )
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 2
    assert rows[0]["event_id"] == "'=evt-13"
    assert rows[0]["tally_outcome"] == "tie"
    assert rows[0]["one_third_threshold_met"] == "True"
    assert {row["voter_team_id"]: row["vote_choice"] for row in rows} == {
        "team-1": "team-2",
        "team-2": "SKIP",
    }


def test_pack_usb_submission_folder_allowlist_and_symlink_guards(tmp_path: Path) -> None:
    usb = tmp_path / "usb_drop"
    (usb / "orbit_mart").mkdir(parents=True)
    (usb / "orbit_mart" / "billing.py").write_text("def total(x): return x\n", encoding="utf-8")
    (usb / "orbit_mart" / "evil.py").write_text("import os\n", encoding="utf-8")
    (usb / ".env").write_text("SECRET=1\n", encoding="utf-8")
    outside = tmp_path / "secret.txt"
    outside.write_text("top-secret", encoding="utf-8")
    link = usb / "orbit_mart" / "inventory.py"
    link.symlink_to(outside)

    pack1 = pack_usb_submission_folder(
        usb,
        allowlist_paths=("orbit_mart/billing.py", "orbit_mart/inventory.py"),
    )
    pack2 = pack_usb_submission_folder(
        usb,
        allowlist_paths=("orbit_mart/billing.py", "orbit_mart/inventory.py"),
    )
    assert pack1.archive_sha256 == pack2.archive_sha256
    assert pack1.included_files == ("orbit_mart/billing.py",)
    assert ".env" in pack1.skipped_files
    assert "orbit_mart/evil.py" in pack1.skipped_files
    assert "orbit_mart/inventory.py" in pack1.skipped_files

    symlink_root = tmp_path / "usb_link"
    symlink_root.symlink_to(usb)
    with pytest.raises(ValueError, match="symlink"):
        pack_usb_submission_folder(symlink_root, allowlist_paths=("orbit_mart/billing.py",))


def test_score_py_dry_run_refuses_host_exec_and_scores_mocked_sandbox(tmp_path: Path) -> None:
    score_mod = _load_score_module()
    usb = tmp_path / "team_usb"
    (usb / "orbit_mart").mkdir(parents=True)
    (usb / "orbit_mart" / "billing.py").write_text("def total(x): return x\n", encoding="utf-8")
    tests_dir = tmp_path / "hidden_tests"
    tests_dir.mkdir()
    (tests_dir / "test_billing.py").write_text("def test_fix(): assert True\n", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "round_id": "round-1",
                "round_number": 1,
                "allowlist_paths": ["orbit_mart/billing.py"],
                "bugs": [
                    {
                        "bug_id": "bug-1",
                        "module_id": "billing",
                        "bug_kind": "organic",
                        "severity": 2,
                        "hidden_test_ids": ["tests/test_billing.py::test_fix"],
                        "title": "Fix billing rounding",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "report.json"

    # Dry-run succeeds without Docker.
    rc_dry = score_mod.main(  # type: ignore[attr-defined]
        [
            "--usb-dir",
            str(usb),
            "--manifest",
            str(manifest),
            "--hidden-tests-dir",
            str(tests_dir),
            "--event-id",
            "evt-13",
            "--round-id",
            "round-1",
            "--team-id",
            "team-1",
            "--dry-run",
            "--output",
            str(out),
        ]
    )
    assert rc_dry == 0
    dry_report = json.loads(out.read_text(encoding="utf-8"))
    assert dry_report["sandbox_executed"] is False
    assert dry_report["included_files"] == ["orbit_mart/billing.py"]

    # No unsafe host-execution flag exists.
    help_text = score_mod.build_parser().format_help()  # type: ignore[attr-defined]
    assert "unsafe" not in help_text.lower()

    # Unreachable Docker exits non-zero (refuses host execution).
    mock_runner = MagicMock()
    mock_runner.health_check.return_value = SandboxHealth(
        enabled=True, runtime="docker", reachable=False, detail="denied"
    )
    with patch.object(score_mod, "DockerSandboxRunner", return_value=mock_runner):
        rc_down = score_mod.main(  # type: ignore[attr-defined]
            [
                "--usb-dir",
                str(usb),
                "--manifest",
                str(manifest),
                "--hidden-tests-dir",
                str(tests_dir),
                "--event-id",
                "evt-13",
                "--round-id",
                "round-1",
                "--team-id",
                "team-1",
            ]
        )
    assert rc_down == 2

    # 2 of 3 sandbox runs PASSED => median PASSED => 10 * severity(2) = 20.00.
    mock_runner.health_check.return_value = SandboxHealth(
        enabled=True, runtime="docker", reachable=True, detail="ok"
    )
    mock_runner.execute_bundle.side_effect = [
        SandboxExecutionResult(
            status=SandboxExecutionStatus.COMPLETED,
            exit_code=0,
            timed_out=False,
            oom_killed=False,
            duration_ms=100,
            stdout="",
            stderr="",
            stdout_truncated=False,
            stderr_truncated=False,
            outcomes=(
                SandboxTestCaseOutcome(
                    test_id="tests/test_billing.py::test_fix",
                    outcome=outcome,
                    duration_ms=10,
                ),
            ),
            container_name=f"c-{idx}",
            cleanup_succeeded=True,
            bundle_sha256="a" * 64,
        )
        for idx, outcome in enumerate(
            (TestOutcome.PASSED, TestOutcome.FAILED, TestOutcome.PASSED), start=1
        )
    ]
    with patch.object(score_mod, "DockerSandboxRunner", return_value=mock_runner):
        rc_ok = score_mod.main(  # type: ignore[attr-defined]
            [
                "--usb-dir",
                str(usb),
                "--manifest",
                str(manifest),
                "--hidden-tests-dir",
                str(tests_dir),
                "--event-id",
                "evt-13",
                "--round-id",
                "round-1",
                "--team-id",
                "team-1",
                "--output",
                str(out),
            ]
        )
    assert rc_ok == 0
    live_report = json.loads(out.read_text(encoding="utf-8"))
    assert live_report["sandbox_executed"] is True
    assert live_report["total_points"] == "20.00"
