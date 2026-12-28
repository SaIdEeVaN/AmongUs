"""The after-game report: shut until the finale, then a faithful account of one team's event."""


def play_a_round(world):
    imp = world.with_role("impostor")[0]
    crew = world.with_role("crewmate")[:2]
    world.start()
    assert world.post(world.team(imp), "/api/role/sabotage", {"patch": "S1-01"}).status_code == 200
    world.at(1660)
    assert world.post(world.team(crew[0]), "/api/vote", {"target": imp}).status_code == 200
    assert world.post(world.team(crew[1]), "/api/vote", {"target": crew[0]}).status_code == 200
    world.at(1800)
    return imp, crew


def report(world, team):
    reply = world.get(world.team(team), "/api/report")
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_it_stays_shut_until_the_finale(world):
    imp, crew = play_a_round(world)
    reply = world.get(world.team(crew[0]), "/api/report")
    assert reply.status_code == 409 and "finale" in reply.json()["error"]
    assert imp not in reply.text
    assert world.get(world.staff("admin"), "/api/report").status_code in (401, 403)


def test_after_the_finale_it_says_what_happened_and_agrees_with_the_board(world):
    imp, crew = play_a_round(world)
    world.game.db.execute("UPDATE event SET status = 'finished' WHERE id = 1")
    assert world.post(world.staff("mc"), "/api/admin/finale").status_code == 200
    assert world.get(world.team(crew[0]), "/api/report").status_code == 409  # not before the projector's results
    world.clock.t += 60
    mine = report(world, crew[0])
    first = mine["rounds"][0]
    assert [h["by"] for h in first["hit_by"]] == [imp] and first["hit_by"][0]["repaired"] is False
    assert first["voted"] == {"id": imp, "name": world.game.team(imp)["name"], "was_impostor": True}
    assert [v["id"] for v in first["votes_against"]] == [crew[1]]
    assert mine["total"] == world.game.total(crew[0]) == round(sum(r["points"] for r in mine["rounds"]), 2)
    assert round(sum(line["points"] for line in first["lines"]), 2) == first["points"]
    theirs = report(world, imp)
    assert theirs["team"]["role"] == "impostor" and theirs["rounds"][0]["hit_by"] == []
    assert [s["repaired_by"] for s in theirs["rounds"][0]["sent"]] == [0]
    assert report(world, crew[1])["rounds"][0]["sent"] == []
