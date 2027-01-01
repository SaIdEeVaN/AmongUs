#!/usr/bin/env python3
"""Timed failover rehearsal using synthetic test data ONLY (target: under 3 minutes).

This script NEVER touches `./data` or any live event database. Everything is
created inside an isolated temporary directory and cleaned up when finished.

What it measures:
  1. Confirms `ops/failover.py` REFUSES to run while the synthetic primary answers.
  2. Stops the synthetic primary server.
  3. Times recovery end-to-end:
     - Probe primary offline
     - Run `python -m amongus recover`
     - Boot recovered server on localhost
     - Wait for `/api/ready` HTTP 200
     - Re-authenticate test team T01 and verify saved workspace edit + paused round
  4. Reports elapsed time vs the 180-second target.

Usage:
  python ops/rehearse_failover.py --pack ./pack --teams 12 --target-seconds 180

Python 3.11+ standard library + existing repo packages only. Works offline.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FAILOVER_PY = REPO_ROOT / "ops" / "failover.py"
DEFAULT_TARGET_SECONDS = 180.0


def _load_failover():
    spec = importlib.util.spec_from_file_location("amongus_failover", FAILOVER_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _http_json(url: str, *, method: str = "GET", body: dict | None = None, token: str | None = None, timeout: float = 5.0):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def _start_uvicorn(app, port: int):
    import uvicorn

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.perf_counter() + 15.0
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("Synthetic server exited before starting.")
        if time.perf_counter() > deadline:
            server.should_exit = True
            raise RuntimeError("Synthetic server did not start within 15 s.")
        time.sleep(0.05)
    return server, thread


def _stop_uvicorn(server, thread) -> None:
    server.should_exit = True
    thread.join(timeout=10)


def _wait_ready(base_url: str, timeout: float = 30.0) -> dict:
    deadline = time.perf_counter() + timeout
    last_err = None
    while time.perf_counter() < deadline:
        try:
            code, payload = _http_json(base_url + "/api/ready", timeout=2.0)
            if code == 200 and payload.get("ready"):
                return payload
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
            last_err = error
        time.sleep(0.1)
    raise RuntimeError("Recovered server did not become ready within %.1fs (%s)" % (timeout, last_err))


def run_rehearsal(*, pack_dir: Path, teams: int = 12, target_seconds: float = DEFAULT_TARGET_SECONDS) -> dict:
    # Import server modules lazily so `--help` is instant.
    os.environ["AMONGUS_RUNNER"] = "local"  # rehearsal test data ONLY
    from amongus.demo import seed_demo
    from amongus.main import create_app
    from amongus.recovery import BACKUP_NAME

    failover = _load_failover()
    pack_dir = Path(pack_dir).resolve()
    if not (pack_dir / "manifest.json").is_file():
        raise FileNotFoundError("No manifest.json found in %s" % pack_dir)

    marker = "# rehearsal failover marker\n"
    timings: dict[str, float] = {}

    with tempfile.TemporaryDirectory(prefix="amongus-failover-rehearsal-") as scratch:
        root = Path(scratch)
        primary_data = root / "primary"
        standby_dir = root / "standby"
        recovered_data = root / "recovered"

        # 1. Build synthetic primary event with test data only.
        primary_app = create_app(data_dir=primary_data, pack_dir=pack_dir, demo=True, start_loops=False)
        game = primary_app.state.game
        seed_demo(game, teams, "rehearsal-failover")
        game.start_round(1)
        ws = game.ws_open("T01")
        edited_path = ws["files"][0]["path"]
        expected_content = ws["files"][0]["content"] + "\n" + marker
        game.ws_save("T01", edited_path, expected_content, ws["files"][0]["version"])
        team_pin = game.team("T01")["pin"]

        backup_status = game.backup_to(standby_dir)
        if backup_status.get("error"):
            raise RuntimeError("Synthetic backup failed: %s" % backup_status["error"])
        backup_file = standby_dir / BACKUP_NAME
        secrets_file = primary_data / "secrets.json"

        primary_port = _free_port()
        primary_url = "http://127.0.0.1:%d" % primary_port
        primary_srv, primary_thr = _start_uvicorn(primary_app, primary_port)

        # 2. Prove failover refuses while primary is still answering.
        try:
            refuse_rc = failover.run_failover(
                primary_url=primary_url,
                backup=backup_file,
                secrets=secrets_file,
                pack=pack_dir,
                data_dir=recovered_data,
                timeout=1.0,
                probes=1,
                start=False,
            )
            if refuse_rc != 3 or recovered_data.exists():
                raise RuntimeError("Safety check failed: failover did not refuse live primary (rc=%d)" % refuse_rc)
        finally:
            _stop_uvicorn(primary_srv, primary_thr)
            game.db.close()

        # 3. Start stopwatch after primary goes offline.
        t_start = time.perf_counter()

        t0 = time.perf_counter()
        rc = failover.run_failover(
            primary_url=primary_url,
            backup=backup_file,
            secrets=secrets_file,
            pack=pack_dir,
            data_dir=recovered_data,
            timeout=0.5,
            probes=1,
            start=False,
        )
        timings["probe_and_recover_s"] = time.perf_counter() - t0
        if rc != 0:
            raise RuntimeError("Failover recovery returned exit code %d" % rc)

        # 4. Boot recovered server and wait for /api/ready.
        t0 = time.perf_counter()
        standby_app = create_app(data_dir=recovered_data, pack_dir=pack_dir, demo=True, start_loops=False)
        standby_port = _free_port()
        standby_url = "http://127.0.0.1:%d" % standby_port
        standby_srv, standby_thr = _start_uvicorn(standby_app, standby_port)
        try:
            ready = _wait_ready(standby_url, timeout=30.0)
            timings["start_and_ready_s"] = time.perf_counter() - t0

            # 5. Confirm recovered state requires fresh login, keeps workspace edit, and pauses round.
            t0 = time.perf_counter()
            _, login_data = _http_json(standby_url + "/api/login", method="POST", body={"code": "T01", "pin": team_pin})
            token = login_data["token"]
            _, ws_after = _http_json(standby_url + "/api/workspace", token=token)
            restored_file = next(entry for entry in ws_after["files"] if entry["path"] == edited_path)
            if restored_file["content"] != expected_content:
                raise RuntimeError("Recovered workspace content did not match backup.")
            if standby_app.state.game.event()["paused_at"] is None:
                raise RuntimeError("Recovered running round was not paused.")
            timings["verify_state_s"] = time.perf_counter() - t0
            total_s = time.perf_counter() - t_start
        finally:
            _stop_uvicorn(standby_srv, standby_thr)
            standby_app.state.game.db.close()

    passed = total_s < target_seconds
    return {
        "passed": passed,
        "teams": teams,
        "target_seconds": target_seconds,
        "total_seconds": total_s,
        "timings": timings,
        "ready": bool(ready.get("ready")),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Timed failover rehearsal using synthetic test data only.")
    parser.add_argument("--pack", type=Path, default=Path(os.environ.get("AMONGUS_PACK") or "pack"), help="content pack folder (default: AMONGUS_PACK or ./pack)")
    parser.add_argument("--teams", type=int, default=12, help="number of synthetic test teams (default: 12)")
    parser.add_argument("--target-seconds", type=float, default=DEFAULT_TARGET_SECONDS, help="recovery time budget in seconds (default: 180)")
    args = parser.parse_args(argv)

    if args.teams < 6:
        print("rehearse-failover: --teams must be at least 6", file=sys.stderr)
        return 2

    try:
        report = run_rehearsal(pack_dir=args.pack, teams=args.teams, target_seconds=args.target_seconds)
    except Exception as error:
        print("FAILOVER REHEARSAL FAILED: %s" % error, file=sys.stderr)
        return 1

    print("\nFailover rehearsal report (synthetic test data only)")
    print("----------------------------------------------------")
    print("  Teams simulated:     %d" % report["teams"])
    print("  Probe + recover:     %.2f s" % report["timings"]["probe_and_recover_s"])
    print("  Start + /api/ready:  %.2f s" % report["timings"]["start_and_ready_s"])
    print("  Re-login + verify:   %.2f s" % report["timings"]["verify_state_s"])
    print("  TOTAL:               %.2f s (target < %.0f s)" % (report["total_seconds"], report["target_seconds"]))
    print("  RESULT:              %s" % ("PASS" if report["passed"] else "FAIL"))
    print("  NOTE: Human steps (re-pointing LAN/DNS, briefing 66 laptops to sign in again,")
    print("        checking Docker sandbox on a second physical machine) are not included.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
