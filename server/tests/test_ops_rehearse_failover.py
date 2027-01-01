"""Tests for ops/rehearse_failover.py (timed synthetic failover rehearsal)."""
import importlib.util
from pathlib import Path

from conftest import PACK

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "ops" / "rehearse_failover.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("rehearse_failover", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_rehearsal_uses_temp_data_and_finishes_under_three_minutes():
    mod = _load_module()
    report = mod.run_rehearsal(pack_dir=PACK, teams=12, target_seconds=180.0)
    assert report["passed"] is True
    assert report["ready"] is True
    assert report["total_seconds"] < 180.0
    assert report["timings"]["probe_and_recover_s"] >= 0
    assert report["timings"]["start_and_ready_s"] >= 0
    assert report["timings"]["verify_state_s"] >= 0
