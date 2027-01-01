#!/usr/bin/env python3
"""One-step standby failover wrapper around `python -m amongus recover`.

Safety check:
  Refuses to run if the primary server still answers on `/api/health` or
  `/api/ready` (even a 5xx response means a server process is still alive).
  This prevents split-brain where two servers run on separate SQLite copies.

Usage:
  python ops/failover.py \
    --primary-url http://192.168.1.10:8000 \
    --backup E:/amongus-backup/event-latest.sqlite \
    --secrets C:/secure/amongus/secrets.json \
    --pack C:/secure/private-pack \
    --data C:/event/recovered

  Add --start to launch `python -m amongus serve` right after recovery.

Python 3.11+ standard library only. Works offline with no extra packages.
"""
from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROBE_PATHS = ("/api/health", "/api/ready")


def probe_primary(primary_url: str, *, timeout: float = 2.0, probes: int = 2) -> tuple[bool, str]:
    """Return (is_alive, detail). True if ANY HTTP response is received from primary."""
    base = primary_url.rstrip("/")
    last_error = "no probe run"
    for attempt in range(1, max(1, probes) + 1):
        for path in PROBE_PATHS:
            url = base + path
            request = urllib.request.Request(url, method="GET")
            try:
                with urllib.request.urlopen(request, timeout=timeout) as reply:
                    return True, "%s answered HTTP %d" % (url, reply.status)
            except urllib.error.HTTPError as error:
                # Any HTTP status code means a server process is still listening and responding.
                return True, "%s answered HTTP %d" % (url, error.code)
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                last_error = "%s unreachable (%s)" % (url, getattr(error, "reason", error))
        if attempt < probes:
            time.sleep(0.3)
    return False, last_error


def format_serve_command(
    *,
    python_exe: str,
    data_dir: Path,
    pack_dir: Path,
    host: str,
    port: int,
    runner: str,
) -> tuple[list[str], str]:
    cmd = [
        python_exe,
        "-m",
        "amongus",
        "serve",
        "--host",
        host,
        "--port",
        str(port),
        "--data",
        str(data_dir),
        "--pack",
        str(pack_dir),
    ]
    if os.name == "nt":
        rendered = '$env:AMONGUS_RUNNER = "%s"; & "%s" -m amongus serve --host %s --port %d --data "%s" --pack "%s"' % (
            runner, python_exe, host, port, data_dir, pack_dir
        )
    else:
        rendered = "AMONGUS_RUNNER=%s %s" % (shlex.quote(runner), " ".join(shlex.quote(part) for part in cmd))
    return cmd, rendered


def run_failover(
    *,
    primary_url: str,
    backup: Path,
    secrets: Path,
    pack: Path,
    data_dir: Path,
    host: str = "0.0.0.0",
    port: int = 8000,
    runner: str = "docker",
    timeout: float = 2.0,
    probes: int = 2,
    keep_sessions: bool = False,
    start: bool = False,
    python_exe: str | None = None,
) -> int:
    python_exe = python_exe or sys.executable
    repo_root = Path(__file__).resolve().parents[1]
    server_dir = repo_root / "server"
    env = dict(os.environ)
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(server_dir) + (os.pathsep + existing_pythonpath if existing_pythonpath else "")
    backup = Path(backup)
    secrets = Path(secrets)
    pack = Path(pack)
    data_dir = Path(data_dir)

    if not primary_url.startswith(("http://", "https://")):
        print("failover: --primary-url must start with http:// or https://", file=sys.stderr)
        return 2

    alive, detail = probe_primary(primary_url, timeout=timeout, probes=probes)
    if alive:
        print("FAILOVER REFUSED: primary server still answers (%s)." % detail, file=sys.stderr)
        print("Stop or disconnect the primary server first so two servers never split the event.", file=sys.stderr)
        return 3

    print("Primary confirmed unreachable (%s)." % detail)

    if not backup.is_file():
        print("failover: backup file not found: %s" % backup, file=sys.stderr)
        return 2
    if not secrets.is_file():
        print("failover: secrets file not found: %s" % secrets, file=sys.stderr)
        return 2
    if not (pack / "manifest.json").is_file():
        print("failover: content pack manifest.json not found in %s" % pack, file=sys.stderr)
        return 2
    if data_dir.exists():
        print("failover: destination data directory already exists: %s" % data_dir, file=sys.stderr)
        return 2
    if not data_dir.parent.is_dir():
        print("failover: parent folder of --data does not exist: %s" % data_dir.parent, file=sys.stderr)
        return 2

    recover_cmd = [
        python_exe,
        "-m",
        "amongus",
        "recover",
        "--backup",
        str(backup),
        "--data",
        str(data_dir),
        "--secrets",
        str(secrets),
        "--pack",
        str(pack),
    ]
    if keep_sessions:
        recover_cmd.append("--keep-sessions")

    print("Running: %s" % " ".join(recover_cmd))
    done = subprocess.run(recover_cmd, env=env)
    if done.returncode != 0:
        print("failover: recovery failed with exit code %d." % done.returncode, file=sys.stderr)
        return done.returncode

    serve_cmd, rendered = format_serve_command(
        python_exe=python_exe,
        data_dir=data_dir,
        pack_dir=pack,
        host=host,
        port=port,
        runner=runner,
    )
    print("\nRecovery complete.")
    print("Next steps:")
    print("  1. Restore the venue URL / IP to this standby laptop.")
    print("  2. Check pending scores and workspaces in /admin before resuming the clock.")
    print("  3. Ask teams and staff to sign in again (ship laptops: run `ship login`).")

    if not start:
        print("\nStart the standby server with:")
        print("  %s" % rendered)
        return 0

    env.update(AMONGUS_RUNNER=runner, AMONGUS_DATA=str(data_dir), AMONGUS_PACK=str(pack))
    print("\nStarting standby server (runner=%s)..." % runner)
    started = subprocess.run(serve_cmd, env=env)
    return started.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One-step standby failover using `python -m amongus recover`.")
    parser.add_argument("--primary-url", required=True, help="URL of the primary server to probe (e.g. http://192.168.1.10:8000)")
    parser.add_argument("--backup", type=Path, required=True, help="path to event-latest.sqlite")
    parser.add_argument("--secrets", type=Path, required=True, help="path to primary server's secrets.json")
    parser.add_argument("--pack", type=Path, default=Path(os.environ.get("AMONGUS_PACK") or "pack"), help="content pack folder")
    parser.add_argument("--data", type=Path, required=True, help="NEW data directory for recovered event (parent must exist)")
    parser.add_argument("--host", default="0.0.0.0", help="bind host if starting server (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="bind port if starting server (default: 8000)")
    parser.add_argument("--runner", choices=("docker", "local", "auto"), default="docker", help="scoring runner (default: docker)")
    parser.add_argument("--timeout", type=float, default=2.0, help="HTTP probe timeout in seconds (default: 2.0)")
    parser.add_argument("--probes", type=int, default=2, help="number of probe rounds before declaring primary offline (default: 2)")
    parser.add_argument("--keep-sessions", action="store_true", help="rehearsal only: keep unexpired sessions from backup")
    parser.add_argument("--start", action="store_true", help="start `python -m amongus serve` right after recovery")
    args = parser.parse_args(argv)
    return run_failover(
        primary_url=args.primary_url,
        backup=args.backup,
        secrets=args.secrets,
        pack=args.pack,
        data_dir=args.data,
        host=args.host,
        port=args.port,
        runner=args.runner,
        timeout=args.timeout,
        probes=args.probes,
        keep_sessions=args.keep_sessions,
        start=args.start,
    )


if __name__ == "__main__":
    raise SystemExit(main())
