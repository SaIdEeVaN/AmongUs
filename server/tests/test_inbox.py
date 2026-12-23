"""A hint, a Detective answer and a ruling stay readable for the whole team, and only for that team."""


def test_the_team_reads_what_it_was_told_and_nobody_else_does(world):
    detective = world.with_role("detective")[0]
    other = world.with_role("crewmate")[0]
    world.start()
    hint = world.post(world.team(detective), "/api/tools/hint").json()
    world.game.use_detective(detective, "billing")
    world.game.raise_dispute(detective, "Our upload arrived before the stop.")
    rows = world.get(world.team(detective), "/api/inbox").json()["rows"]
    texts = " | ".join(r["text"] for r in rows)
    assert "Look in %s." % hint["module"] in texts and "billing" not in texts.replace("Look in billing.", "") and "Waiting for the judges." in texts
    world.game.rule_dispute(1, "Accepted.", "judge1")
    after = world.get(world.team(detective), "/api/inbox").json()["rows"]
    assert [r["text"] for r in after if r["kind"] == "dispute"] == ["Our upload arrived before the stop. Ruling: Accepted."]
    assert world.get(world.team(other), "/api/inbox").json()["rows"] == []


def test_a_moderators_note_is_not_shown_to_the_team(world):
    crew = world.with_role("crewmate")[0]
    world.start()
    world.game.raise_dispute(crew, "Suspect T09 is the Impostor helping them.", actor="mod1")
    rows = world.get(world.team(crew), "/api/inbox").json()["rows"]
    assert [r["text"] for r in rows] == ["Dispute logged in round 1. Waiting for the judges."]


def test_the_detectives_answers_stay_on_the_role_screen(world):
    detective = world.with_role("detective")[0]
    world.post(world.staff("mc"), "/api/admin/reveal")
    world.start()
    world.game.use_detective(detective, "billing")
    assert world.get(world.team(detective), "/api/inbox").json()["rows"] == []
    assert world.game.reveal_role(detective)["asked"] == [{"round": 1, "module": "billing", "answer": False}]
