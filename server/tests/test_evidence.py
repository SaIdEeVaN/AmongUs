"""The evidence board holds only what the team was already shown, and never who sent a patch."""


def test_a_crew_sees_the_patch_that_reached_it_without_its_sender_and_its_own_vote(world):
    imp = world.with_role("impostor")[0]
    crew, other = world.with_role("crewmate")[:2]
    world.start()
    assert world.post(world.team(imp), "/api/role/sabotage", {"patch": "S1-01"}).status_code == 200
    world.at(241)
    patch = world.get(world.team(crew), "/api/ship/pending").json()["patches"][0]
    empty = world.get(world.team(crew), "/api/evidence").json()
    assert empty["patches"] == []  # released, but not yet in this team's code
    world.post(world.team(crew), "/api/ship/applied", {"event": patch["id"], "status": "applied"})
    world.at(1660)
    world.post(world.team(crew), "/api/vote", {"target": imp})
    reply = world.get(world.team(crew), "/api/evidence")
    body = reply.json()
    assert body["patches"] == [{"round": 1, "window": 1, "when": "between minute 0 and minute 4", "modules": ["billing"], "merged": True}]
    assert [v["target"] for v in body["votes"]] == [imp]
    assert "US tax" not in reply.text and "S1-01" not in reply.text
    assert world.get(world.team(other), "/api/evidence").json()["votes"] == []


def test_a_clue_approved_early_is_not_shown_before_the_hard_stop(world):
    crew = world.with_role("crewmate")[0]
    world.start()
    world.at(1210)
    zone = world.game.team(crew)["zone"]
    world.game.db.execute("UPDATE clues SET status = 'approved' WHERE round_no = 1 AND zone = ?", (zone,))
    assert world.get(world.team(crew), "/api/evidence").json()["clues"] == []
    world.at(1320)
    assert [c["round"] for c in world.get(world.team(crew), "/api/evidence").json()["clues"]] == [1]


def test_an_impostors_board_looks_like_a_crews_in_the_same_zone(world):
    imp = world.with_role("impostor")[0]
    zone = world.game.team(imp)["zone"]
    crew = next(t for t in world.with_role("crewmate") if world.game.team(t)["zone"] == zone)
    world.start()
    assert world.post(world.team(imp), "/api/role/sabotage", {"patch": "S1-01"}).status_code == 200
    world.at(241)
    patch = world.get(world.team(crew), "/api/ship/pending").json()["patches"][0]
    world.post(world.team(crew), "/api/ship/applied", {"event": patch["id"], "status": "applied"})
    boards = [world.get(world.team(t), "/api/evidence").json()["patches"] for t in (imp, crew)]
    assert boards[0] == boards[1] != []
