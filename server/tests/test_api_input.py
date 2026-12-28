"""Hostile or broken requests: nothing is stored that a screen cannot show, and nothing answers with a server error."""
import asyncio
import concurrent.futures
import csv
import io
import json
import threading

import pytest
from conftest import PACK, make_zip
from fastapi.testclient import TestClient

from amongus import hub as hub_module
from amongus.guard import MAX_BODY_BYTES, MAX_JSON_BYTES, client_address
from amongus.main import create_app


def raw(world, who, path, text):
    return world.client.post(path, headers={**who, "content-type": "application/json"}, content=text)


@pytest.mark.parametrize("path,body", [
    ("/api/ship/doctor", '{"ok":true,"python":"\\ud800"}'),
    ("/api/ship/doctor", '{"ok":true,"x":NaN}'),
    ("/api/ship/event", '{"kind":"k","data":{"\\udc00":1}}'),
    ("/api/ship/event", '{"kind":"k","data":[1e999]}'),
    ("/api/dispute", '{"text":"\\ud800"}'),
    ("/api/ship/test-report", '{"modules":{"accounts":{"passed":1000000000000000000000000000000}}}'),
])
def test_values_that_cannot_be_saved_are_refused(world, path, body):
    world.start()
    assert raw(world, world.team("T01"), path, body).status_code == 400
    admin = world.staff("admin")
    assert world.get(admin, "/api/admin/overview").status_code == 200
    assert world.get(world.team("T02"), "/api/lobby").status_code == 200


def test_a_registration_cannot_break_the_lobby(bare):
    bare.game.set_registration(True)
    body = '{"name":"Poison","members":["\\ud800","b"],"emails":["a@b.co"],"tier":"beginner","consent":true}'
    assert raw(bare, {}, "/api/register", body).status_code == 400
    assert not bare.game.db.one("SELECT 1 FROM teams WHERE name = 'Poison'")


def test_a_huge_body_is_refused_before_it_is_read_as_json(world):
    assert raw(world, {}, "/api/login", '{"code":"%s"}' % ("A" * MAX_BODY_BYTES)).status_code == 413
    world.start()
    assert world.client.post("/api/ship/submit", headers=world.team("T01"), content=b"x" * (MAX_BODY_BYTES + 1)).status_code == 413
    assert world.post(world.team("T01"), "/api/ship/event", {"kind": "k", "data": "x" * 20000}).status_code == 413
    assert world.post(world.team("T01"), "/api/ship/doctor", {"ok": True, "log": "x" * 20000}).status_code == 413


@pytest.mark.parametrize("who,path,body", [
    ("mod1", "/api/mod/dispute", {"team": [1], "text": "x"}),
    ("judge1", "/api/admin/adjust", {"team": [], "points": 1, "reason": "r"}),
    ("admin", "/api/admin/teams", {"teams": None}),
    ("admin", "/api/admin/teams", {"teams": "abc"}),
    ("admin", "/api/admin/teams", {"teams": [{}]}),
    ("admin", "/api/admin/teams", {"teams": [{"id": "../../x", "name": "n"}]}),
    ("admin", "/api/admin/teams", {"teams": [{"id": "T01", "name": True}]}),
    ("admin", "/api/admin/teams", {"teams": [{"id": "T01", "name": "n", "members": 5}]}),
    ("admin", "/api/admin/teams", {"teams": [{"id": "T01", "name": "n", "contact": []}]}),
    ("admin", "/api/admin/snapshot", {"name": True}),
    ("admin", "/api/admin/snapshot", {"name": "x" * 300}),
    ("admin", "/api/admin/restore", {"name": [1]}),
])
def test_wrong_types_are_a_client_error(world, who, path, body):
    assert world.post(world.staff(who), path, body).status_code in (400, 404)


def test_a_numeric_reason_is_stored_as_text(world):
    assert world.post(world.staff("judge1"), "/api/admin/adjust", {"team": "T01", "points": 1, "reason": 7}).status_code == 200


def test_oversized_numbers_and_names_in_a_url(world):
    admin = world.staff("admin")
    huge = "9" * 25
    for path in ("/api/mod/clue/%s/approve", "/api/mod/whisper/%s/publish", "/api/mod/wildcard/%s/approve",
                 "/api/staff/dispute/%s/rule", "/api/admin/submission/%s/accept"):
        assert world.post(admin, path % huge).status_code == 422, path
    assert world.get(admin, "/api/mod/overview?zone=" + huge).status_code == 422
    assert world.get(admin, "/api/admin/audit?limit=-1").status_code == 422
    assert world.get(world.team("T01"), "/api/ship/submission/" + huge).status_code == 422
    for path in ("/%00", "/" + "a" * 5000):
        assert world.client.get(path).status_code == 200  # the interface's own page


def test_guesses_sent_together_do_not_all_get_in(world):
    client = TestClient(world.app)
    for path, body in (("/api/staff/login", {"username": "admin", "password": "no"}), ("/api/login", {"code": "T03", "pin": "0"})):
        with concurrent.futures.ThreadPoolExecutor(40) as pool:
            codes = list(pool.map(lambda _: client.post(path, json=body).status_code, range(40)))
        assert codes.count(401) == 8 and codes.count(429) == 32, (path, codes)


def test_good_sign_ins_are_not_counted(world):
    for _ in range(12):
        assert world.client.post("/api/login", json={"code": "T01", "pin": "1001"}).status_code == 200


def test_every_forwarded_line_counts():
    scope = {"client": ("10.0.0.1", 1), "headers": [(b"x-forwarded-for", b"127.0.0.1"), (b"x-forwarded-for", b"9.9.9.9")]}
    assert client_address(scope, 1) == "9.9.9.9"


@pytest.mark.parametrize("field", ["members", "emails"])
def test_a_registration_list_must_be_a_list(bare, field):
    bare.game.set_registration(True)
    body = {"name": "N", "members": ["a", "b"], "emails": ["a@b.co"], "tier": "beginner", "consent": True, field: True}
    assert bare.post({}, "/api/register", body).status_code == 400


def test_exports_hold_no_formulas(bare):
    bare.game.set_registration(True)
    body = {"name": '=HYPERLINK("http://x","y")', "members": ["+1+1", "@b"], "phone": "+919812345678", "college": "-2+3",
            "tier": "beginner", "consent": True}
    team = bare.post({}, "/api/register", body).json()["team"]["id"]
    bare.post(bare.staff("judge1"), "/api/admin/adjust", {"team": team, "points": -5, "reason": "a\r=1+1"})
    for kind in ("registrations", "scores", "totals", "roles", "audit","incidents"):
        text = bare.get(bare.staff("admin"), "/api/admin/export/%s.csv" % kind).text
        for row in csv.reader(io.StringIO(text, newline="")):
            for value in row:
                assert value[:1] not in ("=", "@") and (value[:1] not in "+-" or value.lstrip("+-").replace(".", "").isdigit() or not value), (kind, value)
    registrations = bare.get(bare.staff("admin"), "/api/admin/export/registrations.csv").text
    assert "'=HYPERLINK" in registrations and ",+919812345678," in registrations
    assert ",-5.0," in bare.get(bare.staff("admin"), "/api/admin/export/scores.csv").text


class Socket:
    def __init__(self, stuck=False):
        self.stuck, self.got, self.closed = stuck, [], False

    async def send_text(self, text):
        if self.stuck:
            await asyncio.sleep(3600)
        self.got.append(text)

    async def close(self, code=1000):
        self.closed = True


def test_one_client_that_stops_reading_does_not_stop_the_broadcast(monkeypatch):
    monkeypatch.setattr(hub_module, "SEND_SECONDS", 0.05)

    async def run():
        hub = hub_module.Hub()
        stuck, good = Socket(stuck=True), Socket()
        hub.clients.update({stuck, good})
        await asyncio.wait_for(hub.broadcast({"t": "beat"}), 2)
        await asyncio.sleep(0.01)
        return hub, stuck, good

    hub, stuck, good = asyncio.run(run())
    assert good.got and stuck.closed and hub.clients == {good}


def test_the_socket_takes_a_binary_frame(world):
    with world.client.websocket_connect("/ws") as socket:
        socket.receive_json()
        socket.send_bytes(b"hi")
        socket.send_text("ping")
        assert socket.receive_json()["t"] == "pong"


@pytest.mark.parametrize("damage", [lambda data: b"", lambda data: data[:8192], lambda data: b"junk" * 5000])
def test_a_damaged_snapshot_is_not_restored(world, damage):
    world.game.snapshot("s")
    path = world.game.data_dir / "snapshots" / "s.sqlite"
    path.write_bytes(damage(path.read_bytes()))
    assert world.post(world.staff("admin"), "/api/admin/restore", {"name": "s"}).status_code == 409
    assert world.game.db.scalar("SELECT COUNT(*) FROM teams") == 12


def test_a_snapshot_of_a_running_round_comes_back_paused_where_it_was(world):
    world.start()
    world.clock.t += 100
    world.game.snapshot("s")
    world.clock.t += 1500
    world.game.restore_snapshot("s")
    world.game.tick()
    assert world.game.event()["paused_at"] and world.game.rt() == pytest.approx(100)


def test_a_score_in_flight_is_not_given_to_the_upload_that_took_its_id(world):
    world.start()
    game = world.game
    game.snapshot("s")
    started, release = threading.Event(), threading.Event()
    real = game.scorer

    def slow(*args, **kwargs):
        started.set()
        release.wait(10)
        return real(*args, **kwargs)

    game.inline_scoring, game.scorer = False, slow
    first = game.ship_submit("T01", make_zip(passed=[]))
    assert started.wait(10)
    game.restore_snapshot("s")
    game.inline_scoring, game.scorer = True, lambda *a, **k: (_ for _ in ()).throw(RuntimeError("still waiting"))
    game.enqueue_scoring = lambda submission_id: None
    second = game.ship_submit("T02", make_zip(visible=False))
    assert second["id"] == first["id"]
    release.set()
    game.pool.shutdown(wait=True)
    assert game.db.one("SELECT team_id, status, result FROM submissions") == {"team_id": "T02", "status": "queued", "result": None}


def test_a_second_server_on_one_data_folder_does_not_start(tmp_path):
    def app():
        return create_app(data_dir=tmp_path, pack_dir=PACK, demo=False, scorer=lambda *a, **k: {})

    with TestClient(app()):
        with pytest.raises(RuntimeError, match="already running"):
            with TestClient(app()):
                pass
        app()  # opening the folder without serving it (seed, export) still works
    with TestClient(app()):
        pass  # and the lock goes with the server


def test_a_failing_first_backup_folder_does_not_cost_the_standby_copy(world, tmp_path):
    broken = tmp_path / "not-a-folder"
    broken.write_text("x")
    status = world.game.backup_to(broken, tmp_path / "standby")
    assert status["error"] and (tmp_path / "standby" / "event-latest.sqlite").exists()


def test_a_password_changed_in_the_secrets_file_takes_over_at_the_next_start(world):
    old = world.staff("mod1")
    before = world.secrets["mod1"]
    path = world.game.data_dir / "secrets.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["staff"]["mod1"] = "rotated-pass"
    path.write_text(json.dumps(data), encoding="utf-8")
    kept = world.staff("admin")
    client = TestClient(create_app(data_dir=world.game.data_dir, pack_dir=PACK, demo=False, now=world.clock,
                                   scorer=world.game.scorer, start_loops=False))
    assert client.get("/api/mod/overview", headers=old).status_code == 401
    assert client.get("/api/admin/overview", headers=kept).status_code == 200
    login = lambda password: client.post("/api/staff/login", json={"username": "mod1", "password": password}).status_code
    assert login(before) == 401 and login("rotated-pass") == 200


def damaged_zips():
    good = make_zip(passed=[])
    directory = good.index(b"PK\x01\x02")
    version = bytearray(good)
    version[directory + 6] = 99  # "version needed to extract"
    name = bytearray(good)
    name[directory + 9] |= 0x08  # the name claims to be UTF-8 ...
    name[directory + 46] = 0xFF  # ... and is not
    content = bytearray(good)
    content[good.index(b"team copy")] ^= 1  # checksum no longer matches
    return [bytes(version), bytes(name), bytes(content)]


@pytest.mark.parametrize("index", range(3))
def test_a_damaged_zip_is_refused(world, index):
    world.start()
    reply = world.client.post("/api/ship/submit", headers=world.team("T01"), content=damaged_zips()[index])
    assert reply.status_code == 400, reply.text


@pytest.mark.parametrize("at", ["nan", "-inf"])
def test_a_start_time_written_as_text_cannot_break_the_health_check(world, at):
    assert world.post(world.staff("admin"), "/api/admin/start-time", {"at": at}).status_code == 400
    assert world.client.get("/api/health").status_code == 200


def test_a_list_for_a_team_in_a_strategy_award_is_refused(world):
    body = {"team": ["x"], "points": 1, "reason": "r", "category": "strategy"}
    assert world.post(world.staff("judge1"), "/api/admin/adjust", body).status_code == 404


def test_a_moderator_cannot_log_a_dispute_for_another_zone(bare):
    bare.game.assign_roles(seed="z", zones=2)
    other = bare.game.db.one("SELECT id FROM teams WHERE zone = 1")["id"]
    assert bare.post(bare.staff("mod2"), "/api/mod/dispute", {"team": other, "text": "x"}).status_code == 403
    assert bare.post(bare.staff("mod1"), "/api/mod/dispute", {"team": other, "text": "x"}).status_code == 200


def test_json_has_a_smaller_limit_than_an_upload(world):
    assert raw(world, {}, "/api/login", '{"code":"%s"}' % ("A" * MAX_JSON_BYTES)).status_code == 413
    world.start()
    assert world.client.post("/api/ship/submit", headers=world.team("T01"), content=b"x" * (MAX_JSON_BYTES + 1)).status_code == 400


def test_restoring_a_snapshot_does_not_bring_back_an_old_staff_password(world):
    world.game.snapshot("s")
    old = world.secrets["mod1"]
    world.game.ensure_staff({"mod1": ("moderator", 1, "rotated-pass")})
    world.game.restore_snapshot("s")
    login = lambda password: world.client.post("/api/staff/login", json={"username": "mod1", "password": password}).status_code
    assert login(old) == 401 and login("rotated-pass") == 200


def test_registration_closes_automatically_at_seven_days_before_scheduled_start(bare):
    game = bare.game
    game.set_registration(True)
    game.set_start_time(bare.clock.t + 8 * 86400)
    assert game.registration_open() is True
    game.set_start_time(bare.clock.t + 6 * 86400)
    assert game.registration_open() is False
    response = bare.client.post("/api/register", json={"name": "Late Team", "members": ["A", "B"],
                                  "emails": ["a@example.com"], "tier": "beginner", "consent": True})
    assert response.status_code == 403
