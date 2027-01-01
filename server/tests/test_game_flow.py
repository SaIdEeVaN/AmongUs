"""A whole event through the HTTP API, with a fake clock. Every rule the playbook names appears here once."""
import itertools
import json
import time
import types
import zipfile

import pytest
import os
from conftest import World, make_zip

from amongus import config
from amongus.engine import GameError


# ----------------------------------------------------------------------------- setup and roles
def test_roles_follow_the_zone_template(world):
    kinds = [world.role_of(t["id"]) for t in world.game.db.query("SELECT id FROM teams")]
    assert kinds.count("impostor") == 3 and kinds.count("detective") == 1 and kinds.count("crewmate") == 8
    detective = world.with_role("detective")[0]
    assert world.game.team(detective)["tier"] == "advanced"


def test_each_impostor_learns_exactly_one_ally_and_crew_learn_none(world):
    for team_id in world.with_role("impostor"):
        info = world.post(world.team(team_id), "/api/role/reveal").json()
        assert info["role"] == "impostor" and info["ally"]["id"] in world.with_role("impostor") and info["ally"]["id"] != team_id
    crew = world.post(world.team(world.with_role("crewmate")[0]), "/api/role/reveal").json()
    assert crew == {"role": "crewmate", "ally": None}


def test_the_role_reveal_stays_closed_until_the_mc_opens_it(bare):
    bare.game.assign_roles(seed="s", zones=1)
    assert bare.post(bare.team("T01"), "/api/role/reveal").status_code == 409
    assert bare.post(bare.staff("mc"), "/api/admin/reveal").status_code == 200
    assert bare.post(bare.team("T01"), "/api/role/reveal").status_code == 200


def test_every_reveal_is_in_the_audit_log(world):
    world.post(world.team("T01"), "/api/role/reveal")
    kinds = [r["kind"] for r in world.game.db.query("SELECT kind FROM audit_log WHERE actor = 'T01'")]
    assert "role_reveal" in kinds


def test_the_team_state_never_carries_a_role(world):
    world.start()
    for team_id in ("T01", "T05"):
        text = json.dumps(world.get(world.team(team_id), "/api/state").json())
        for role in ("impostor", "detective", "crewmate"):
            assert '"%s"' % role not in text and "role" not in world.get(world.team(team_id), "/api/state").json()["team"]


def test_role_pages_answer_403_to_teams_without_that_role(world):
    world.start()
    crew = world.team(world.with_role("crewmate")[0])
    assert world.get(crew, "/api/role/sabotage").status_code == 403
    assert world.post(crew, "/api/role/detective", {"module": "billing"}).status_code == 403
    assert world.get(crew, "/api/role/backchannel").status_code == 403


def test_roles_lock_once_round_one_starts(world):
    world.start()
    with pytest.raises(GameError, match="round 1 has started"):
        world.game.assign_roles(seed="again", zones=1)


def test_roles_can_be_drawn_again_only_until_the_reveal_opens(bare):
    admin = bare.staff("admin")
    drawn = lambda: [tuple(r.values()) for r in bare.game.db.query("SELECT id, zone, role, ally FROM teams ORDER BY id")]
    assert bare.post(admin, "/api/admin/roles/assign", {"seed": "first", "zones": 1}).status_code == 200
    first = drawn()
    assert bare.post(admin, "/api/admin/roles/assign", {"seed": "second", "zones": 1}).status_code == 200
    second = drawn()
    assert second != first
    bare.game.open_reveal()
    refused = bare.post(admin, "/api/admin/roles/assign", {"seed": "first", "zones": 1})
    assert refused.status_code == 400 and "reveal is open" in refused.json()["error"]
    assert drawn() == second and bare.game.event()["seed"] == "second"


def test_judges_see_flagged_submissions_and_the_console_lists_the_zones_in_use(world, monkeypatch):
    flagged = [{"id": 7, "team": "T03", "round": 1, "flags": ["imports os"]}]
    monkeypatch.setattr(world.game, "flagged_submissions", lambda: flagged)
    assert world.get(world.staff("judge1"), "/api/admin/disputes").json()["flagged"] == flagged
    assert world.get(world.team("T01"), "/api/admin/disputes").status_code == 403
    assert world.get(world.staff("mod1"), "/api/mod/overview").json()["zones"] == [1]


# ----------------------------------------------------------------------------- the round clock
def test_a_round_needs_roles_first(bare):
    with pytest.raises(Exception):
        bare.start()


def test_rounds_start_in_order(world):
    with pytest.raises(Exception):
        world.game.start_round(2)


def test_state_reports_server_time_phase_and_scale(world):
    world.start()
    world.game.set_scale(10)
    world.clock.t += 30  # 300 round seconds
    event = world.get(world.team("T01"), "/api/state").json()["event"]
    assert event["status"] == "running" and event["phase"] == "live" and event["rt"] == pytest.approx(300, abs=1)
    assert event["scale"] == 10


def test_pausing_freezes_round_time(world):
    world.start()
    world.clock.t += 100
    world.game.pause()
    world.clock.t += 500
    assert world.game.rt() == pytest.approx(100, abs=0.5)
    world.game.resume()
    world.clock.t += 50
    assert world.game.rt() == pytest.approx(150, abs=0.5)


def test_the_phases_follow_the_30_minute_script(world):
    world.start()
    seen = []
    for moment in (10, 1330, 1510, 1660, 1745):
        world.at(moment)
        seen.append(world.get(world.team("T01"), "/api/state").json()["event"]["phase"])
    assert seen == ["live", "clue", "discussion", "voting", "resolution"]


# ----------------------------------------------------------------------------- sabotage
def an_impostor(world):
    return world.with_role("impostor")[0]


def test_a_sabotage_is_queued_for_the_next_drop_window(world):
    world.start()
    imp = world.team(an_impostor(world))
    reply = world.post(imp, "/api/role/sabotage", {"patch": "S1-01"})
    assert reply.status_code == 200 and reply.json()["window"] == 1 and reply.json()["drops_in"] == 240
    world.at(241)
    event = world.game.db.one("SELECT * FROM sabotage_events")
    assert event["status"] == "released" and event["heat"] == 1 and event["signature"]


def test_budget_is_two_a_round_and_cooldown_is_six_minutes(world):
    world.start()
    imp = world.team(an_impostor(world))
    assert world.post(imp, "/api/role/sabotage", {"patch": "S1-01"}).status_code == 200
    world.at(100)
    assert world.post(imp, "/api/role/sabotage", {"patch": "S1-02"}).status_code == 409  # still cooling down
    world.at(361)
    second = world.post(imp, "/api/role/sabotage", {"patch": "S1-02"})
    assert second.status_code == 200 and second.json()["window"] == 2
    world.at(800)
    assert world.post(imp, "/api/role/sabotage", {"patch": "S1-03"}).status_code == 409  # budget spent


def test_sabotage_stops_after_the_last_drop_window(world):
    world.start()
    world.at(850)
    assert world.post(world.team(an_impostor(world)), "/api/role/sabotage", {"patch": "S1-01"}).status_code == 409


def test_patches_reach_every_crewmate_laptop_but_never_impostors_or_ghosts(world):
    world.start()
    imp_id = an_impostor(world)
    world.post(world.team(imp_id), "/api/role/sabotage", {"patch": "S1-01"})
    world.at(241)
    crew = world.with_role("crewmate")[0]
    pending = world.get(world.team(crew), "/api/ship/pending").json()["patches"]
    assert [p["patch"] for p in pending] == ["S1-01"]
    assert pending[0]["sha256"] == world.pack.allowlist_for(1)["S1-01"]
    assert world.get(world.team(imp_id), "/api/ship/pending").json()["patches"] == []
    world.post(world.team(crew), "/api/ship/applied", {"event": pending[0]["id"], "status": "applied"})
    assert world.get(world.team(crew), "/api/ship/pending").json()["patches"] == []  # delivered once


def test_the_signature_verifies_with_the_published_key(world):
    import hashlib
    import hmac
    world.start()
    world.post(world.team(an_impostor(world)), "/api/role/sabotage", {"patch": "S1-01"})
    world.at(241)
    patch = world.get(world.team(world.with_role("crewmate")[0]), "/api/ship/pending").json()["patches"][0]
    key = world.get(world.team("T01"), "/api/ship/config").json()["hmac_key"]
    message = ("%s|%s|%s|%s" % (patch["id"], patch["sha256"], 1, 1)).encode()
    assert patch["signature"] == hmac.new(key.encode(), message, hashlib.sha256).hexdigest()
    assert hashlib.sha256(patch["diff"].encode()).hexdigest() == patch["sha256"]


def test_a_red_herring_costs_one_budget_and_earns_and_heats_nothing(world):
    world.start()
    imp_id = an_impostor(world)
    reply = world.post(world.team(imp_id), "/api/role/sabotage", {"patch": "H-01", "herring": True})
    assert reply.status_code == 200
    world.at(241)
    event = world.game.db.one("SELECT * FROM sabotage_events")
    assert event["kind"] == "red_herring" and event["heat"] == 0
    assert world.get(world.team(imp_id), "/api/role/sabotage").json()["budget"]["used"] == 1


def test_a_vent_stays_out_of_this_rounds_clue_and_enters_the_log_next_round(world):
    world.start()
    imp = world.team(an_impostor(world))
    assert world.post(imp, "/api/role/sabotage", {"patch": "S1-01", "vent": True}).status_code == 200
    world.at(1210)
    clue = world.game.db.one("SELECT * FROM clues")
    assert clue["source_event_id"] is None  # nothing visible this round: a quiet-round clue
    event = world.game.db.one("SELECT * FROM sabotage_events")
    assert event["kind"] == "vent" and event["visible_from_round"] == 2


def test_vent_is_once_per_game(world):
    world.start()
    imp = world.team(an_impostor(world))
    world.post(imp, "/api/role/sabotage", {"patch": "S1-01", "vent": True})
    world.at(361)
    assert world.post(imp, "/api/role/sabotage", {"patch": "S1-02", "vent": True}).status_code == 409


def test_the_menu_shows_tier_heat_and_points_and_hides_nothing_else(world):
    world.start()
    menu = world.get(world.team(an_impostor(world)), "/api/role/sabotage").json()["menu"]
    assert len(menu) == 8 and {m["tier"] for m in menu} == {"minor"}
    assert menu[0]["points"] == 10 and menu[0]["heat"] == 1


def test_critical_patches_trigger_a_reactor_meltdown_in_rounds_three_to_five(world):
    world.game.db.execute("UPDATE event SET round_no = 2, status = 'break' WHERE id = 1")
    world.start(3)
    imp = world.team(an_impostor(world))
    critical = next(e for e in world.pack.menu(3) if e["tier"] == "critical")
    assert world.post(imp, "/api/role/sabotage", {"patch": critical["id"]}).status_code == 200
    world.at(241)
    alerts = world.get(world.team(world.with_role("crewmate")[0]), "/api/state").json()["reactor"]
    assert len(alerts) == 1 and alerts[0]["ends_rt"] == 240 + config.REACTOR_COUNTDOWN
    assert len(world.client.get("/api/projector").json()["reactor"]) == 1  # the alarm is public: the projector shows it too
    world.at(240 + config.REACTOR_COUNTDOWN + 5)
    assert world.client.get("/api/projector").json()["reactor"] == []


def test_wildcards_are_vetted_then_approved_by_the_zone_moderator(world):
    world.game.vetter = lambda number, diff: {"ok": True, "reasons": [], "detectors": ["hidden/test_billing_edge.py::test_us_tax_rate_is_seven_percent"]}
    world.start()
    imp = world.team(an_impostor(world))
    diff = "diff --git a/orbitmart/billing.py b/orbitmart/billing.py\n--- a/orbitmart/billing.py\n+++ b/orbitmart/billing.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n"
    assert world.post(imp, "/api/role/wildcard", {"diff": diff.replace("billing", "other")}).status_code == 400  # not an editable file
    assert world.post(imp, "/api/role/wildcard", {"diff": diff + "+import os\n"}).status_code == 400
    sent = world.post(imp, "/api/role/wildcard", {"diff": diff, "note": "small tweak"})
    assert sent.status_code == 200
    event_id = sent.json()["event"]
    overview = world.get(world.staff("mod1"), "/api/mod/overview").json()
    assert [w["id"] for w in overview["wildcards"]] == [event_id]
    assert world.post(imp, "/api/role/wildcard", {"diff": diff}).status_code == 409  # one per team per game
    assert world.post(world.staff("mod2"), "/api/mod/wildcard/%d/approve" % event_id).status_code == 403  # wrong zone
    assert world.post(world.staff("mod1"), "/api/mod/wildcard/%d/approve" % event_id).json()["status"] == "queued"
    world.at(241)
    patch = world.get(world.team(world.with_role("crewmate")[0]), "/api/ship/pending").json()["patches"][0]
    assert patch["diff"] == diff and "kind" not in patch


def test_smear_tip_costs_fifteen_points_and_appears_on_the_clue_board(world):
    world.start()
    imp_id = an_impostor(world)
    victim = world.with_role("crewmate")[0]
    assert world.post(world.team(imp_id), "/api/role/smear", {"target": victim, "text": "looked nervous"}).status_code == 200
    assert world.game.total(imp_id) == -config.SMEAR_COST
    assert world.post(world.team(imp_id), "/api/role/smear", {"target": victim, "text": "again"}).status_code == 409
    world.at(1330)
    world.game.db.execute("UPDATE clues SET status = 'approved'")
    notes = world.get(world.team(victim), "/api/state").json()["clue"]["notes"]
    assert notes and notes[0]["text"].startswith("Unverified tip about " + victim)


def test_back_channel_allows_three_short_messages_a_round_between_allies(world):
    world.start()
    imp_id = an_impostor(world)
    ally = world.game.team(imp_id)["ally"]
    for n in range(3):
        assert world.post(world.team(imp_id), "/api/role/backchannel", {"text": "msg %d" % n}).status_code == 200
    assert world.post(world.team(imp_id), "/api/role/backchannel", {"text": "one more"}).status_code == 409
    inbox = world.get(world.team(ally), "/api/role/backchannel").json()["messages"]
    assert [m["text"] for m in inbox if not m["mine"]] == ["msg 0", "msg 1", "msg 2"]
    assert len(world.get(world.staff("mod1"), "/api/mod/overview").json()["backchannel"]) == 3  # moderators can read them


# ----------------------------------------------------------------------------- crew tools
def test_the_detective_asks_one_private_yes_no_question_a_round(world):
    world.start()
    world.post(world.team(an_impostor(world)), "/api/role/sabotage", {"patch": "S1-01"})  # billing
    world.at(241)
    detective = world.team(world.with_role("detective")[0])
    assert world.post(detective, "/api/role/detective", {"module": "billing"}).json()["answer"] is True
    assert world.post(detective, "/api/role/detective", {"module": "shipping"}).status_code == 409
    world.game.db.execute("DELETE FROM tokens")
    assert world.post(detective, "/api/role/detective", {"module": "shipping"}).json()["answer"] is False


def test_ship_scan_shows_module_health_as_the_share_of_green_crew_runs(world):
    world.start()
    crew = world.with_role("crewmate")
    for index, team_id in enumerate(crew):
        modules = {"billing": {"passed": 4, "failed": 0 if index < 6 else 1}, "shipping": {"passed": 3, "failed": 0}}
        world.post(world.team(team_id), "/api/ship/test-report", {"modules": modules})
    bars = {b["module"]: b for b in world.get(world.team(crew[0]), "/api/tools/scan").json()["bars"]}
    assert bars["billing"]["share"] == 0.75 and bars["shipping"]["share"] == 1.0 and bars["accounts"]["share"] is None
    assert world.get(world.team(crew[0]), "/api/state").json()["tools"]["scan"] is True


def test_hint_token_names_a_module_with_an_organic_bug_and_costs_five_points(world):
    world.start()
    team_id = world.with_role("crewmate")[0]
    reply = world.post(world.team(team_id), "/api/tools/hint").json()
    assert reply["module"] in {b["module"] for b in world.pack.organic(1)} and world.game.total(team_id) == -config.HINT_COST
    assert world.post(world.team(team_id), "/api/tools/hint").status_code == 409


def test_revert_token_is_once_per_game_and_only_for_editable_files(world):
    world.start()
    team = world.team(world.with_role("crewmate")[0])
    assert world.post(team, "/api/tools/revert", {"file": "README.md"}).status_code == 400
    assert world.post(team, "/api/tools/revert", {"file": "orbitmart/billing.py"}).status_code == 200
    assert world.post(team, "/api/tools/revert", {"file": "orbitmart/billing.py"}).status_code == 409


def test_the_emergency_buzzer_starts_a_sixty_second_zone_huddle(world):
    world.start()
    world.at(300)
    assert world.post(world.team("T03"), "/api/tools/buzzer").status_code == 200
    assert world.post(world.team("T03"), "/api/tools/buzzer").status_code == 409
    assert world.get(world.team("T05"), "/api/state").json()["huddle"]["until_rt"] == pytest.approx(360, abs=1)
    world.at(400)
    assert world.get(world.team("T05"), "/api/state").json()["huddle"] is None


def test_chaos_cards_are_announced_by_the_mc_and_comms_down_blocks_ship_test(world):
    world.game.db.execute("UPDATE event SET round_no = 1, status = 'break' WHERE id = 1")
    world.start(2)
    assert world.get(world.team("T01"), "/api/state").json()["chaos"] is None  # secret until announced
    assert world.get(world.team("T01"), "/api/ship/status").json()["comms_down"] is False
    assert world.post(world.team("T01"), "/api/admin/chaos").status_code == 403  # teams cannot announce
    assert world.post(world.staff("mc"), "/api/admin/chaos").json()["card"] == "comms_down"
    assert world.get(world.team("T01"), "/api/state").json()["chaos"]["card"] == "comms_down"
    assert world.get(world.team("T01"), "/api/ship/status").json()["comms_down"] is True
    world.at(400)
    assert world.get(world.team("T01"), "/api/ship/status").json()["comms_down"] is False
    assert world.post(world.staff("mc"), "/api/admin/chaos").status_code == 400  # only once


def test_comms_down_rejects_test_reports_without_side_effects_and_freezes_while_paused(world):
    world.game.db.execute("UPDATE event SET round_no = 1, status = 'break' WHERE id = 1")
    world.start(2)
    crew_id = world.with_role("crewmate")[0]
    crew_headers = world.team(crew_id)
    assert world.post(crew_headers, "/api/workspace/open").status_code == 200
    world.at(100)
    assert world.post(world.staff("mc"), "/api/admin/chaos").json()["card"] == "comms_down"

    modules = {"billing": {"passed": 2, "failed": 0}}
    ship_rep = world.post(crew_headers, "/api/ship/test-report", {"modules": modules})
    ws_rep = world.post(crew_headers, "/api/workspace/test-report", {"modules": modules})
    assert ship_rep.status_code == 409 and ship_rep.json()["retry_in"] == config.COMMS_DOWN_SECONDS
    assert ws_rep.status_code == 409 and ws_rep.json()["retry_in"] == config.COMMS_DOWN_SECONDS

    # Rejected reports must not touch test_runs, Ship Scan, audit_log attempts or scores.
    assert world.game.db.one("SELECT * FROM test_runs WHERE team_id = ? AND round_no = 2", (crew_id,)) is None
    assert world.game.db.scalar("SELECT COUNT(*) FROM audit_log WHERE actor = ? AND kind = 'ship_test'", (crew_id,), default=0) == 0
    state = world.get(crew_headers, "/api/state").json()
    assert state["mission"]["tests"] is None and state["mission"]["attempts"] == 0
    assert world.game.total(crew_id) == 0
    scan = world.get(crew_headers, "/api/tools/scan").json()
    assert scan["teams_reporting"] == 0 and all(bar["share"] is None for bar in scan["bars"])

    # Advance 100 s, then pause for longer than COMMS_DOWN_SECONDS: remaining time must freeze.
    world.at(200)
    assert world.post(world.staff("admin"), "/api/admin/round/pause").status_code == 200
    assert world.game.comms_down_remaining() == config.COMMS_DOWN_SECONDS - 100
    world.clock.t += config.COMMS_DOWN_SECONDS + 120
    paused_status = world.get(crew_headers, "/api/ship/status").json()
    assert paused_status["paused"] is True and paused_status["comms_down"] is True
    paused_rep = world.post(crew_headers, "/api/ship/test-report", {"modules": modules})
    assert paused_rep.status_code == 409 and paused_rep.json()["retry_in"] == config.COMMS_DOWN_SECONDS - 100

    # Resume: countdown continues from where it paused.
    assert world.post(world.staff("admin"), "/api/admin/round/resume").status_code == 200
    world.clock.t += 50
    resumed_rep = world.post(crew_headers, "/api/workspace/test-report", {"modules": modules})
    assert resumed_rep.status_code == 409 and resumed_rep.json()["retry_in"] == config.COMMS_DOWN_SECONDS - 150
    world.clock.t += config.COMMS_DOWN_SECONDS - 150
    assert world.get(crew_headers, "/api/ship/status").json()["comms_down"] is False
    assert world.post(crew_headers, "/api/ship/test-report", {"modules": modules}).status_code == 200
    assert world.post(crew_headers, "/api/workspace/test-report", {"modules": modules}).status_code == 200
    assert world.game.db.one("SELECT passed, failed FROM test_runs WHERE team_id = ? AND round_no = 2", (crew_id,)) == {"passed": 2, "failed": 0}


# ----------------------------------------------------------------------------- submissions and scoring
def test_a_submission_is_scored_and_points_follow(world):
    world.start()
    team_id = world.with_role("crewmate")[0]
    bug = world.pack.round(1)["organic"][2]  # a simple bug
    world.at(600)
    reply = world.client.post("/api/ship/submit", headers=world.team(team_id), content=make_zip(passed=bug["detect"]))
    assert reply.status_code == 200 and reply.json()["status"] == "queued"
    assert world.game.total(team_id) == 10 * bug["severity"] + config.VISIBLE_GREEN_POINTS + config.LINT_CLEAN_POINTS + config.CREW_SURVIVE_POINTS
    status = world.get(world.team(team_id), "/api/ship/submission/%d" % reply.json()["id"]).json()
    assert status["status"] == "scored" and status["summary"]["visible_green"] is True


def test_the_first_three_fixers_of_a_sabotage_earn_a_bonus(world):
    world.start()
    imp_id = an_impostor(world)
    patch = world.pack.menu(1)[0]
    world.post(world.team(imp_id), "/api/role/sabotage", {"patch": patch["id"]})
    world.at(300)
    crew = world.with_role("crewmate")
    for team_id in crew[:4]:
        deliver(world, team_id)
        world.clock.t += 5
        world.client.post("/api/ship/submit", headers=world.team(team_id), content=make_zip(passed=patch["detect"]))
    firsts = [r["team_id"] for r in world.game.db.query("SELECT team_id FROM scores WHERE category = 'sabotage_fix_first'")]
    fixes = [r["team_id"] for r in world.game.db.query("SELECT team_id FROM scores WHERE category = 'sabotage_fix'")]
    assert sorted(firsts) == sorted(crew[:3]) and sorted(fixes) == sorted(crew[:4])


def test_a_late_submission_waits_for_a_judge(world):
    world.start()
    team_id = world.with_role("crewmate")[0]
    world.at(config.HARD_STOP + config.SUBMIT_GRACE + 30)
    reply = world.client.post("/api/ship/submit", headers=world.team(team_id), content=make_zip())
    assert reply.json()["status"] == "late" and world.game.total(team_id) == 0
    assert world.post(world.team(team_id), "/api/admin/submission/1/accept").status_code == 403
    assert world.post(world.staff("judge1"), "/api/admin/submission/%d/accept" % reply.json()["id"]).status_code == 200
    assert world.game.total(team_id) > 0


def test_identical_resubmissions_reuse_the_scored_result(world):
    world.start()
    team = world.team(world.with_role("crewmate")[0])
    first = world.client.post("/api/ship/submit", headers=team, content=make_zip()).json()
    world.clock.t += 31
    second = world.client.post("/api/ship/submit", headers=team, content=make_zip()).json()
    assert first["status"] == "queued" and second["status"] == "scored"


def test_a_test_zip_is_the_same_bytes_whatever_the_clock_says(monkeypatch):
    """zipfile stamps entries with the wall clock at two-second resolution, so two builds a moment apart used to differ whenever a
    boundary fell between them, and a CI run of the test above failed on exactly that. Equal content must be equal bytes."""
    ticks = itertools.count(1_700_000_000, 7)  # every stamp zipfile asks for lands in a different two-second bucket
    clock = types.SimpleNamespace(localtime=lambda *_: time.localtime(next(ticks)), time=time.time)
    monkeypatch.setattr(zipfile, "time", clock)
    assert make_zip(passed=["a"]) == make_zip(passed=["a"])


def test_bad_zips_are_refused(world):
    world.start()
    team = world.team(world.with_role("crewmate")[0])
    assert world.client.post("/api/ship/submit", headers=team, content=b"not a zip").status_code == 400
    assert world.client.post("/api/ship/submit", headers=team, content=b"x" * (3 * 1024 * 1024)).status_code == 400


def test_judges_can_override_a_flaky_test_with_a_logged_reason(world):
    world.start()
    team_id = world.with_role("crewmate")[0]
    bug = world.pack.round(1)["organic"][2]
    world.client.post("/api/ship/submit", headers=world.team(team_id), content=make_zip())
    before = world.game.total(team_id)
    assert world.post(world.staff("judge1"), "/api/admin/override", {"round": 1, "team": team_id, "test": bug["detect"][0], "pass": True}).status_code == 400
    ok = world.post(world.staff("judge1"), "/api/admin/override", {"round": 1, "team": team_id, "test": bug["detect"][0], "pass": True, "reason": "flaky on the lab laptop"})
    assert ok.status_code == 200 and world.game.total(team_id) == before + 10 * bug["severity"]
    assert any(r["kind"] == "test_override" for r in world.game.db.query("SELECT kind FROM audit_log"))


def test_strategy_points_are_capped_at_ten_a_game_and_adjustments_need_a_reason(world):
    judge = world.staff("judge1")
    assert world.post(judge, "/api/admin/adjust", {"team": "T01", "points": 8, "reason": "clever bluff", "category": "strategy"}).status_code == 200
    assert world.post(judge, "/api/admin/adjust", {"team": "T01", "points": 5, "reason": "more", "category": "strategy"}).status_code == 400
    assert world.post(judge, "/api/admin/adjust", {"team": "T01", "points": -20, "reason": "", "category": "penalty"}).status_code == 400
    assert world.post(judge, "/api/admin/adjust", {"team": "T01", "points": 20, "reason": "phone out", "category": "penalty"}).status_code == 200
    assert world.game.total("T01") == 8 - 20


# ----------------------------------------------------------------------------- clues, votes, ejection
def deliver(world, team_id, status="applied"):
    """The team's laptop takes every patch that waits for it, as `ship watch` does."""
    for patch in world.get(world.team(team_id), "/api/ship/pending").json()["patches"]:
        assert world.post(world.team(team_id), "/api/ship/applied", {"event": patch["id"], "status": status}).status_code == 200


def drop_sabotage(world, patch="S1-01", at=300):
    imp_id = an_impostor(world)
    world.post(world.team(imp_id), "/api/role/sabotage", {"patch": patch})
    world.at(at)
    return imp_id


def test_the_clue_draft_appears_at_20_00_and_the_moderator_approves_or_rerolls(world):
    world.start()
    drop_sabotage(world)
    world.at(1210)
    overview = world.get(world.staff("mod1"), "/api/mod/overview").json()
    clue = overview["clue"]
    assert clue["status"] == "draft" and "billing" in clue["text"] and clue["source_event_id"]
    assert world.get(world.team("T01"), "/api/state").json()["clue"] is None  # drafts are private
    assert world.post(world.staff("mod1"), "/api/mod/clue/%d/reroll" % clue["id"]).status_code == 200
    assert world.get(world.staff("mod1"), "/api/mod/overview").json()["clue"]["reroll"] == 1
    assert world.post(world.staff("mod1"), "/api/mod/clue/%d/approve" % clue["id"]).status_code == 200
    world.at(1330)
    shown = world.get(world.team("T01"), "/api/state").json()["clue"]
    assert shown and "billing" in shown["text"]


def test_an_unapproved_clue_is_auto_approved_at_the_hard_stop(world):
    world.start()
    drop_sabotage(world)
    world.at(1330)
    assert world.get(world.team("T01"), "/api/state").json()["clue"] is not None
    assert any(r["kind"] == "clue_auto_approved" for r in world.game.db.query("SELECT kind FROM audit_log"))


def test_a_clue_never_names_the_saboteur(world):
    world.start()
    imp_id = drop_sabotage(world)
    world.at(1330)
    assert imp_id not in world.get(world.team("T01"), "/api/state").json()["clue"]["text"]


def test_a_moderator_only_sees_their_own_zone(world):
    assert world.get(world.staff("mod2"), "/api/mod/overview").json()["roster"] == []
    assert len(world.get(world.staff("mod1"), "/api/mod/overview").json()["roster"]) == 12


def cast(world, voter, target, module=None, window=None):
    return world.post(world.team(voter), "/api/vote", {"target": target, "module": module, "window": window})


def test_the_vote_form_is_open_only_between_27_30_and_29_00(world):
    world.start()
    crew = world.with_role("crewmate")
    world.at(1600)
    assert cast(world, crew[0], crew[1]).status_code == 409
    world.at(1660)
    assert cast(world, crew[0], crew[1]).status_code == 200
    assert cast(world, crew[0], crew[0]).status_code == 400  # not yourself
    assert cast(world, crew[0], "skip").json()["target"] is None  # a vote can change until it locks
    world.at(1745)
    assert cast(world, crew[0], crew[1]).status_code == 409


def test_the_tally_ejects_a_plurality_and_the_moderator_confirms(world):
    world.start()
    imp_id = drop_sabotage(world)
    world.at(1660)
    crew = world.with_role("crewmate")
    for voter in crew[:5]:
        cast(world, voter, imp_id, "billing", 1)
    for voter in crew[5:8]:
        cast(world, voter, "skip")
    world.at(1745)
    overview = world.get(world.staff("mod1"), "/api/mod/overview").json()
    assert overview["ejection"]["status"] == "pending" and overview["ejection"]["team_id"] == imp_id
    assert world.get(world.team("T01"), "/api/state").json()["resolution"]["ejected"] is None  # not confirmed yet
    assert world.post(world.staff("mod1"), "/api/mod/ejection/confirm").status_code == 200
    resolution = world.get(world.team("T01"), "/api/state").json()["resolution"]
    assert resolution["ejected"] == {"id": imp_id, "name": world.game.team(imp_id)["name"], "role": "impostor"}  # the role reveal
    assert world.game.team(imp_id)["status"] == "ejected"


def test_a_tied_vote_ejects_nobody_and_needs_no_confirmation(world):
    world.start()
    world.at(1660)
    crew = world.with_role("crewmate")
    for voter in crew[:2]:
        cast(world, voter, crew[7])
    for voter in crew[2:4]:
        cast(world, voter, crew[6])
    world.at(1745)
    assert world.get(world.staff("mod1"), "/api/mod/overview").json()["ejection"]["status"] == "none"
    assert world.post(world.staff("mod1"), "/api/mod/ejection/confirm").status_code == 400


def test_an_unconfirmed_ejection_is_applied_at_the_end_of_the_round(world):
    world.start()
    imp_id = an_impostor(world)
    world.at(1660)
    for voter in world.with_role("crewmate")[:4]:
        cast(world, voter, imp_id)
    world.at(1800)
    assert world.game.team(imp_id)["status"] == "ejected"
    assert world.game.event()["status"] == "break"
    assert any(r["kind"] == "ejection_confirmed" and r["actor"] == "auto" for r in world.game.db.query("SELECT * FROM audit_log"))


def test_ghosts_cannot_vote_sabotage_or_receive_patches_but_may_whisper(world):
    world.start()
    victim = world.with_role("crewmate")[0]
    world.at(1660)
    for voter in world.with_role("crewmate")[1:6]:
        cast(world, voter, victim)
    world.at(1745)
    world.post(world.staff("mod1"), "/api/mod/ejection/confirm")
    assert world.game.team(victim)["status"] == "ejected"
    assert world.get(world.team(victim), "/api/ship/pending").json()["patches"] == []
    world.game.db.execute("UPDATE event SET status = 'break' WHERE id = 1")
    world.start(2)
    world.at(1660)
    assert cast(world, victim, world.with_role("crewmate")[0]).status_code == 403
    sent = world.post(world.team(victim), "/api/whisper", {"text": "it was billing, trust me"})
    assert sent.status_code == 200
    assert world.post(world.team(victim), "/api/whisper", {"text": "again"}).status_code == 409
    assert world.post(world.team(victim), "/api/whisper", {"text": "one two three four five six seven eight nine ten eleven"}).status_code in (400, 409)
    whisper = world.get(world.staff("mod1"), "/api/mod/overview").json()["whispers"][0]
    assert world.post(world.staff("mod1"), "/api/mod/whisper/%d/publish" % whisper["id"]).status_code == 200


def test_ejected_crewmates_earn_half_fix_points(world):
    world.start()
    ghost = world.with_role("crewmate")[0]
    bug = world.pack.round(1)["organic"][2]
    world.at(1660)
    for voter in world.with_role("crewmate")[1:6]:
        cast(world, voter, ghost)
    world.at(1745)
    world.post(world.staff("mod1"), "/api/mod/ejection/confirm")
    world.at(1800)
    world.game.db.execute("UPDATE event SET status = 'break' WHERE id = 1")
    world.start(2)
    bug2 = world.pack.round(2)["organic"][0]
    world.at(600)
    world.client.post("/api/ship/submit", headers=world.team(ghost), content=make_zip(passed=bug2["detect"], visible=True))
    entries = world.game.db.query("SELECT category, points FROM scores WHERE team_id = ? AND round_no = 2", (ghost,))
    assert entries == [{"category": "ghost_fix", "points": 10 * bug2["severity"] * 0.5}]
    assert bug is not None


# ----------------------------------------------------------------------------- scoring across a full round
def test_a_full_round_scores_survival_misdirection_and_sabotage_points(world):
    world.start()
    imp_id = drop_sabotage(world, "S1-01")
    patch = world.pack.menu(1)[0]
    crew = world.with_role("crewmate")
    deliver(world, crew[0])
    world.client.post("/api/ship/submit", headers=world.team(crew[0]), content=make_zip(passed=patch["detect"]))
    world.at(1660)
    victim = crew[1]
    for voter in crew[2:8]:
        cast(world, voter, victim)
    cast(world, imp_id, victim)
    world.at(1745)
    world.post(world.staff("mod1"), "/api/mod/ejection/confirm")
    world.at(1800)
    imp_scores = {r["category"]: r["points"] for r in world.game.db.query("SELECT category, points FROM scores WHERE team_id = ?", (imp_id,))}
    assert imp_scores["survive"] == config.IMPOSTOR_SURVIVE_POINTS and imp_scores["misdirection"] == config.MISDIRECTION_POINTS
    # 1 of 8 Crewmate teams (plus the Detective, 9 in all) fixed it: survival share is 8/9
    assert imp_scores["sabotage"] == pytest.approx(10 * 8 / 9, abs=0.01)
    assert world.game.event()["status"] == "break" and world.game.round_row(1)["finalized"] == 1


def test_the_score_page_uses_neutral_buckets_that_do_not_spell_out_a_role(world):
    world.start()
    imp_id = drop_sabotage(world, "S1-01")
    world.at(1800)
    text = json.dumps(world.get(world.team(imp_id), "/api/state").json()["scores"])
    for word in ("sabotage_", "misdirection", "cover", "impostor"):
        assert word not in text


def test_prize_tie_breaks_read_the_whole_room_in_a_fixed_number_of_queries(world):
    db = world.game.db
    first, second = sorted(world.with_role("impostor"))[:2]
    crew = sorted(world.with_role("crewmate"))[:2]
    for team, category in [(first, "adjust"), (second, "sabotage"), (crew[0], "adjust"), (crew[1], "adjust")]:
        db.execute("INSERT INTO scores (team_id, round_no, category, points) VALUES (?, 1, ?, 10)", (team, category))
    db.execute("INSERT INTO tokens (team_id, kind, round_no) VALUES (?, 'hint', 1)", (crew[0],))
    queries = []
    db.conn.set_trace_callback(queries.append)
    try:
        prizes = world.game.results()["prizes"]
    finally:
        db.conn.set_trace_callback(None)
    assert [p["team"] for p in prizes] == [second, first, crew[1]]
    assert len(queries) <= 8  # no per-team hint, score or round queries


def test_concurrent_team_views_stay_separate_and_refresh_on_change(world):
    from concurrent.futures import ThreadPoolExecutor
    from amongus.api import ViewCache

    views = ViewCache(world.game, ttl=1)
    builds = []

    def read(team):
        def build():
            builds.append(team)
            return world.game.team_state(team)
        return views.get(("state", team), build)["team"]["id"]

    teams = ["T01", "T02"] * 8
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(read, teams)) == teams
    assert sorted(builds) == ["T01", "T02"]
    world.game.touch()
    assert read("T01") == "T01" and len(builds) == 3


def test_the_final_round_ends_the_event_and_computes_prizes(world):
    world.game.db.execute("UPDATE event SET round_no = 4, status = 'break' WHERE id = 1")
    world.game.db.execute("INSERT OR IGNORE INTO rounds (round_no, started_at, finalized) VALUES (4, 0, 1)")
    world.start(5)
    world.at(1800)
    assert world.game.event()["status"] == "finished"
    results = world.get(world.staff("admin"), "/api/admin/results").json()
    assert results["final"] is True and results["survival_share"] == 1.0 and results["band"][0] == "impostor:1"
    assert [p["amount"] for p in results["prizes"]] == [5000, 3000, 2000] and results["best_detective"]


# ----------------------------------------------------------------------------- security and records
def test_team_tokens_cannot_use_staff_routes_and_staff_roles_are_enforced(world):
    assert world.get(world.team("T01"), "/api/admin/overview").status_code == 403
    assert world.get(world.staff("mod1"), "/api/admin/overview").status_code == 403
    assert world.get(world.staff("admin"), "/api/admin/overview").status_code == 200
    assert world.client.get("/api/state").status_code == 401
    assert world.post(world.staff("mod1"), "/api/admin/round/start").status_code == 403


def test_wrong_pins_are_throttled(world):
    for _ in range(8):
        assert world.client.post("/api/login", json={"code": "T01", "pin": "0000"}).status_code == 401
    assert world.client.post("/api/login", json={"code": "T01", "pin": "0000"}).status_code == 429


def test_the_audit_log_is_append_only(world):
    world.post(world.team("T01"), "/api/role/reveal")
    with pytest.raises(Exception):
        world.game.db.execute("UPDATE audit_log SET actor = 'x'")
    with pytest.raises(Exception):
        world.game.db.execute("DELETE FROM audit_log")


def test_staff_can_export_csv_but_teams_cannot(world):
    world.start()
    assert world.get(world.team("T01"), "/api/admin/export/totals.csv").status_code == 403
    reply = world.get(world.staff("judge1"), "/api/admin/export/audit.csv")
    assert reply.status_code == 200 and reply.text.startswith("id,ts,actor,kind")
    assert world.get(world.staff("judge1"), "/api/admin/export/nope.csv").status_code == 404


def test_printable_cards_list_every_team_code_and_pin(world):
    html = world.client.get("/api/admin/cards", headers=world.staff("admin")).text
    assert "T01" in html and "1001" in html and "Paper ballot" in html


def test_snapshots_restore_the_event_after_a_dry_round(world):
    world.post(world.staff("admin"), "/api/admin/snapshot", {"name": "event"})
    world.start()
    world.at(300)
    assert world.game.event()["round_no"] == 1
    world.post(world.staff("admin"), "/api/admin/restore", {"name": "event"})
    assert world.game.event()["round_no"] == 0 and world.game.event()["status"] == "setup"


def test_the_projector_is_public_and_shows_no_roles(world):
    world.start()
    text = world.client.get("/api/projector").text
    assert "impostor" not in text and "crewmate" not in text and '"roster"' in text


def test_the_finale_reveals_every_role_and_replays_sabotage_with_authors(world):
    world.start()
    imp_id = drop_sabotage(world)
    assert world.post(world.staff("mc"), "/api/admin/finale").status_code == 409  # it cannot be undone, so never mid-event
    world.game.db.execute("UPDATE event SET status = 'finished' WHERE id = 1")
    assert world.post(world.staff("mc"), "/api/admin/finale").status_code == 200
    finale = world.client.get("/api/projector").json()["finale"]
    assert {t["id"]: t["role"] for t in finale["teams"]}[imp_id] == "impostor"
    assert finale["replay"]["1"][0]["team"] == imp_id


# ----------------------------------------------------------------------------- dynamic setup for 60 to 70 teams
def seventy(tmp_path):
    world = World(tmp_path, teams=70, assign=False)
    return world


def test_the_setup_preview_shows_zone_sizes_without_writing_anything(tmp_path):
    w = seventy(tmp_path)
    reply = w.post(w.staff("admin"), "/api/admin/roles/preview", {})
    assert reply.status_code == 200
    preview = reply.json()
    assert preview["teams"] == 70 and preview["zones"] == 5 and preview["impostors"] == 3 and preview["detectives"] == 1
    assert [z["teams"] for z in preview["per_zone"]] == [14] * 5 and preview["impostor_total"] == 15
    assert preview["moderators"] == ["mod1", "mod2", "mod3", "mod4", "mod5"]
    assert w.game.db.scalar("SELECT COUNT(*) FROM teams WHERE zone IS NOT NULL", default=0) == 0  # nothing was assigned
    assert not w.game.event()["roles_sealed"]


def test_the_admin_can_choose_zones_and_roles_and_a_sixth_moderator_can_sign_in(tmp_path):
    w = seventy(tmp_path)
    done = w.post(w.staff("admin"), "/api/admin/roles/assign", {"seed": "six", "zones": 6, "impostors": 3, "detectives": 2}).json()
    assert done["zones"] == 6 and done["detectives"] == 2 and done["teams"] == 70
    sizes = [w.game.db.scalar("SELECT COUNT(*) FROM teams WHERE zone = ?", (z,)) for z in range(1, 7)]
    assert sorted(sizes) == [11, 11, 12, 12, 12, 12]
    assert w.game.db.scalar("SELECT COUNT(*) FROM teams WHERE role = 'detective'", default=0) == 12
    assert w.post(w.staff("mod6"), "/api/mod/clue/0/approve").status_code != 401  # mod6 exists and is a moderator
    assert w.get(w.staff("mod6"), "/api/mod/overview").status_code == 200


def test_setup_values_are_validated(tmp_path):
    w = seventy(tmp_path)
    admin = w.staff("admin")
    assert w.post(admin, "/api/admin/roles/preview", {"zones": 9}).status_code == 400
    assert w.post(admin, "/api/admin/roles/preview", {"impostors": 0}).status_code == 400
    assert w.post(admin, "/api/admin/roles/preview", {"detectives": 4}).status_code == 400
    assert w.post(admin, "/api/admin/roles/preview", {"zones": 8, "impostors": 7}).status_code == 400  # 8 per zone cannot hold 7 + 1 + 2
    assert w.post(admin, "/api/admin/roles/preview", {"zones": "five"}).status_code == 400


def test_recommended_setup_grows_with_the_zone_size(tmp_path):
    w = World(tmp_path, teams=12, assign=False)
    rec = w.game.recommended_setup
    assert rec(24) == {"zones": 2, "impostors": 3, "detectives": 1}
    assert rec(60) == {"zones": 5, "impostors": 3, "detectives": 1}
    assert rec(70) == {"zones": 5, "impostors": 3, "detectives": 1}
    assert rec(80) == {"zones": 5, "impostors": 4, "detectives": 1}  # 16 per zone


def test_a_team_added_after_the_roles_are_sealed_joins_the_smallest_zone_as_crew(tmp_path):
    w = World(tmp_path, teams=24, assign=False)
    w.game.assign_roles(seed="late", zones=2)
    smaller = w.game.db.query("SELECT zone, COUNT(*) n FROM teams GROUP BY zone ORDER BY n, zone")[0]["zone"]
    before = {r["id"]: (r["zone"], r["role"], r["ally"]) for r in w.game.db.query("SELECT id, zone, role, ally FROM teams")}
    reply = w.post(w.staff("admin"), "/api/admin/teams", {"teams": [{"id": "T25", "name": "Walk-ins", "tier": "beginner"}]})
    assert reply.status_code == 200 and reply.json()["teams"][0]["zone"] == smaller
    late = w.game.team("T25")
    assert (late["zone"], late["role"], late["ally"], late["status"]) == (smaller, "crewmate", None, "active")
    after = {r["id"]: (r["zone"], r["role"], r["ally"]) for r in w.game.db.query("SELECT id, zone, role, ally FROM teams WHERE id != 'T25'")}
    assert after == before  # nobody else moved: the printed role list is still right
    sealed = json.loads((w.game.data_dir / "roles_sealed_late.json").read_text())
    assert any(t["team"] == "T25" and t["role"] == "crewmate" for t in sealed["teams"])


def test_adding_an_existing_team_again_corrects_it_without_wiping_its_role(tmp_path):
    w = World(tmp_path, teams=12)
    team = w.with_role("impostor")[0]
    before = w.game.team(team)
    w.game.add_team(team, "Renamed", ["X", "Y"], "new@example.com", "advanced", pin="4321", seat="Z1-09")
    after = w.game.team(team)
    assert after["name"] == "Renamed" and after["pin"] == "4321" and after["seat"] == "Z1-09"
    assert (after["zone"], after["role"], after["ally"]) == (before["zone"], before["role"], before["ally"])


def test_removing_a_no_show_closes_the_impostor_ring_and_flags_a_lost_role(tmp_path):
    w = World(tmp_path, teams=12)
    ring = w.with_role("impostor")
    assert len(ring) == 3
    gone = ring[0]
    successor = w.game.team(gone)["ally"]
    predecessor = next(t for t in ring if w.game.team(t)["ally"] == gone)
    result = w.post(w.staff("admin"), "/api/admin/teams/remove", {"id": gone}).json()
    assert result["removed"] == gone and any("lost its impostor" in x for x in result["warnings"])
    assert w.game.db.one("SELECT id FROM teams WHERE id = ?", (gone,)) is None
    assert w.game.team(predecessor)["ally"] == successor  # A -> B -> C -> A with B gone is A -> C -> A
    crew = w.with_role("crewmate")[0]
    quiet = w.post(w.staff("admin"), "/api/admin/teams/remove", {"id": crew}).json()
    assert quiet["warnings"] == []
    assert w.post(w.staff("admin"), "/api/admin/teams/remove", {"id": "T99"}).status_code == 404


def test_teams_cannot_be_added_or_removed_once_round_one_has_started(tmp_path):
    w = World(tmp_path, teams=12)
    w.start()
    admin = w.staff("admin")
    assert w.post(admin, "/api/admin/teams", {"teams": [{"id": "T13", "name": "Late"}]}).status_code == 400
    assert w.post(admin, "/api/admin/teams/remove", {"id": "T01"}).status_code == 400


def test_moderator_accounts_exist_for_every_possible_zone(tmp_path):
    w = World(tmp_path, teams=12)
    assert all(("mod%d" % z) in w.secrets for z in range(1, 9))
    assert w.game.db.scalar("SELECT COUNT(*) FROM staff WHERE role = 'moderator'", default=0) == 8


def test_moderator_free_hint_is_minute_ten_round_one_and_has_no_point_cost(world):
    world.start()
    team_id = world.with_role("crewmate")[0]
    moderator = world.staff("mod1")
    before = world.game.total(team_id)
    early = world.post(moderator, "/api/mod/free-hint", {"team": team_id})
    assert early.status_code == 409
    world.post(world.team(team_id), "/api/ship/test-report", {"modules": {"billing": {"passed": 1, "failed": 1}}})
    world.at(600)
    granted = world.post(moderator, "/api/mod/free-hint", {"team": team_id})
    assert granted.status_code == 200, granted.text
    assert granted.json()["cost"] == 0
    assert granted.json()["module"] in {bug["module"] for bug in world.pack.organic(1)}
    assert world.game.total(team_id) == before
    assert world.post(moderator, "/api/mod/free-hint", {"team": team_id}).status_code == 409
    assert world.game.db.scalar("SELECT COUNT(*) FROM audit_log WHERE actor = 'mod1' AND kind = 'moderator_free_hint'") == 1


def test_sealed_role_roster_is_owner_only(world):
    sealed = world.game.data_dir / "roles_sealed_test-seed.json"
    assert sealed.exists()

    # POSIX permission bits are meaningful on Linux/macOS, not Windows.
    if os.name != "nt":
        assert sealed.stat().st_mode & 0o777 == 0o600


def test_role_assignment_seed_cannot_escape_data_directory(bare, tmp_path):
    with pytest.raises(GameError, match="seed"):
        bare.game.assign_roles(seed="../../outside")
    assert not (tmp_path.parent / "outside.json").exists()
def test_disciplinary_incidents_follow_the_four_step_ladder(world):
    world.start()
    judge = world.staff("judge1")
    team = "T01"
    url = "/api/admin/incidents"

    first = world.post(judge, url, {
        "team": team, "description": "First confirmed violation"
    })
    assert first.status_code == 200
    assert first.json()["action"] == "warning"

    second = world.post(judge, url, {
        "team": team, "description": "Second confirmed violation",
        "penalty_points": 10
    })
    assert second.status_code == 200
    assert second.json()["action"] == "point_penalty"
    penalty = world.game.db.scalar(
        "SELECT SUM(points) FROM scores WHERE team_id = ? AND category = 'penalty'",
        (team,), default=0
    )
    assert penalty == -10

    third = world.post(judge, url, {
        "team": team, "description": "Third confirmed violation",
        "suspension_rounds": 1
    })
    assert third.status_code == 200
    assert third.json()["action"] == "suspension"
    assert world.game.team(team)["status"] == "suspended"

    fourth = world.post(judge, url, {
        "team": team, "description": "Fourth confirmed violation"
    })
    assert fourth.status_code == 200
    assert fourth.json()["action"] == "disqualification"
    assert world.game.team(team)["status"] == "withdrawn"

    incidents = world.game.db.query(
        "SELECT action FROM disciplinary_incidents "
        "WHERE team_id = ? ORDER BY incident_no", (team,)
    )
    assert [r["action"] for r in incidents] == [
        "warning", "point_penalty", "suspension", "disqualification"
    ]
    audit = world.game.db.query(
    "SELECT kind FROM audit_log WHERE subject = ?", (team,))
    assert any(r["kind"] == "disciplinary_incident" for r in audit)


def test_disciplinary_incident_endpoint_rejects_unauthorized_users(world):
    url = "/api/admin/incidents"
    body = {"team": "T01", "description": "Test incident"}

    assert world.post(world.team("T01"), url, body).status_code == 403
    assert world.post(world.staff("mod1"), url, body).status_code == 403
def test_temporary_suspension_expires_on_next_round(world):
    world.start()
    judge = world.staff("judge1")
    team = "T01"
    url = "/api/admin/incidents"

    for incident_no in range(1, 3):
        response = world.post(judge, url, {
            "team": team,
            "description": f"Confirmed violation {incident_no}",
            "penalty_points": 5 if incident_no == 2 else None,
        })
        assert response.status_code == 200

    response = world.post(judge, url, {
        "team": team,
        "description": "Third confirmed violation",
        "suspension_rounds": 1,
    })
    assert response.status_code == 200
    assert world.game.team(team)["status"] == "suspended"

    world.at(1800)
    world.game.db.execute("UPDATE event SET status = 'break' WHERE id = 1")
    world.start(2)

    assert world.game.team(team)["status"] == "active"
    assert world.game.team(team)["suspended_until_round"] is None

    audit = world.game.db.query(
        "SELECT kind FROM audit_log WHERE subject = ?", (team,)
    )
    assert any(r["kind"] == "team_suspension_expired" for r in audit)
def test_suspended_team_receives_no_automatic_round_points(world):
    world.start()
    judge = world.staff("judge1")
    team = "T01"
    url = "/api/admin/incidents"

    for incident_no in range(1, 3):
        response = world.post(judge, url, {
            "team": team,
            "description": f"Confirmed violation {incident_no}",
            "penalty_points": 5 if incident_no == 2 else None,
        })
        assert response.status_code == 200

    response = world.post(judge, url, {
        "team": team,
        "description": "Third confirmed violation",
        "suspension_rounds": 1,
    })
    assert response.status_code == 200

    world.at(1800)

    automatic = world.game.db.query(
        "SELECT category FROM scores "
        "WHERE team_id = ? AND round_no = ? "
        "AND category != 'penalty'",
        (team, 1),
    )
    assert automatic == []


def test_last_stand_eligibility_and_restrictions(world):
    world.start(1)
    imp_id = an_impostor(world)
    imp = world.team(imp_id)
    assert world.get(imp, "/api/role/sabotage").json()["last_stand"]["available"] is False

    # Jump to Round 5
    world.game.db.execute("UPDATE event SET round_no = 4, status = 'break' WHERE id = 1")
    world.start(5)
    critical = next(e for e in world.pack.menu(5) if e["tier"] == "critical")
    minor = next(e for e in world.pack.menu(5) if e["tier"] == "minor")

    assert world.get(imp, "/api/role/sabotage").json()["last_stand"]["available"] is True

    # Non-critical and vent are rejected for Last Stand
    assert world.post(imp, "/api/role/sabotage", {"patch": minor["id"], "last_stand": True}).status_code == 400
    assert world.post(imp, "/api/role/sabotage", {"patch": critical["id"], "last_stand": True, "vent": True}).status_code == 400

    # Paused state makes Last Stand unavailable in state and rejected on submit
    world.post(world.staff("admin"), "/api/admin/round/pause")
    assert world.get(imp, "/api/role/sabotage").json()["last_stand"]["available"] is False
    assert world.post(imp, "/api/role/sabotage", {"patch": critical["id"], "last_stand": True}).status_code == 409
    world.post(world.staff("admin"), "/api/admin/round/resume")

    # Spend full budget (2) and be on cooldown: Last Stand is still free and allowed
    assert world.post(imp, "/api/role/sabotage", {"patch": minor["id"]}).status_code == 200
    world.at(361)
    minor2 = [e for e in world.pack.menu(5) if e["tier"] == "minor"][1]
    assert world.post(imp, "/api/role/sabotage", {"patch": minor2["id"]}).status_code == 200
    assert world.get(imp, "/api/role/sabotage").json()["budget"]["used"] == 2

    ls = world.post(imp, "/api/role/sabotage", {"patch": critical["id"], "last_stand": True})
    assert ls.status_code == 200
    ev_row = world.game.db.one("SELECT * FROM sabotage_events WHERE id = ?", (ls.json()["event"],))
    assert ev_row["heat"] == 0 and ev_row["budget_cost"] == 0 and ev_row["last_stand"] == 1

    # Once per game
    assert world.get(imp, "/api/role/sabotage").json()["last_stand"]["available"] is False
    assert world.post(imp, "/api/role/sabotage", {"patch": critical["id"], "last_stand": True}).status_code == 409

    # Ejected, post-window-3, and stopped/break conditions for another impostor
    other_imp_id = [t for t in world.with_role("impostor") if t != imp_id][0]
    other_imp = world.team(other_imp_id)
    assert world.get(other_imp, "/api/role/sabotage").json()["last_stand"]["available"] is True

    world.at(850)  # post-window-3
    assert world.get(other_imp, "/api/role/sabotage").json()["last_stand"]["available"] is False
    assert world.post(other_imp, "/api/role/sabotage", {"patch": critical["id"], "last_stand": True}).status_code == 409

    world.game.db.execute("UPDATE teams SET status = 'ejected', ejected_round = 4 WHERE id = ?", (other_imp_id,))
    world.at(100)
    assert world.get(other_imp, "/api/role/sabotage").json()["last_stand"]["available"] is False
    assert world.post(other_imp, "/api/role/sabotage", {"patch": critical["id"], "last_stand": True}).status_code == 403

    world.game.db.execute("UPDATE event SET status = 'break' WHERE id = 1")
    assert world.get(imp, "/api/role/sabotage").json()["last_stand"]["available"] is False


def test_concurrent_sabotage_requests_respect_cooldown_and_budget(world):
    from concurrent.futures import ThreadPoolExecutor

    world.start()
    imp_id = an_impostor(world)
    imp = world.team(imp_id)
    patches = [e["id"] for e in world.pack.menu(1)[:4]]

    # 4 simultaneous requests at t=0: at most 1 succeeds (cooldown prevents more)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda p: world.post(imp, "/api/role/sabotage", {"patch": p}).status_code, patches))
    assert results.count(200) == 1
    assert world.get(imp, "/api/role/sabotage").json()["budget"]["used"] == 1

    # After cooldown, 3 simultaneous requests for the final budget slot: at most 1 succeeds (budget=2)
    world.at(361)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results2 = list(pool.map(lambda p: world.post(imp, "/api/role/sabotage", {"patch": p}).status_code, patches[1:]))
    assert results2.count(200) == 1
    assert world.get(imp, "/api/role/sabotage").json()["budget"]["used"] == 2


def test_wildcard_rejection_frees_slot_and_window_three_expires_pending(world):
    world.game.vetter = lambda number, diff: {"ok": True, "reasons": [], "detectors": ["hidden/test_billing_edge.py::test_us_tax_rate_is_seven_percent"]}
    world.start()
    imp = world.team(an_impostor(world))
    good_diff = "diff --git a/orbitmart/billing.py b/orbitmart/billing.py\n--- a/orbitmart/billing.py\n+++ b/orbitmart/billing.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n"
    bad_header_diff = good_diff.replace("+++ b/orbitmart/billing.py", "+++ orbitmart/billing.py")

    # Missing b/ prefix is rejected by vet_diff
    assert world.post(imp, "/api/role/wildcard", {"diff": bad_header_diff}).status_code == 400

    # Submit and reject: slot becomes available again
    sent = world.post(imp, "/api/role/wildcard", {"diff": good_diff, "note": "first"})
    assert sent.status_code == 200
    eid = sent.json()["event"]
    assert world.post(world.staff("mod1"), "/api/mod/wildcard/%d/reject" % eid).json()["status"] == "rejected"
    assert world.get(imp, "/api/role/sabotage").json()["wildcard"]["used"] is False

    # Re-submit after cooldown and let window 3 expire: pending wildcard is auto-rejected
    world.at(361)
    sent2 = world.post(imp, "/api/role/wildcard", {"diff": good_diff, "note": "second"})
    assert sent2.status_code == 200
    eid2 = sent2.json()["event"]
    world.at(841)  # window 3 releases
    row = world.game.db.one("SELECT status FROM sabotage_events WHERE id = ?", (eid2,))
    assert row["status"] == "rejected"
    assert world.get(imp, "/api/role/sabotage").json()["wildcard"]["used"] is False
    assert any(r["kind"] == "wildcard_expired" for r in world.game.db.query("SELECT kind FROM audit_log"))


def test_reactor_meltdown_invalid_rounds_and_repeat_use_restriction(world):
    world.start(1)
    imp = world.team(an_impostor(world))
    critical_r3 = next(e for e in world.pack.menu(3) if e["tier"] == "critical")
    # Round 1 menu has no critical patch
    assert world.post(imp, "/api/role/sabotage", {"patch": critical_r3["id"]}).status_code == 404

    # In Round 3, one Reactor Meltdown is allowed; a second in Round 4 is rejected
    world.game.db.execute("UPDATE event SET round_no = 2, status = 'break' WHERE id = 1")
    world.start(3)
    assert world.post(imp, "/api/role/sabotage", {"patch": critical_r3["id"]}).status_code == 200

    world.game.db.execute("UPDATE event SET round_no = 3, status = 'break' WHERE id = 1")
    world.start(4)
    critical_r4 = next(e for e in world.pack.menu(4) if e["tier"] == "critical")
    assert world.post(imp, "/api/role/sabotage", {"patch": critical_r4["id"]}).status_code == 409


def test_heat_totals_halve_with_integer_floor_division_across_rounds(world):
    world.start(1)
    imp_id = an_impostor(world)
    imp = world.team(imp_id)
    # R1: drop two minor patches (1 + 1 = 2 heat)
    assert world.post(imp, "/api/role/sabotage", {"patch": "S1-01"}).status_code == 200
    world.at(361)
    assert world.post(imp, "/api/role/sabotage", {"patch": "S1-02"}).status_code == 200
    world.at(541)
    assert world.game.heat_totals(1)[imp_id] == 2

    # R2: 2 // 2 = 1; drop one minor (1) and one major (2) -> 1 + 3 = 4
    world.game.db.execute("UPDATE event SET round_no = 1, status = 'break' WHERE id = 1")
    world.start(2)
    minor_r2 = next(e for e in world.pack.menu(2) if e["tier"] == "minor")
    major_r2 = next(e for e in world.pack.menu(2) if e["tier"] == "major")
    assert world.post(imp, "/api/role/sabotage", {"patch": minor_r2["id"]}).status_code == 200
    world.at(361)
    assert world.post(imp, "/api/role/sabotage", {"patch": major_r2["id"]}).status_code == 200
    world.at(541)
    assert world.game.heat_totals(2)[imp_id] == 4

    # R3: 4 // 2 = 2; drop critical (3) -> 2 + 3 = 5; R4 with no drops -> 5 // 2 = 2
    world.game.db.execute("UPDATE event SET round_no = 2, status = 'break' WHERE id = 1")
    world.start(3)
    critical_r3 = next(e for e in world.pack.menu(3) if e["tier"] == "critical")
    assert world.post(imp, "/api/role/sabotage", {"patch": critical_r3["id"]}).status_code == 200
    world.at(241)
    assert world.game.heat_totals(3)[imp_id] == 5
    assert world.game.heat_totals(4)[imp_id] == 2
