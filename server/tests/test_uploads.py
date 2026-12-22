"""The upload history says what arrived, from where, and which one a round is scored on."""
from conftest import make_zip


def send(world, team, **verdict):
    reply = world.client.post("/api/ship/submit", headers=world.team(team), content=make_zip(**verdict))
    assert reply.status_code == 200, reply.text
    world.clock.t += 31


def test_the_latest_on_time_upload_counts(world):
    world.start()
    send(world, "T01")
    send(world, "T01", lint=False)
    rows = world.get(world.team("T01"), "/api/uploads").json()["rows"]
    assert [r["counts"] for r in rows] == [True, False]
    assert rows[0]["source"] == "laptop" and rows[0]["hidden_passed"] == 0
    assert world.get(world.team("T02"), "/api/uploads").json()["rows"] == []


def test_judges_look_up_any_team_and_nobody_else_can(world):
    world.start()
    send(world, "T01")
    assert len(world.get(world.staff("judge1"), "/api/admin/uploads/t01").json()["rows"]) == 1
    assert world.get(world.staff("judge1"), "/api/admin/uploads/T99").status_code == 404
    for who in (world.team("T02"), world.staff("mc"), world.staff("mod1")):
        assert world.get(who, "/api/admin/uploads/T01").status_code in (401, 403)


def test_an_upload_from_the_browser_workspace_says_so(world):
    world.start()
    assert world.post(world.team("T01"), "/api/workspace/open").status_code == 200
    assert world.post(world.team("T01"), "/api/workspace/submit").status_code == 200
    assert world.game.upload_history("T01")[0]["source"] == "browser"
