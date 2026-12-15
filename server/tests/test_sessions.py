"""Authentication, sensitive responses and the public live-update channel."""
import pytest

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
