"""The pre-flight check says what would go wrong before the event starts."""
from amongus import preflight


def checks(world):
    reply = world.get(world.staff("admin"), "/api/admin/preflight")
    assert reply.status_code == 200, reply.text
    body = reply.json()
    return body["overall"], {c["key"]: c for c in body["checks"]}


def test_it_names_what_is_not_ready_and_turns_green_as_it_is_fixed(world):
    overall, found = checks(world)
    assert found["roles"]["state"] == "ok"
    assert found["pack"]["state"] == "warn" and "sample pack" in found["pack"]["detail"]
    assert found["signed_in"]["state"] == "warn" and "T01" in found["signed_in"]["detail"]
    assert found["moderators"]["state"] == "warn" and "zone 1" in found["moderators"]["detail"]
    for n in range(1, 13):
        world.team("T%02d" % n)
        world.game.ship_doctor("T%02d" % n, {"ok": True})
    world.staff("mod1")
    _, found = checks(world)
    assert [found[k]["state"] for k in ("signed_in", "ready", "moderators")] == ["ok", "ok", "ok"]
    assert overall in ("warn", "fail")


def test_before_roles_are_assigned_it_says_do_not_start(bare):
    overall, found = checks(bare)
    assert overall == "fail" and found["roles"]["state"] == "fail"


def test_backup_state(world):
    assert checks(world)[1]["backup"]["state"] == "warn"  # none yet
    world.game.backup_status = {"last": world.clock.t, "error": "disk full"}
    assert checks(world)[1]["backup"]["state"] == "fail"
    world.game.backup_status = {"last": world.clock.t, "error": None}
    world.game.standby_dir = "/mnt/standby"
    assert checks(world)[1]["backup"]["state"] == "ok"
    world.clock.t += 600
    assert checks(world)[1]["backup"]["state"] == "warn"


def test_low_disk_stops_the_start(world, monkeypatch):
    monkeypatch.setattr(preflight.shutil, "disk_usage", lambda path: type("U", (), {"free": 100 * 1024 ** 2})())
    assert checks(world)[1]["disk"]["state"] == "fail"


def test_only_the_admin_may_look(world):
    team = world.team("T01")
    for who in (team, world.staff("mc"), world.staff("mod1"), world.staff("judge1"), {}):
        assert world.get(who, "/api/admin/preflight").status_code in (401, 403)
        assert world.post(who, "/api/admin/preflight/selftest").status_code in (401, 403)


def test_the_self_test_wants_every_test_to_pass(world):
    world.game.scorer = lambda number, data: {"passed": ["a"], "failed": []}
    assert world.post(world.staff("admin"), "/api/admin/preflight/selftest").json()["ok"] is True
    world.game.scorer = lambda number, data: {"passed": ["a"], "failed": ["b"]}
    assert world.post(world.staff("admin"), "/api/admin/preflight/selftest").json()["ok"] is False

    def broken(number, data):
        raise RuntimeError("no such image: amongus-sandbox")

    world.game.scorer = broken
    reply = world.post(world.staff("admin"), "/api/admin/preflight/selftest").json()
    assert reply["ok"] is False and "no such image" in reply["detail"]


def test_the_real_scorer_passes_its_own_self_test(world):
    from amongus import sandbox

    world.game.scorer = sandbox.make_scorer(world.pack, sandbox.LocalRunner(), runs=1)
    world.game.runner_name = "local"
    reply = world.game.scorer_selftest()
    assert reply["ok"], reply["detail"]
