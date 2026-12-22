"""Cascade: one patch, two modules, harmless apart and broken together, in every language."""
import pytest

from amongus import config
from amongus.pack import Pack
from amongus.rules import scoring
from conftest import make_zip
from test_game_flow import an_impostor, deliver
from test_workspace import crew, open_ws, view


def queue(world, round_no=4):
    world.game.db.execute("UPDATE event SET round_no = ?, status = 'break' WHERE id = 1", (round_no - 1,))
    world.start(round_no)
    entry = world.pack.cascades(round_no)[0]
    imp = an_impostor(world)
    reply = world.post(world.team(imp), "/api/role/sabotage", {"patch": entry["id"]})
    assert reply.status_code == 200, reply.text
    world.at(300)
    return imp, entry


def points(world, team, category):
    return world.game.db.scalar("SELECT SUM(points) FROM scores WHERE team_id = ? AND category = ?", (team, category), default=0) or 0


@pytest.mark.parametrize("round_no, offered", [(3, 0), (4, 1), (5, 1)])
def test_the_menu_offers_it_in_rounds_4_and_5_only(world, round_no, offered):
    world.game.db.execute("UPDATE event SET round_no = ?, status = 'break' WHERE id = 1", (round_no - 1,))
    world.start(round_no)
    menu = world.get(world.team(an_impostor(world)), "/api/role/sabotage").json()["menu"]
    found = [m for m in menu if m["cascade"]]
    assert len(found) == offered and all(m["points"] == config.TIER_POINTS["major"] * 1.5 for m in found)


def test_it_pays_half_as_much_again_and_a_repair_pays_the_fixer(world):
    imp, entry = queue(world)
    team = crew(world)[0]
    patch = world.get(world.team(team), "/api/ship/pending").json()["patches"][0]
    assert patch["diff"].count("diff --git") == 2
    for other in crew(world):
        deliver(world, other)
        world.clock.t += 1
        world.client.post("/api/ship/submit", headers=world.team(other), content=make_zip(passed=entry["detect"] if other == team else ()))
    zone = [t for t in [*crew(world), *world.with_role("detective")] if world.game.team(t)["zone"] == world.game.team(imp)["zone"]]
    assert points(world, team, "sabotage_fix") == config.SABOTAGE_FIX_POINTS
    assert points(world, imp, "sabotage") == pytest.approx(config.TIER_POINTS["major"] * 1.5 * max(config.MIN_SURVIVAL_SHARE, (len(zone) - 1) / len(zone)), abs=0.01)


def test_the_clue_and_the_detective_and_the_evidence_know_both_modules(world):
    _imp, entry = queue(world)
    zone = world.game.team(_imp)["zone"]
    clue = world.game.build_clue(4, zone)
    assert clue["module"] == entry["modules"][0] and " + " not in clue["text"]
    teams = {"I": scoring.TeamFacts("I", 1, "impostor"), "C": scoring.TeamFacts("C", 1, "crewmate"), "D": scoring.TeamFacts("D", 1, "crewmate")}
    event = scoring.SabotageFacts("1", "I", 1, "sabotage", "major", ("t",), module=entry["module"], window=1)
    for module in entry["modules"]:
        got = scoring.score_round(4, teams, [], [event], votes=[scoring.VoteFacts("C", "I", module, 1)])
        assert any(e[:2] == ("C", "vote_evidence") for e in got)
    other = next(m for m in ("shipping", "inventory", "accounts") if m not in entry["modules"])
    assert not any(e[1] == "vote_evidence" for e in scoring.score_round(4, teams, [], [event], votes=[scoring.VoteFacts("C", "I", other, 1)]))


def test_the_detective_hears_yes_for_either_module(world):
    imp, entry = queue(world)
    detective = next(t for t in world.with_role("detective") if world.game.team(t)["zone"] == world.game.team(imp)["zone"])
    assert world.game.use_detective(detective, entry["modules"][1])["answer"] is True


@pytest.mark.parametrize("language", ["java", "cpp", "c"])
@pytest.mark.parametrize("round_no", [4, 5])
def test_a_team_in_another_language_gets_both_halves(world, language, round_no):
    _imp, entry = queue(world, round_no)
    team = crew(world)[0]
    if language not in world.pack.languages():
        pytest.skip("no %s pack" % language)
    assert world.post(world.team(team), "/api/workspace/open", {"language": language}).status_code == 200
    world.game.ws_tick()
    assert world.game.db.one("SELECT status FROM deliveries WHERE team_id = ?", (team,))["status"] == "applied"
    changed = {f["path"] for f in view(world, team)["files"] if f["origin"] == "patch"}
    theirs = next(e for e in world.pack.lang(language).cascades(round_no) if e["id"] == entry["id"])
    assert changed == set(theirs["files"]) and len(changed) == 2


def test_a_language_pack_without_the_pair_is_skipped(world, monkeypatch):
    _imp, _entry = queue(world)
    team = crew(world)[0]
    if "java" not in world.pack.languages():
        pytest.skip("no Java pack")
    real = Pack.cascades
    monkeypatch.setattr(Pack, "cascades", lambda self, number: [] if self.language == "java" else real(self, number))  # a custom or older pack
    assert world.post(world.team(team), "/api/workspace/open", {"language": "java"}).status_code == 200
    world.game.ws_tick()
    row = world.game.db.one("SELECT status FROM deliveries WHERE team_id = ?", (team,))
    assert row["status"] == "skipped" and view(world, team)["language"] == "java"


def test_a_python_browser_gets_both_halves_at_once(world):
    _imp, entry = queue(world)
    team = crew(world)[0]
    open_ws(world, team)
    world.game.ws_tick()
    changed = {f["path"] for f in view(world, team)["files"] if f["origin"] == "patch"}
    assert changed == set(entry["files"])


def test_a_patch_that_reached_nobody_earns_only_the_floor():
    teams = {"I": scoring.TeamFacts("I", 1, "impostor"), "C": scoring.TeamFacts("C", 1, "crewmate", passed=frozenset({"t"}))}
    event = scoring.SabotageFacts("1", "I", 1, "sabotage", "major", ("t",), immune=("C",))
    got = dict((e[1], e[2]) for e in scoring.score_round(4, teams, [], [event]))
    assert got["sabotage"] == config.TIER_POINTS["major"] * config.MIN_SURVIVAL_SHARE
