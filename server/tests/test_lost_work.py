"""A team's real work is what gets scored: not an old copy, not nothing because of one bad file, and not lost to an outage."""
import http.client
import io
import sys
import zipfile
from pathlib import Path

import pytest

from amongus import config, sandbox
from conftest import ROOT, make_zip
from test_workspace import BILLING, crew, file_of, open_ws, save

sys.path.insert(0, str(ROOT / "ship"))
import ship as shiplib  # noqa: E402


# ------------------------------------------------------------------ the Python scorer
def upload(pack, **changes):
    """Round 1's release with shipping.py repaired, then one file changed."""
    release = zipfile.ZipFile(io.BytesIO(pack.release_zip(1)))
    files = {name: release.read(name).decode() for name in pack.editable}
    files["orbitmart/shipping.py"] = (Path(ROOT) / "challenge" / "orbitmart" / "shipping.py").read_text(encoding="utf-8")
    for module, extra in changes.items():
        files["orbitmart/%s.py" % module] += extra
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return out.getvalue()


@pytest.fixture(scope="module")
def score():
    from amongus.pack import Pack
    pack = Pack(Path(ROOT) / "pack")
    scorer = sandbox.make_scorer(pack, sandbox.LocalRunner(), runs=1)
    return lambda **changes: set(scorer(1, upload(pack, **changes))["passed"]) if changes != {"release": True} else set(scorer(1, None)["passed"])


def test_a_syntax_error_costs_only_the_tests_that_need_that_file(score):
    whole, untouched, broken = score(), score(release=True), score(shipping="\ndef broken(:\n")
    assert untouched, "round 1's release has a syntax error, and the other modules still count"
    assert untouched <= whole and broken and broken < whole


def test_an_endless_loop_costs_only_the_tests_that_reach_it(score):
    looped = score(shipping="\ndef _spin(*args, **kwargs):\n    while True:\n        pass\n\n\nvalid_zip = _spin\n")
    assert looped and looped < score()


def test_a_run_that_dies_is_retried_file_by_file(tmp_path):
    ids = ["hidden/test_a.py::test_one", "hidden/test_b.py::test_two"]

    class Dies:
        def run(self, tree, targets, timeout=None):
            files = [t for t in targets if t.endswith(".py")]
            return {"hidden/test_b.py::test_two": True} if files == ["hidden/test_b.py"] else {}

    assert sandbox.run_suite(Dies(), tmp_path, ids) == {"hidden/test_b.py::test_two": True}


# ------------------------------------------------------------------ which upload counts
def final_at_the_hard_stop(world):
    world.at(config.HARD_STOP + config.WEB_FINAL_DELAY + 1)
    world.game.ws_tick()


def latest(world, team):
    return world.game.db.one("SELECT * FROM submissions WHERE team_id = ? ORDER BY id DESC LIMIT 1", (team,))


def test_a_browser_copy_nobody_typed_in_does_not_replace_a_laptops_upload(world):
    world.start()
    team = crew(world)[0]
    open_ws(world, team)
    real = world.client.post("/api/ship/submit", headers=world.team(team), content=make_zip()).json()["id"]
    final_at_the_hard_stop(world)
    assert latest(world, team)["id"] == real


def test_a_forgotten_watch_does_not_replace_the_browsers_work(world):
    world.start()
    team = crew(world)[0]
    item = file_of(open_ws(world, team), BILLING)
    assert save(world, team, BILLING, item["content"] + "# ours\n", 1).status_code == 200
    final_at_the_hard_stop(world)
    mine = latest(world, team)["id"]
    reply = world.client.post("/api/ship/submit?kind=final", headers=world.team(team), content=make_zip())
    assert reply.status_code == 200 and reply.json()["id"] == 0 and latest(world, team)["id"] == mine


@pytest.mark.parametrize("second", [config.HARD_STOP + config.SUBMIT_GRACE + 200, config.ROUND_SECONDS + 5])
def test_an_outage_over_the_hard_stop_still_uploads_the_browser_on_time(world, second):
    world.start()
    team = crew(world)[0]
    item = file_of(open_ws(world, team), BILLING)
    assert save(world, team, BILLING, item["content"] + "# ours\n", 1).status_code == 200
    world.at(second)  # nothing ticked in between
    world.game.tick()
    world.game.ws_tick()
    row = latest(world, team)
    assert row["kind"] == "final" and row["late"] == 0 and row["round_no"] == 1


def test_one_broken_workspace_does_not_cost_the_next_team_its_upload(world, monkeypatch):
    world.start()
    first, second = sorted(crew(world)[:2])
    open_ws(world, first)
    open_ws(world, second)
    real = world.game.ws_zip
    monkeypatch.setattr(world.game, "ws_zip", lambda team, number: 1 / 0 if team == first else real(team, number))
    final_at_the_hard_stop(world)
    assert latest(world, first) is None and latest(world, second)["kind"] == "final"


def test_restoring_a_snapshot_scores_what_was_waiting_in_it(world):
    world.start()
    team = crew(world)[0]
    world.client.post("/api/ship/submit", headers=world.team(team), content=make_zip())
    world.game.db.execute("UPDATE submissions SET status = 'running'")
    world.game.snapshot("mid")
    world.game.restore_snapshot("mid")
    assert latest(world, team)["status"] == "scored"


def test_a_team_cannot_flood_the_scorer_but_its_final_upload_is_taken(world, monkeypatch):
    monkeypatch.setattr(world.game, "enqueue_scoring", lambda submission_id: None)  # a busy scorer
    world.start()
    team = crew(world)[0]
    send = lambda n, kind: world.client.post("/api/ship/submit?kind=" + kind, headers=world.team(team), content=make_zip(passed=[str(n)])).status_code
    assert [send(n, "manual") for n in range(config.UPLOADS_WAITING + 1)] == [200] * config.UPLOADS_WAITING + [429]
    assert send(99, "final") == 200


@pytest.mark.parametrize("code, flagged", [("run = eval\nrun('1')\n", True), ("x = __builtins__\n", True), ("def f(input):\n    return input\n", False)])
def test_the_tamper_scan_sees_through_a_second_name(code, flagged):
    assert bool(sandbox._signals(code)) is flagged


def test_a_damaged_backup_is_refused(tmp_path, world):
    from amongus.recovery import RecoveryError, recover_event, write_backup
    good = tmp_path / "good.sqlite"
    write_backup(world.game, good)
    data = bytearray(good.read_bytes())
    for page in range(8 * 4096, len(data) - 4096, 4096):
        data[page:page + 64] = b"\xff" * 64
    bad = tmp_path / "bad.sqlite"
    bad.write_bytes(bytes(data))
    secrets = tmp_path / "secrets.json"
    secrets.write_text('{"hmac_key": "%s", "staff": {"a": "b"}}' % world.game.hmac_key)
    recover_event(good, tmp_path / "fine", secrets, world.pack, now=world.game.now)
    with pytest.raises(RecoveryError, match="damaged"):
        recover_event(bad, tmp_path / "new", secrets, world.pack, now=world.game.now)


# ------------------------------------------------------------------ the laptop client
@pytest.fixture
def laptop(tmp_path, monkeypatch):
    client = shiplib.Ship(tmp_path / "home")
    client.config = {"server": "http://game.invalid", "team": "T01", "token": "t"}
    client.state = {"status": "running", "round": 1, "run": "100.0"}
    client.status = lambda: client.state
    client.event = lambda *args, **kw: None
    client.call = lambda *args, **kw: (200, make_zip())
    return client


def test_a_round_started_again_gets_a_fresh_folder_and_keeps_the_old_one(laptop, tmp_path):
    folder, _number, fresh = laptop.start(tmp_path / "work")
    (folder / "mine.txt").write_text("dry run")
    assert fresh and laptop.start()[2] is False  # the same run, and the folder given once is remembered
    laptop.state["run"] = "200.0"
    again, _number, fresh = laptop.start()
    assert again == folder and fresh and not (again / "mine.txt").exists()
    assert [p for p in folder.parent.glob("R1-old-*") if (p / "mine.txt").exists()]


def test_a_reply_cut_short_is_an_error_ship_can_retry(tmp_path, monkeypatch):
    client = shiplib.Ship(tmp_path)
    client.config = {"server": "http://game.invalid", "team": "T01", "token": "t"}

    def cut(*args, **kwargs):
        raise http.client.IncompleteRead(b"{")

    monkeypatch.setattr(shiplib.urllib.request, "urlopen", cut)
    with pytest.raises(shiplib.ShipError):
        client.call("GET", "/api/ship/status")
