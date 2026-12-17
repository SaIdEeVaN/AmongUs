"""The real pipeline, nothing faked except the clock: a live server in a thread, the real pack, the real
pytest sandbox, and the `ship` CLI playing a team (start, apply signed patches with git, test, submit)."""
import json
import socket
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import uvicorn

from conftest import PACK, ROOT

sys.path.insert(0, str(ROOT / "ship"))
import ship as shiplib  # noqa: E402

from amongus import config  # noqa: E402
from amongus.main import create_app  # noqa: E402
from amongus.pack import Pack  # noqa: E402


@pytest.fixture
def live(tmp_path, monkeypatch):
    monkeypatch.setenv("AMONGUS_RUNS", "1")
    monkeypatch.setenv("AMONGUS_RUNNER", "local")
    app = create_app(data_dir=tmp_path / "data", pack_dir=PACK, demo=False, start_loops=False)
    game = app.state.game
    for n in range(1, 13):
        game.add_team("T%02d" % n, "Team %d" % n, tier=["beginner", "intermediate", "advanced"][n % 3], pin="%04d" % (2000 + n))
    game.assign_roles(seed="e2e", zones=1)
    game.open_reveal()
    game.start_round(1)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)

    class Live:
        pass

    live = Live()
    live.url, live.game, live.pack, live.tmp = "http://127.0.0.1:%d" % port, game, Pack(PACK), tmp_path
    live.client = lambda team: _client(live, team)
    yield live
    server.should_exit = True
    thread.join(timeout=5)
    game.pool.shutdown(wait=False, cancel_futures=True)


def _client(live, team_id):
    client = shiplib.Ship(live.tmp / ("home-" + team_id))
    client.login(live.url, team_id, "%04d" % (2000 + int(team_id[1:])))
    client.config["root"] = str(live.tmp / ("work-" + team_id))
    client.refresh()
    return client


def fix_everything(live, workdir):
    for bug in live.pack.organic(1):
        diff = (PACK / bug["fix"]).read_text()
        status, detail = shiplib.apply_patch(workdir, diff, live.pack.editable)
        assert status == "applied", (bug["id"], detail)


def roles(live):
    rows = live.game.db.query("SELECT id, role FROM teams ORDER BY id")
    return [r["id"] for r in rows if r["role"] == "impostor"], [r["id"] for r in rows if r["role"] == "crewmate"]


def test_a_team_plays_a_round_with_ship_against_the_real_sandbox(live):
    impostors, crew = roles(live)
    team = live.client(crew[0])
    workdir, number, fresh = team.start()
    assert fresh and number == 1 and (workdir / "orbitmart" / "billing.py").exists()
    assert shiplib.git(["log", "--oneline"], workdir).stdout.decode().count("release") == 1

    # the release starts broken: the visible tests are red, the syntax bugs break imports
    assert team.run_tests(workdir, report=False)["failed"] > 0
    fix_everything(live, workdir)
    green = team.run_tests(workdir)
    assert green["failed"] == 0 and green["modules"]["billing"]["failed"] == 0

    # an Impostor drops a sabotage; the crew laptop applies it with git apply --3way on an EDITED tree
    imp = live.client(impostors[0])
    queued = imp.ok("POST", "/api/role/sabotage", body={"patch": "S1-01"})
    assert queued["window"] == 1
    live.game.skip_to(250)
    results = team.watch_once(workdir)
    assert results == [("S1-01", "applied", "")]
    assert "Decimal(\"0.08\")" in (workdir / "orbitmart" / "billing.py").read_text()
    broken = team.run_tests(workdir)
    assert broken["failed"] >= 1 and broken["modules"]["billing"]["failed"] >= 1  # the dip Ship Scan shows

    # submit: scored in the real sandbox; the sabotage's hidden detector is red, every organic bug is green
    sent = team.submit(workdir, "manual")
    info = team.wait_for_score(sent["id"])
    assert info and info["status"] == "scored"
    detect = live.pack.menu(1)[0]["detect"][0]
    row = live.game.db.one("SELECT result FROM submissions WHERE id = ?", (sent["id"],))
    result = json.loads(row["result"])
    assert detect in result["failed"]
    organic_points = sum(10 * b["severity"] for b in live.pack.organic(1))
    # every bug fixed, but the sabotage turned a visible test red: no "all green" bonus yet
    assert live.game.total(crew[0]) == organic_points + config.LINT_CLEAN_POINTS + config.CREW_SURVIVE_POINTS

    # fix the sabotage with its revert, resubmit, and the fix is worth +15 (+5 as a first fixer)
    revert = (PACK / live.pack.menu(1)[0]["revert"]).read_text()
    assert shiplib.apply_patch(workdir, revert, live.pack.editable)[0] == "applied"
    time.sleep(0.05)
    again = team.submit(workdir, "manual")
    team.wait_for_score(again["id"])
    categories = {r["category"] for r in live.game.db.query("SELECT category FROM scores WHERE team_id = ?", (crew[0],))}
    assert {"sabotage_fix", "sabotage_fix_first", "visible_green", "lint_clean"} <= categories


def test_a_patch_that_collides_with_the_teams_own_edit_is_a_conflict_that_changes_nothing(live):
    impostors, crew = roles(live)
    team = live.client(crew[0])
    workdir, _n, _f = team.start()
    billing = workdir / "orbitmart" / "billing.py"
    billing.write_text(billing.read_text().replace('"US": Decimal("0.07")', '"US": Decimal("0.09")'))  # the very line S1-01 changes
    mine = billing.read_bytes()
    live.client(impostors[0]).ok("POST", "/api/role/sabotage", body={"patch": "S1-01"})
    live.game.skip_to(250)
    assert team.watch_once(workdir)[0][:2] == ("S1-01", "conflict")
    assert billing.read_bytes() == mine  # exactly as the team left it, no conflict markers
    assert "<<<<<<<" not in billing.read_text() and list((workdir / ".ship" / "conflicts").glob("*.patch"))
    # the zone moderator sees it in the conflict list, so a volunteer can apply it by hand
    password = json.loads((live.tmp / "data" / "secrets.json").read_text())["staff"]["mod1"]
    staff = shiplib.Ship(live.tmp / "mod-home")
    staff.config = {"server": live.url}
    status, data = staff.call("POST", "/api/staff/login", {"username": "mod1", "password": password})
    assert status == 200
    staff.config["token"] = data["token"]
    conflicts = staff.ok("GET", "/api/mod/overview")["conflicts"]
    assert conflicts and conflicts[0]["team"] == crew[0] and conflicts[0]["status"] == "conflict"


def test_ship_refuses_tampered_patches_and_unsafe_diffs():
    config = {"allowlist": {"S1": "a" * 64}, "hmac_key": "k"}
    good = "diff --git a/orbitmart/billing.py b/orbitmart/billing.py\n--- a/orbitmart/billing.py\n+++ b/orbitmart/billing.py\n@@ -1 +1 @@\n-x\n+y\n"
    import hashlib
    sha = hashlib.sha256(good.encode()).hexdigest()
    assert shiplib.verify_patch({"id": 1, "diff": good, "sha256": "0" * 64}, config) == "hash mismatch"
    assert "neither" in shiplib.verify_patch({"id": 1, "diff": good, "sha256": sha, "signature": "bad", "zone": 1, "round": 1}, config)
    assert shiplib.verify_patch({"id": 1, "diff": good, "sha256": sha}, {"allowlist": {"x": sha}, "hmac_key": "k"}) is None
    editable = ["orbitmart/billing.py"]
    assert shiplib.check_patch_shape(good, editable) is None
    assert "not an editable" in shiplib.check_patch_shape(good.replace("billing", "other"), editable)
    assert "unsafe" in shiplib.check_patch_shape(good.replace("+++ b/orbitmart/billing.py", "+++ b/../evil.py"), editable)
    assert "plain text" in shiplib.check_patch_shape("rename from a\nrename to b\n" + good, editable)
    assert "plain text" in shiplib.check_patch_shape("new file mode 100644\n" + good, editable)


def test_clock_check_returns_offset_and_round_trip_of_fastest_sample(tmp_path, monkeypatch):
    client = shiplib.Ship(tmp_path)
    times = iter([10, 14, 20, 21, 30, 32])
    replies = iter([{"now": 15}, {"now": 21}, {"now": 35}])
    monkeypatch.setattr(shiplib, "time", SimpleNamespace(time=lambda: next(times)))
    monkeypatch.setattr(client, "ok", lambda *_: next(replies))

    assert client.sync_clock() == (0.5, 1)


def test_doctor_reports_each_check_and_flags_a_missing_server():
    report = shiplib.doctor(shiplib.Ship(Path("/tmp/ship-doctor-test")))
    names = {c["name"] for c in report["checks"]}
    assert {"python", "git", "pytest", "disk", "server", "no internet", "VS Code profile"} <= names
    assert report["ok"] is False  # not logged in
