"""The hosted demo: lite mode runs no code, refuses client uploads, and still plays a whole event."""
import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient

from conftest import PACK, ROOT, make_zip

sys.path.insert(0, str(ROOT))

from amongus.demo import seed_demo  # noqa: E402
from amongus.engine import GameError  # noqa: E402
from amongus.main import create_app  # noqa: E402
from sim.lite import LiteEvent  # noqa: E402


def lite_app(tmp_path, teams=24):
    app = create_app(data_dir=tmp_path, pack_dir=PACK, demo=True, lite=True, start_loops=False)
    seed_demo(app.state.game, teams, "demo")
    return app, app.state.game


def login(client, team):
    token = client.post("/api/login", json={"code": team, "pin": "%04d" % (1000 + int(team[1:]))}).json()["token"]
    return {"Authorization": "Bearer " + token}


def test_lite_mode_switches_client_uploads_off_even_if_asked_to_leave_them_on(tmp_path, monkeypatch):
    monkeypatch.setenv("AMONGUS_UPLOADS", "1")
    _app, game = lite_app(tmp_path)
    assert game.allow_uploads is False and game.runner_name == "lite"


def test_a_public_client_cannot_upload_or_send_a_wildcard(tmp_path):
    app, game = lite_app(tmp_path)
    client = TestClient(app)
    game.start_round(1)
    crew = game.db.query("SELECT id FROM teams WHERE role = 'crewmate' LIMIT 1")[0]["id"]
    impostor = game.db.query("SELECT id FROM teams WHERE role = 'impostor' LIMIT 1")[0]["id"]
    forged = make_zip(passed=game.pack.round(1)["hidden_suite"])  # a forged "everything passes" verdict
    refused = client.post("/api/ship/submit", headers=login(client, crew), content=forged)
    assert refused.status_code == 403 and "switched off" in refused.json()["error"]
    assert client.post("/api/ship/reactor-check", headers=login(client, crew), content=forged).status_code == 403
    diff = "diff --git a/orbitmart/billing.py b/orbitmart/billing.py\n--- a/orbitmart/billing.py\n+++ b/orbitmart/billing.py\n@@ -1 +1 @@\n-a\n+b\n"
    assert client.post("/api/role/wildcard", headers=login(client, impostor), json={"diff": diff}).status_code == 403
    assert game.db.scalar("SELECT COUNT(*) FROM submissions", default=0) == 0


def test_the_in_process_demo_bots_may_still_submit(tmp_path):
    _app, game = lite_app(tmp_path)
    game.start_round(1)
    crew = game.db.query("SELECT id FROM teams WHERE role = 'crewmate' LIMIT 1")[0]["id"]
    assert game.ship_submit(crew, make_zip(), "final", trusted=True)["status"] in ("queued", "scored")
    with pytest.raises(GameError):
        game.ship_submit(crew, make_zip(), "final")


def test_the_projector_and_login_hint_work_on_a_demo_server(tmp_path):
    app, _game = lite_app(tmp_path)
    client = TestClient(app)
    assert client.get("/api/health").json()["demo"] is True
    assert client.get("/api/projector").status_code == 200


def test_a_whole_lite_event_plays_to_the_finale_and_awards_prizes(tmp_path, capsys):
    app, game = lite_app(tmp_path, teams=24)
    game.db.execute("UPDATE event SET time_scale = 600 WHERE id = 1")  # a round in three seconds (set_scale caps at 120 for real events)
    event = LiteEvent(game, loop=False, tick=0.05)
    worker = threading.Thread(target=event.run, daemon=True)
    worker.start()
    deadline = time.time() + 120
    while time.time() < deadline and not (game.event()["status"] == "finished" and game.event()["finale_at"]):
        time.sleep(0.25)
    event.stop = True
    worker.join(timeout=5)
    assert game.event()["status"] == "finished" and game.event()["finale_at"]
    assert [r["finalized"] for r in game.db.query("SELECT finalized FROM rounds ORDER BY round_no")] == [1, 1, 1, 1, 1]
    assert capsys.readouterr().out.count("lite demo:") == 0  # no swallowed exceptions
    results = game.results()
    assert results["final"] and [p["amount"] for p in results["prizes"]] == [5000, 3000, 2000] and all(p["team"] for p in results["prizes"])
    # A round lasts three seconds here, so the 60-round-second grace after the hard stop is about 0.1 s of real time:
    # a bot that gets scheduled late hands in a 'late' submission (it waits for a judge) instead of a scored one.
    # The count must therefore not depend on timing: most are scored, and nearly every bot-round produced a submission.
    scored = game.db.scalar("SELECT COUNT(*) FROM submissions WHERE status = 'scored'", default=0)
    late = game.db.scalar("SELECT COUNT(*) FROM submissions WHERE status = 'late'", default=0)
    assert scored >= 24 * 2 and scored + late >= 24 * 3
    assert game.db.scalar("SELECT COUNT(*) FROM ejections WHERE status = 'confirmed'", default=0) >= 3
    assert {"sabotage", "organic", "sabotage_fix"} <= {r["category"] for r in game.db.query("SELECT DISTINCT category FROM scores")}


def test_the_demo_runs_in_real_time_unless_asked_otherwise(monkeypatch):
    """A 30 minute round must take 30 minutes. Speeding the demo up is always an explicit --scale."""
    from amongus import __main__ as cli
    seen = {}
    monkeypatch.setattr(cli, "demo", lambda args: seen.update(scale=args.scale, lite=args.lite))
    cli.main(["demo", "--lite"])
    assert seen == {"scale": 1.0, "lite": True}
    cli.main(["demo", "--lite", "--scale", "20"])
    assert seen["scale"] == 20.0
