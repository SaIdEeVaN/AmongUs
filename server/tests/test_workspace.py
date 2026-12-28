"""The browser workspace: a team's code on the server, sabotage landing through the same rules as on a laptop, and the codes working
against the real sandbox."""
import io
import json
import sys
import zipfile

import pytest
from fastapi.testclient import TestClient

from conftest import PACK, ROOT

sys.path.insert(0, str(ROOT / "ship"))
import ship as shiplib  # noqa: E402

from amongus import config, patching  # noqa: E402
from amongus.demo import seed_demo  # noqa: E402
from amongus.main import create_app  # noqa: E402
from amongus.pack import Pack  # noqa: E402

BILLING = "orbitmart/billing.py"


# ----------------------------------------------------------------------------- helpers
def crew(world):
    return world.with_role("crewmate")


def an_impostor(world):
    return world.with_role("impostor")[0]


def open_ws(world, team_id):
    reply = world.post(world.team(team_id), "/api/workspace/open")
    assert reply.status_code == 200, reply.text
    return reply.json()


def view(world, team_id):
    return world.get(world.team(team_id), "/api/workspace").json()


def file_of(workspace, path):
    return next(f for f in workspace["files"] if f["path"] == path)


def save(world, team_id, path, content, base_version):
    return world.client.put("/api/workspace/file", headers=world.team(team_id), json={"path": path, "content": content, "base_version": base_version})


def sabotage(world, patch="S1-01", at=241):
    """An Impostor queues a patch and the first drop window releases it."""
    assert world.post(world.team(an_impostor(world)), "/api/role/sabotage", {"patch": patch}).status_code == 200
    world.at(at)


def release_text(world, path, number=1):
    return zipfile.ZipFile(io.BytesIO(world.pack.release_zip(number))).read(path).decode("utf-8")


# ----------------------------------------------------------------------------- opening and saving
def test_a_workspace_opens_from_the_release_and_only_while_a_round_runs(world):
    team = crew(world)[0]
    before = view(world, team)
    assert before["enabled"] and not before["open"] and not before["available"]
    assert world.post(world.team(team), "/api/workspace/open").status_code == 409  # no round is running yet
    world.start()
    opened = open_ws(world, team)
    assert [f["path"] for f in opened["files"]] == world.pack.editable
    for item in opened["files"]:
        assert item["content"] == release_text(world, item["path"]) and item["version"] == 1 and item["origin"] == "release" and not item["changed"]
    assert open_ws(world, team)["rev"] == opened["rev"]  # opening twice changes nothing
    assert world.get(world.team(team), "/api/state").json()["workspace"] == {"enabled": True, "open": True, "rev": opened["rev"], "language": "python"}
    assert world.get(world.team(crew(world)[1]), "/api/state").json()["workspace"]["open"] is False


def test_a_save_bumps_the_version_and_a_stale_save_is_refused_with_the_current_copy(world):
    world.start()
    team = crew(world)[0]
    item = file_of(open_ws(world, team), BILLING)
    mine = item["content"] + "\n# note to self\n"
    done = save(world, team, BILLING, mine, item["version"])
    assert done.status_code == 200 and done.json()["version"] == 2
    stale = save(world, team, BILLING, "x = 1\n", 1)  # a second screen that still holds version 1
    assert stale.status_code == 409
    assert stale.json()["current"] == {"path": BILLING, "content": mine, "version": 2, "origin": "edit"}
    after = file_of(view(world, team), BILLING)
    assert after["content"] == mine and after["changed"] and after["origin"] == "edit"
    again = save(world, team, BILLING, mine, 2)
    assert again.json().get("unchanged") and again.json()["version"] == 2  # saving the same text is not a new version


def test_a_save_refuses_other_files_binary_text_and_oversized_files_and_tidies_line_endings(world):
    world.start()
    team = crew(world)[0]
    open_ws(world, team)
    assert save(world, team, "tests/test_smoke.py", "x", 1).status_code == 400  # only the editable files
    assert save(world, team, BILLING, None, 1).status_code == 400
    assert save(world, team, BILLING, "a\x00b", 1).status_code == 400
    assert save(world, team, BILLING, "x" * (config.WEB_MAX_FILE_BYTES + 1), 1).status_code == 413
    assert save(world, team, BILLING, "a = 1\r\nb = 2\r", 1).status_code == 200
    assert file_of(view(world, team), BILLING)["content"] == "a = 1\nb = 2\n"
    assert world.client.put("/api/workspace/file", headers=world.team(team), json={"path": BILLING, "content": "a = 1\n"}).status_code == 400  # no version sent


def test_the_workspace_locks_at_the_hard_stop_after_a_short_grace(world):
    world.start()
    team, other = crew(world)[:2]
    item = file_of(open_ws(world, team), BILLING)
    world.at(config.HARD_STOP + 1)  # an autosave already on its way still lands
    assert save(world, team, BILLING, item["content"] + "# last words\n", 1).status_code == 200
    world.at(config.HARD_STOP + config.WEB_SAVE_GRACE + 1)
    assert save(world, team, BILLING, item["content"] + "# too late\n", 2).status_code == 423
    assert world.post(world.team(team), "/api/workspace/submit").status_code == 423
    assert world.post(world.team(other), "/api/workspace/open").status_code == 423
    assert view(world, team)["locked"] is True


def test_teams_cannot_touch_each_others_workspaces(world):
    world.start()
    a, b = crew(world)[:2]
    open_ws(world, a)
    assert save(world, b, BILLING, "x = 1\n", 1).status_code == 409  # b has not opened one, and a's is out of reach
    assert world.client.get("/api/workspace").status_code == 401
    assert world.client.get("/api/workspace", headers=world.staff("admin")).status_code == 403


# ----------------------------------------------------------------------------- sabotage lands on the server
def test_a_released_patch_lands_in_a_crew_workspace_and_never_in_an_impostors(world):
    world.start()
    crewman, imp = crew(world)[0], an_impostor(world)
    open_ws(world, crewman)
    open_ws(world, imp)
    sabotage(world)
    assert world.game.ws_tick() == 1
    hit = view(world, crewman)
    billing = file_of(hit, BILLING)
    assert 'Decimal("0.08")' in billing["content"] and billing["origin"] == "patch" and billing["version"] == 2 and billing["changed"]
    patch = hit["patches"][0]
    assert (patch["status"], patch["window"], patch["files"]) == ("applied", 1, [BILLING]) and "0.08" in patch["diff"]
    assert 'Decimal("0.07")' in file_of(view(world, imp), BILLING)["content"]
    assert world.game.db.one("SELECT status FROM deliveries WHERE team_id = ?", (crewman,))["status"] == "applied"  # the row ship_applied writes
    assert world.game.db.one("SELECT 1 FROM deliveries WHERE team_id = ?", (imp,)) is None
    assert world.get(world.team(crewman), "/api/state").json()["mission"]["drops"] == 1
    assert world.game.ws_tick() == 0  # nothing is delivered twice


def test_a_detective_is_sabotaged_like_any_crew_and_a_ghost_is_not(world):
    world.start()
    detective, ghost = world.with_role("detective")[0], crew(world)[0]
    open_ws(world, detective)
    open_ws(world, ghost)
    world.game.db.execute("UPDATE teams SET status = 'ejected' WHERE id = ?", (ghost,))
    sabotage(world)
    world.game.ws_tick()
    assert 'Decimal("0.08")' in file_of(view(world, detective), BILLING)["content"]
    assert 'Decimal("0.07")' in file_of(view(world, ghost), BILLING)["content"]


def test_a_patch_that_collides_with_the_teams_edit_is_a_conflict_and_leaves_their_code_alone(world):
    world.start()
    team = crew(world)[0]
    item = file_of(open_ws(world, team), BILLING)
    mine = item["content"].replace('Decimal("0.07")', 'Decimal("0.075")')
    assert mine != item["content"] and save(world, team, BILLING, mine, 1).status_code == 200
    sabotage(world)
    world.game.ws_tick()
    after = view(world, team)
    assert file_of(after, BILLING)["content"] == mine and file_of(after, BILLING)["version"] == 2
    assert after["patches"][0]["status"] == "conflict"
    assert any(c["team"] == team and c["status"] == "conflict" for c in world.get(world.staff("mod1"), "/api/mod/overview").json()["conflicts"])


def test_a_patch_far_from_the_teams_edit_merges_into_it(world):
    world.start()
    team = crew(world)[0]
    item = file_of(open_ws(world, team), BILLING)
    mine = item["content"] + "\n\ndef my_helper():\n    return 42\n"
    assert save(world, team, BILLING, mine, 1).status_code == 200
    sabotage(world)
    world.game.ws_tick()
    merged = file_of(view(world, team), BILLING)["content"]
    assert 'Decimal("0.08")' in merged and "def my_helper" in merged  # `git apply --3way` kept both


def test_a_save_that_lands_while_git_is_working_is_not_lost(world, monkeypatch):
    world.start()
    team = crew(world)[0]
    item = file_of(open_ws(world, team), BILLING)
    sabotage(world)
    real, hooked = patching.apply_diffs, []

    def racing(release, current, diffs, editable):
        if not hooked:  # the team saves a harmless edit to the very file the patch touches, while git is busy
            hooked.append(1)
            assert save(world, team, BILLING, item["content"] + "# mine\n", 1).status_code == 200
        return real(release, current, diffs, editable)

    monkeypatch.setattr(patching, "apply_diffs", racing)
    world.game.ws_tick()
    final = file_of(view(world, team), BILLING)
    assert 'Decimal("0.08")' in final["content"] and "# mine" in final["content"]  # the stale result was thrown away and redone
    assert world.game.db.scalar("SELECT COUNT(*) FROM deliveries WHERE team_id = ?", (team,)) == 1


def test_a_browser_team_is_handed_nothing_by_the_ship_api_but_a_laptop_team_is(world):
    world.start()
    browser, laptop = crew(world)[:2]
    open_ws(world, browser)
    sabotage(world)
    assert world.get(world.team(browser), "/api/ship/pending").json()["patches"] == []
    assert len(world.get(world.team(laptop), "/api/ship/pending").json()["patches"]) == 1


def test_switching_from_a_laptop_to_the_browser_is_no_escape_from_a_patch(world):
    world.start()
    team = crew(world)[0]
    sabotage(world)
    pending = world.get(world.team(team), "/api/ship/pending").json()["patches"]
    assert len(pending) == 1
    world.post(world.team(team), "/api/ship/applied", {"event": pending[0]["id"], "status": "applied"})  # the laptop took it
    open_ws(world, team)  # a fresh copy of the release
    world.game.ws_tick()
    assert 'Decimal("0.08")' in file_of(view(world, team), BILLING)["content"]
    assert world.game.db.scalar("SELECT COUNT(*) FROM deliveries WHERE team_id = ?", (team,)) == 1


def test_a_team_that_opens_its_workspace_late_receives_every_earlier_drop(world):
    world.start()
    team = crew(world)[0]
    sabotage(world, "S1-01", 241)
    world.at(300)
    open_ws(world, team)  # minute 5: the 4:00 drop is already behind
    world.game.ws_tick()
    assert 'Decimal("0.08")' in file_of(view(world, team), BILLING)["content"]


def test_a_browser_team_reads_a_brief_that_never_mentions_ship_commands(world):
    world.start()
    laptop, browser = crew(world)[:2]
    open_ws(world, browser)
    mine = " ".join(world.get(world.team(browser), "/api/state").json()["mission"]["brief"]).lower()
    theirs = " ".join(world.get(world.team(laptop), "/api/state").json()["mission"]["brief"]).lower()
    assert "run code" in mine and "ship" not in mine
    assert "ship test" in theirs  # a laptop team still gets the commands
    for number, lines in config.ROUND_BRIEFS_WEB.items():
        assert len(lines) == 3 and "ship" not in " ".join(lines).lower(), "round %d brief" % number


def test_the_ship_status_and_scan_tools_still_work_for_a_browser_team(world):
    world.start()
    team = crew(world)[0]
    open_ws(world, team)
    assert world.post(world.team(team), "/api/workspace/test-report", {"modules": {"accounts": {"passed": 3, "failed": 1}}}).status_code == 200
    state = world.get(world.team(team), "/api/state").json()
    assert state["mission"]["tests"]["passed"] == 3 and state["mission"]["tests"]["failed"] == 1 and state["mission"]["attempts"] == 1
    assert world.get(world.team(team), "/api/tools/scan").status_code == 200


# ----------------------------------------------------------------------------- the revert token, the zip, the submit
def test_the_revert_token_restores_a_browser_file_to_the_release(world):
    world.start()
    team = crew(world)[0]
    item = file_of(open_ws(world, team), BILLING)
    assert save(world, team, BILLING, item["content"] + "# oops\n", 1).status_code == 200
    reply = world.post(world.team(team), "/api/tools/revert", {"file": BILLING})
    assert reply.status_code == 200 and reply.json()["restored"] is True
    back = file_of(view(world, team), BILLING)
    assert back["content"] == release_text(world, BILLING) and back["origin"] == "revert" and back["version"] == 3 and not back["changed"]
    assert world.post(world.team(team), "/api/tools/revert", {"file": BILLING}).status_code == 409  # one per game


def test_the_submission_zip_holds_only_the_editable_files_and_is_the_same_bytes_for_the_same_code(world, monkeypatch):
    world.start()
    team = crew(world)[0]
    open_ws(world, team)
    first = world.game.ws_zip(team, 1)
    assert zipfile.ZipFile(io.BytesIO(first)).namelist() == world.pack.editable
    ticks = iter(range(2030, 2100))  # a clock that moves every call: only a fixed timestamp in the zip keeps the bytes equal
    monkeypatch.setattr("time.localtime", lambda *_args: (next(ticks), 1, 1, 0, 0, 0, 0, 1, 0))
    assert world.game.ws_zip(team, 1) == first  # identical code is identical bytes, so a repeat is recognised and never scored twice
    monkeypatch.undo()
    world.game.db.execute("INSERT INTO workspace_files (team_id, round_no, path, content, version, updated_at, origin) VALUES (?, 1, 'tests/conftest.py', 'evil', 1, 0, 'edit')", (team,))
    assert zipfile.ZipFile(io.BytesIO(world.game.ws_zip(team, 1))).namelist() == world.pack.editable  # a stray row never reaches the scorer
    assert save(world, team, BILLING, file_of(view(world, team), BILLING)["content"] + "# edit\n", 1).status_code == 200
    assert world.game.ws_zip(team, 1) != first


def test_submit_uses_the_normal_scorer_recognises_a_repeat_and_rate_limits_new_code(world):
    world.start()
    team = crew(world)[0]
    who = world.team(team)
    open_ws(world, team)
    first = world.post(who, "/api/workspace/submit")
    assert first.status_code == 200 and first.json()["repeated"] is False
    again = world.post(who, "/api/workspace/submit")
    assert again.json()["repeated"] is True and again.json()["id"] == first.json()["id"]
    assert world.game.db.scalar("SELECT COUNT(*) FROM submissions WHERE team_id = ?", (team,)) == 1
    assert view(world, team)["submission"]["status"] == "scored"
    item = file_of(view(world, team), BILLING)
    assert save(world, team, BILLING, item["content"] + "# one more\n", 1).status_code == 200
    soon = world.post(who, "/api/workspace/submit")
    assert soon.status_code == 429 and soon.json()["retry_in"] >= 1
    world.clock.t += config.WEB_SUBMIT_COOLDOWN + 1
    assert world.post(who, "/api/workspace/submit").json()["repeated"] is False


def test_the_hard_stop_uploads_every_browser_workspace_once_and_only_those(world):
    world.start()
    a, b, laptop = crew(world)[:3]
    open_ws(world, a)
    open_ws(world, b)
    world.post(world.team(a), "/api/workspace/submit")  # a already sent this code by hand: the final one is recognised, not scored twice
    world.at(config.HARD_STOP + config.WEB_FINAL_DELAY - 1)
    world.game.ws_tick()
    assert world.game.db.scalar("SELECT COUNT(*) FROM submissions WHERE kind = 'final'", default=0) == 0  # still inside the grace
    world.at(config.HARD_STOP + config.WEB_FINAL_DELAY + 1)
    world.game.ws_tick()
    finals = sorted(r["team_id"] for r in world.game.db.query("SELECT team_id FROM submissions WHERE kind = 'final'"))
    assert finals == sorted([a, b]) and laptop not in finals
    world.game.ws_tick()
    assert world.game.db.scalar("SELECT COUNT(*) FROM submissions WHERE kind = 'final'") == 2  # once


def test_with_uploads_switched_off_a_team_can_edit_but_not_submit(world):
    world.game.allow_uploads = False  # the public posture: nothing a visitor sends is ever scored
    world.start()
    team = crew(world)[0]
    item = file_of(open_ws(world, team), BILLING)
    assert save(world, team, BILLING, item["content"] + "# fine\n", 1).status_code == 200
    assert world.post(world.team(team), "/api/workspace/submit").status_code == 403
    world.at(config.HARD_STOP + config.WEB_FINAL_DELAY + 1)
    world.game.ws_tick()
    assert world.game.db.scalar("SELECT COUNT(*) FROM submissions", default=0) == 0


def test_a_lite_showcase_lets_a_visitor_write_and_test_code_but_never_runs_or_scores_it(tmp_path):
    app = create_app(data_dir=tmp_path, pack_dir=PACK, demo=True, lite=True, start_loops=False)
    game = app.state.game
    seed_demo(game, 12, "demo")
    game.start_round(1)
    client = TestClient(app)
    who = {"Authorization": "Bearer " + client.post("/api/login", json={"code": "T01", "pin": "1001"}).json()["token"]}
    assert client.get("/api/state", headers=who).json()["workspace"]["enabled"] is True
    opened = client.post("/api/workspace/open", headers=who).json()
    item = next(f for f in opened["files"] if f["path"] == BILLING)
    assert client.put("/api/workspace/file", headers=who, json={"path": BILLING, "content": item["content"] + "# mine\n", "base_version": 1}).status_code == 200
    assert client.get("/api/workspace/kit", headers=who).status_code == 200  # the browser can run the visible tests
    assert opened["uploads"] is False and client.get("/api/state", headers=who).json()["uploads"] is False
    refused = client.post("/api/workspace/submit", headers=who)
    assert refused.status_code == 403 and "switched off" in refused.json()["error"]  # nothing a visitor writes reaches the scorer
    game.skip_to(config.HARD_STOP + config.WEB_FINAL_DELAY + 1)
    game.ws_tick()
    assert game.db.scalar("SELECT COUNT(*) FROM submissions WHERE team_id = 'T01'", default=0) == 0
    game.pool.shutdown(wait=False, cancel_futures=True)


@pytest.mark.parametrize("env,uploads", [
    ({"AMONGUS_PUBLIC": "1", "AMONGUS_RUNNER": "local"}, False),                           # a public host and a runner that is not a boundary
    ({"AMONGUS_PUBLIC": "1", "AMONGUS_RUNNER": "local", "AMONGUS_UPLOADS": "1"}, True),   # unless the organizer says so, knowingly
    ({"AMONGUS_PUBLIC": "1", "AMONGUS_RUNNER": "docker"}, True),                           # an isolated runner is fine
    ({"AMONGUS_RUNNER": "local"}, True),                                                   # a laptop on the venue LAN: the playbook's setup
])
def test_a_public_host_takes_no_uploads_with_a_runner_that_is_not_a_boundary(tmp_path, monkeypatch, env, uploads):
    for key in ("AMONGUS_PUBLIC", "AMONGUS_RUNNER", "AMONGUS_UPLOADS"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    app = create_app(data_dir=tmp_path, pack_dir=PACK, demo=False, start_loops=False)
    assert app.state.game.allow_uploads is uploads
    app.state.game.pool.shutdown(wait=False, cancel_futures=True)


def test_a_browser_that_can_run_python_makes_a_team_ready_but_never_overrules_a_laptops_check(world):
    a, b = crew(world)[:2]

    def ready(team):
        return next(r for r in world.get(world.staff("mod1"), "/api/mod/overview").json()["roster"] if r["id"] == team)["doctor_ok"]

    assert ready(a) is False
    world.post(world.team(a), "/api/ship/doctor", {"ok": True, "via": "browser", "checks": [{"name": "Python runs in this browser", "ok": True}]})
    assert ready(a) is True  # the lobby's READY light for a team that codes in the browser
    world.post(world.team(b), "/api/ship/doctor", {"ok": False, "checks": [{"name": "git", "ok": False}]})  # a laptop's own check failed
    world.post(world.team(b), "/api/ship/doctor", {"ok": True, "via": "browser"})  # an open browser tab must not hide that
    assert ready(b) is False
    world.post(world.team(a), "/api/ship/doctor", {"ok": False, "checks": [{"name": "clock", "ok": False}]})  # and a laptop's word replaces a browser's
    assert ready(a) is False


def test_moderators_see_which_teams_code_in_the_browser(world):
    world.start()
    browser, laptop = crew(world)[:2]
    open_ws(world, browser)
    roster = {r["id"]: r["client"] for r in world.get(world.staff("mod1"), "/api/mod/overview").json()["roster"]}
    assert roster[browser] == "browser" and roster[laptop] == "laptop"


def test_the_kit_for_the_in_browser_runner_is_the_same_for_everyone_and_cacheable(world):
    team = crew(world)[0]
    assert world.get(world.team(team), "/api/workspace/kit").status_code == 409  # nothing is released before the round starts
    world.start()
    reply = world.get(world.team(team), "/api/workspace/kit")
    kit = reply.json()
    assert kit["round"] == 1 and kit["editable"] == world.pack.editable
    assert "pytest.ini" in kit["files"] and "tests/conftest.py" in kit["files"] and "orbitmart/__init__.py" in kit["files"]
    assert not any(name in kit["files"] for name in world.pack.editable)  # the code under test is the team's, not part of the kit
    assert all(name.startswith("tests/") or name in ("pytest.ini", "orbitmart/__init__.py") for name in kit["files"])
    assert not any("hidden" in name for name in kit["files"])  # hidden tests never leave the scorer
    assert world.get(world.team(crew(world)[1]), "/api/workspace/kit").json() == kit
    cached = world.client.get("/api/workspace/kit", headers={**world.team(team), "If-None-Match": reply.headers["etag"]})
    assert cached.status_code == 304
    assert world.get(world.team(team), "/api/workspace/kit?round=1").json() == kit
    wrong_round = world.get(world.team(team), "/api/workspace/kit?round=2")
    assert wrong_round.status_code == 409 and wrong_round.headers["cache-control"] == "no-store"


# ----------------------------------------------------------------------------- the same patch, the same bytes, as the ship client
def test_the_server_applies_every_pack_patch_exactly_as_the_ship_client_does(tmp_path):
    pack = Pack(PACK)
    for number in pack.rounds():
        archive = zipfile.ZipFile(io.BytesIO(pack.release_zip(number)))
        release = {name: archive.read(name) for name in pack.editable}
        diffs = [(entry["id"], (PACK / entry["patch"]).read_text(encoding="utf-8")) for entry in pack.menu(number) + pack.herrings(number)]
        work = tmp_path / ("ship-R%d" % number)
        work.mkdir()
        archive.extractall(work)  # what `ship start` does, then commits byte for byte
        shiplib.git(["init", "-q"], work, check=True)
        shiplib.git(["config", "user.name", "t"], work)
        shiplib.git(["config", "user.email", "t@example.invalid"], work)
        shiplib.git(["add", "-A"], work, check=True)
        shiplib.git(["commit", "-q", "-m", "release"], work, check=True)
        expected = [(key, *shiplib.apply_patch(work, diff, pack.editable)) for key, diff in diffs]
        changed, results = patching.apply_diffs(release, release, diffs, pack.editable)
        assert [tuple(r) for r in results] == expected, "round %d: a patch got a different verdict on the server" % number
        assert {**release, **changed} == {name: (work / name).read_bytes() for name in pack.editable}, "round %d: different bytes" % number


def test_the_applier_refuses_what_is_not_a_plain_edit_of_an_editable_file():
    editable = ["orbitmart/billing.py"]
    assert patching.check_patch_shape("--- a/x\n+++ b/orbitmart/other.py\n", editable) == "orbitmart/other.py is not an editable file"
    assert patching.check_patch_shape("new file mode 100644\n--- /dev/null\n+++ b/orbitmart/billing.py\n", editable).startswith("not a plain text edit")
    assert patching.check_patch_shape("--- a/x\n+++ b/../evil.py\n", editable).startswith("unsafe path")
    assert patching.check_patch_shape("nothing here", editable) == "no file header"


# ----------------------------------------------------------------------------- the codes work: edit in the browser, score in the real sandbox
def test_a_team_fixes_the_bugs_in_its_workspace_and_the_real_sandbox_scores_the_code(tmp_path, monkeypatch):
    monkeypatch.setenv("AMONGUS_RUNS", "1")
    monkeypatch.setenv("AMONGUS_RUNNER", "local")
    app = create_app(data_dir=tmp_path / "data", pack_dir=PACK, demo=False, inline_scoring=True, start_loops=False)
    game, pack, client = app.state.game, Pack(PACK), TestClient(app)
    for n in range(1, 13):
        game.add_team("T%02d" % n, "Team %d" % n, tier=["beginner", "intermediate", "advanced"][n % 3], pin="%04d" % (3000 + n))
    game.assign_roles(seed="ws", zones=1)
    game.open_reveal()
    game.start_round(1)
    team = next(r["id"] for r in game.db.query("SELECT id FROM teams WHERE role = 'crewmate' ORDER BY id"))
    who = {"Authorization": "Bearer " + client.post("/api/login", json={"code": team, "pin": "%04d" % (3000 + int(team[1:]))}).json()["token"]}
    workspace = client.post("/api/workspace/open", headers=who).json()
    files = {f["path"]: f for f in workspace["files"]}
    release = {name: f["content"].encode("utf-8") for name, f in files.items()}
    fixes = [(bug["id"], (PACK / bug["fix"]).read_text(encoding="utf-8")) for bug in pack.organic(1)]
    changed, results = patching.apply_diffs(release, release, fixes, pack.editable)
    assert all(status == "applied" for _key, status, _detail in results), results
    for name, data in changed.items():
        reply = client.put("/api/workspace/file", headers=who, json={"path": name, "content": data.decode("utf-8"), "base_version": files[name]["version"]})
        assert reply.status_code == 200, reply.text
    sent = client.post("/api/workspace/submit", headers=who)
    assert sent.status_code == 200, sent.text
    done = client.get("/api/workspace", headers=who).json()["submission"]
    assert done["status"] == "scored" and done["summary"]["visible_green"] and done["summary"]["lint_clean"]
    result = game.db.one("SELECT result FROM submissions WHERE id = ?", (sent.json()["id"],))["result"]
    passed = set(json.loads(result)["passed"])
    for bug in pack.organic(1):
        assert all(test in passed for test in bug["detect"]), "bug %s is still open after its fix" % bug["id"]
    organic = game.db.scalar("SELECT COALESCE(SUM(points), 0) FROM scores WHERE team_id = ? AND category = 'organic'", (team,), default=0)
    assert organic > 0  # the same points a laptop team earns for the same fixes
    game.pool.shutdown(wait=False, cancel_futures=True)


def test_a_recovered_browser_save_checks_workspace_identity_and_original_file_timestamp(world):
    world.start()
    team = world.team("T01")
    view = world.client.post("/api/workspace/open", json={"language": "python"}, headers=team).json()
    file = view["files"][0]
    draft = {"round": view["round"], "language": "python", "path": file["path"], "content": file["content"] + "\n# draft\n",
             "opened_at": view["opened_at"], "base_version": file["version"], "base_updated_at": file["updated_at"]}
    route = "/api/workspace/file"
    replaced = world.client.put(route, headers=team, json={**draft, "opened_at": view["opened_at"] - 1})
    assert replaced.status_code == 409 and not replaced.json().get("current")

    # A rollback can reuse the same version number for a different edit.
    world.game.db.execute("UPDATE workspace_files SET updated_at = updated_at + 1 WHERE team_id = ? AND path = ?", ("T01", file["path"]))
    stale = world.client.put(route, headers=team, json=draft)
    assert stale.status_code == 409
    assert stale.json()["current"]["version"] == file["version"]
    assert stale.json()["current"]["content"] == file["content"]
    assert stale.json()["current"]["updated_at"] == file["updated_at"] + 1

    world.clock.t += 2
    current = world.client.put(route, headers=team, json={**draft, "base_updated_at": file["updated_at"] + 1})
    assert current.status_code == 200
    # If the same draft was already sent, expose the stored timestamp to future edits.
    duplicate = {**draft, "base_updated_at": current.json()["saved_at"], "base_version": current.json()["version"]}
    world.clock.t += 2
    response = world.client.put(route, headers=team, json=duplicate)
    assert response.json()["unchanged"] and response.json()["updated_at"] == current.json()["saved_at"]


def test_a_stale_save_says_a_patch_lies_between_even_after_a_teammate_saved_on_top(world):
    world.start()
    zone = world.game.team(an_impostor(world))["zone"]
    team = next(t for t in crew(world) if world.game.team(t)["zone"] == zone)
    assert world.post(world.team(team), "/api/workspace/open").status_code == 200

    def billing():
        return next(f for f in world.get(world.team(team), "/api/workspace").json()["files"] if f["path"] == BILLING)

    def save(content, base):
        world.clock.t += 2
        return world.client.put("/api/workspace/file", headers=world.team(team), json={"path": BILLING, "content": content,
                                "base_version": base["version"], "base_updated_at": base["updated_at"]})

    old = billing()
    assert save(old["content"] + "# mine\n", old).status_code == 200
    mine = billing()
    assert save(mine["content"] + "# teammate\n", mine).status_code == 200
    assert save("x", mine).json()["current"]["origin"] == "edit"
    sabotage(world)
    world.game.ws_tick()
    patched = billing()
    assert patched["origin"] == "patch"
    assert save(patched["content"] + "# on top\n", patched).status_code == 200
    assert save("x", mine).json()["current"]["origin"] == "patch"
