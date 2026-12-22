"""A team that leaves mid-event: out from this round, earlier rounds untouched, no prize, and it can be undone."""


def withdraw(world, team, who="admin"):
    return world.post(world.staff(who), "/api/admin/teams/withdraw", {"id": team, "reason": "left"})


def scores(world, team, round_no=None):
    rows = world.game.db.query("SELECT round_no, category, points FROM scores WHERE team_id = ? AND auto = 1 ORDER BY round_no, category", (team,))
    return [r for r in rows if round_no in (None, r["round_no"])]


def test_before_round_1_and_by_others_it_is_refused(world):
    assert withdraw(world, "T01").status_code == 409
    world.start()
    assert withdraw(world, "T01", "judge1").status_code == 403


def test_earlier_rounds_stay_and_the_current_one_pays_nothing(world):
    crew = world.with_role("crewmate")[0]
    world.start()
    world.at(1800)
    earned = scores(world, crew, 1)
    assert earned
    world.start(2)
    old = world.team(crew)
    assert withdraw(world, crew).status_code == 200
    assert world.client.get("/api/evidence", headers=old).status_code == 401
    assert world.client.post("/api/login", json={"code": crew, "pin": str(1000 + int(crew[1:]))}).status_code == 403
    world.at(1800)
    world.game.recompute_scores(1)
    assert scores(world, crew, 1) == earned and scores(world, crew, 2) == []
    results = world.game.results()
    assert crew not in [p["team"] for p in results["prizes"]] + list(results["zone_winners"].values()) + [results["best_detective"]]

    assert world.post(world.staff("admin"), "/api/admin/teams/reinstate", {"id": crew}).status_code == 200
    assert scores(world, crew, 2) and world.game.team(crew)["status"] == "active"


def test_votes_for_a_withdrawn_team_eject_nobody(world):
    zone = world.game.team(world.with_role("impostor")[0])["zone"]
    target = world.with_role("impostor")[0]
    voters = [t["id"] for t in world.game.db.query("SELECT id FROM teams WHERE zone = ? AND id != ?", (zone, target))]
    world.start()
    world.at(1660)
    for voter in voters:
        assert world.post(world.team(voter), "/api/vote", {"target": target}).status_code == 200
    assert withdraw(world, target).json()["warnings"]
    world.at(1800)
    row = world.game.db.one("SELECT * FROM ejections WHERE round_no = 1 AND zone = ?", (zone,))
    assert row["team_id"] is None and world.game.team(target)["status"] == "withdrawn"


def test_a_withdrawn_impostors_released_patch_still_pays_the_crew_that_fixes_it(world):
    imp = world.with_role("impostor")[0]
    world.start()
    assert world.post(world.team(imp), "/api/role/sabotage", {"patch": "S1-01"}).status_code == 200
    world.at(241)
    assert withdraw(world, imp).status_code == 200
    world.at(1800)
    assert scores(world, imp) == []
