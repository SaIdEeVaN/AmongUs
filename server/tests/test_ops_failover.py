"""Tests for ops/failover.py (refuses if primary answers, recovers when down)."""
import http.server
import importlib.util
import socket
import sqlite3
import threading
from pathlib import Path

from amongus.recovery import BACKUP_NAME
from conftest import PACK

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "ops" / "failover.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("failover_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _unused_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _start_stub_server(status_by_path: dict[str, int]):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            code = status_by_path.get(self.path, 404)
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, format, *args):
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def test_refuses_failover_when_primary_health_answers_200(world, tmp_path: Path):
    mod = _load_module()
    standby = tmp_path / "standby"
    assert world.game.backup_to(standby)["error"] is None
    destination = tmp_path / "recovered"

    server, url = _start_stub_server({"/api/health": 200, "/api/ready": 200})
    try:
        rc = mod.main([
            "--primary-url", url,
            "--backup", str(standby / BACKUP_NAME),
            "--secrets", str(world.game.data_dir / "secrets.json"),
            "--pack", str(PACK),
            "--data", str(destination),
            "--timeout", "1",
            "--probes", "1",
        ])
    finally:
        server.shutdown()
        server.server_close()

    assert rc == 3
    assert not destination.exists()


def test_refuses_failover_when_primary_answers_503(world, tmp_path: Path):
    mod = _load_module()
    standby = tmp_path / "standby"
    assert world.game.backup_to(standby)["error"] is None
    destination = tmp_path / "recovered"

    server, url = _start_stub_server({"/api/health": 503, "/api/ready": 503})
    try:
        rc = mod.main([
            "--primary-url", url,
            "--backup", str(standby / BACKUP_NAME),
            "--secrets", str(world.game.data_dir / "secrets.json"),
            "--pack", str(PACK),
            "--data", str(destination),
            "--timeout", "1",
            "--probes", "1",
        ])
    finally:
        server.shutdown()
        server.server_close()

    assert rc == 3
    assert not destination.exists()


def test_recovers_when_primary_is_offline(world, tmp_path: Path):
    mod = _load_module()
    world.start()
    world.clock.t += 45
    standby = tmp_path / "standby"
    assert world.game.backup_to(standby)["error"] is None
    destination = tmp_path / "recovered"
    dead_url = f"http://127.0.0.1:{_unused_port()}"

    rc = mod.main([
        "--primary-url", dead_url,
        "--backup", str(standby / BACKUP_NAME),
        "--secrets", str(world.game.data_dir / "secrets.json"),
        "--pack", str(PACK),
        "--data", str(destination),
        "--timeout", "0.5",
        "--probes", "1",
    ])
    assert rc == 0
    assert (destination / "event.sqlite").is_file()
    assert (destination / "secrets.json").is_file()
    with sqlite3.connect(destination / "event.sqlite") as conn:
        status, paused_at = conn.execute("SELECT status, paused_at FROM event").fetchone()
    assert status == "running"
    assert paused_at is not None
