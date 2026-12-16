"""Authentication, sensitive responses and the public live-update channel."""
import sqlite3

import pytest

from conftest import World

from amongus import config
from amongus.guard import Guard


@pytest.mark.parametrize("path", ["/api/admin/cards", "/api/admin/export/registrations.csv", "/api/admin/export/scores.csv"])
def test_staff_files_require_headers_and_are_not_cached(world, path):
    staff = world.staff("admin")
    token = staff["Authorization"].split()[1]
    assert world.client.get(path, params={"token": token}).status_code == 401
    assert Guard._session({"query_string": ("token=" + token).encode()}) is None
    response = world.get(staff, path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_login_and_personal_state_are_not_cached(world):
    login = world.client.post("/api/staff/login", json={"username": "admin", "password": world.secrets["admin"]})
    assert login.status_code == 200
    assert login.headers["cache-control"] == "no-store"
    for headers in ({}, world.team("T01")):
        assert world.get(headers, "/api/state").headers["cache-control"] == "no-store"


def test_live_socket_only_needs_a_public_clock_and_version(world):
    with world.client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"t": "hello", "now": world.clock(), "v": world.game.version}
        ws.send_text("ping")
        assert ws.receive_json() == {"t": "pong", "now": world.clock()}
    assert world.app.state.hub.count() == 0


@pytest.mark.parametrize("kind, path", [("team", "/api/state"), ("staff", "/api/admin/overview")])
def test_sign_out_only_revokes_the_calling_session(world, kind, path):
    first = world.team("T01") if kind == "team" else world.staff("admin")
    world._tokens.clear()  # a second device signs into the same account
    other = world.team("T01") if kind == "team" else world.staff("admin")
    assert world.post({}, "/api/logout").status_code == 401
    assert world.post(first, "/api/logout").status_code == 200
    assert world.get(first, path).status_code == 401
    assert world.post(first, "/api/logout").status_code == 401
    assert world.get(other, path).status_code == 200


@pytest.mark.parametrize("demo", [False, True])
def test_snapshot_restores_never_revive_signed_out_sessions(world, demo):
    active = world.staff("admin")
    revoked = world.team("T01")
    world.game.snapshot("round")
    after = world.team("T02")
    assert world.post(revoked, "/api/logout").status_code == 200
    world.game.restore_snapshot("round", keep_sessions=demo)
    assert world.get(revoked, "/api/state").status_code == 401
    assert world.get(active, "/api/admin/overview").status_code == 200
    assert world.get(after, "/api/state").status_code == (200 if demo else 401)


def test_session_age_config_has_a_finite_default_and_rejects_invalid_limits(monkeypatch):
    monkeypatch.delenv("AMONGUS_SESSION_HOURS", raising=False)
    assert config.session_seconds() == 12 * 3600
    monkeypatch.setenv("AMONGUS_SESSION_HOURS", "168")
    assert config.session_seconds() == 7 * 24 * 3600
    for invalid in ("", "0", "169", "1.5", "never"):
        monkeypatch.setenv("AMONGUS_SESSION_HOURS", invalid)
        with pytest.raises(ValueError, match="AMONGUS_SESSION_HOURS"):
            config.session_seconds()


def test_polling_and_pausing_the_round_do_not_extend_the_session_deadline(tmp_path, monkeypatch):
    monkeypatch.setenv("AMONGUS_SESSION_HOURS", "8")
    world = World(tmp_path)
    try:
        team, staff = world.team("T01"), world.staff("admin")
        world.start()
        world.game.pause()
        world.clock.t += 8 * 3600 - 1
        assert world.get(team, "/api/state").status_code == 200
        assert world.get(staff, "/api/admin/overview").status_code == 200
        world.clock.t += 1
        assert world.get(team, "/api/state").status_code == 401
        assert world.get(staff, "/api/admin/overview").status_code == 401
        world._tokens.clear()
        assert world.get(world.team("T01"), "/api/state").status_code == 200
    finally:
        world.game.pool.shutdown(wait=False, cancel_futures=True)


def test_only_fingerprints_reach_the_database_and_backups(world, tmp_path):
    team = world.team("T01")
    staff = world.staff("admin")
    bearers = {headers["Authorization"].split()[1] for headers in (team, staff)}
    stored = {row["token"] for row in world.game.db.query("SELECT token FROM sessions")}
    assert len(stored) == 2 and stored.isdisjoint(bearers)
    assert all(world.game.session(key) is None for key in stored)
    world.game.backup_to(tmp_path / "standby")
    with sqlite3.connect(tmp_path / "standby" / "event-latest.sqlite") as saved:
        assert {r[0] for r in saved.execute("SELECT token FROM sessions")} == stored


@pytest.mark.parametrize("demo", [False, True])
def test_expired_tokens_are_pruned_before_backup_and_snapshot_restore(world, tmp_path, demo):
    team = world.team("T01")
    world.clock.t += 1
    staff = world.staff("admin")
    world.game.snapshot("start")
    world.clock.t += config.session_seconds() - 1
    world.game.backup_to(tmp_path / "standby")
    with sqlite3.connect(tmp_path / "standby" / "event-latest.sqlite") as saved:
        assert saved.execute("SELECT kind FROM sessions").fetchall() == [("staff",)]
    world.game.restore_snapshot("start", keep_sessions=demo)
    assert world.get(team, "/api/state").status_code == 401
    assert world.get(staff, "/api/admin/overview").status_code == 200
    world.clock.t += 1
    world.game.snapshot("end")
    assert world.game.db.scalar("SELECT COUNT(*) FROM sessions") == 0


def test_upgrade_preserves_live_sessions_and_old_snapshots_without_reissuing_tokens(world):
    game = world.game
    headers = world.team("T01")
    bearer = headers["Authorization"].split()[1]
    game.db.execute("UPDATE sessions SET token = ?", (bearer,))  # previous schema stored the original bearer
    game.db.backup(game.data_dir / "snapshots" / "old.sqlite")
    game._upgrade_sessions()
    game._upgrade_sessions()
    assert game.db.scalar("SELECT token FROM sessions") != bearer
    assert world.get(headers, "/api/state").status_code == 200
    game.restore_snapshot("old")
    assert game.db.scalar("SELECT token FROM sessions") != bearer
    assert world.post(headers, "/api/logout").status_code == 200
    game.restore_snapshot("old")
    assert world.get(headers, "/api/state").status_code == 401


def test_changing_the_pin_revokes_only_the_affected_teams_sessions(world):
    first = world.team("T01")
    world._tokens.clear()
    second, other = world.team("T01"), world.team("T02")
    world.game.add_team("T01", "Corrected name")
    assert world.get(first, "/api/state").status_code == 200
    world.game.add_team("T01", "Corrected name", pin="changed")
    assert world.get(first, "/api/state").status_code == 401
    assert world.get(second, "/api/state").status_code == 401
    assert world.get(other, "/api/state").status_code == 200
