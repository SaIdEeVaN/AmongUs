"""Scores that give nothing away, sabotage paid only where it landed, and limits that two teammates cannot slip past together."""
import json
import threading
import time

import pytest
from amongus import config
from amongus.engine import GameError
from conftest import World, make_zip

DIFF = "--- a/orbitmart/billing.py\n+++ b/orbitmart/billing.py\n@@ -1 +1 @@\n-a\n+%s\n"


def queue(world, patch="S1-01", who=0):
    imp = world.with_role("impostor")[who]
    return imp, world.game.submit_sabotage(imp, patch)["event"]


def detect(world, number, patch):
    return next(e for e in world.pack.menu(number) if e["id"] == patch)["detect"]


def run_clock(world, round_seconds):
    """Let real time pass (World.at moves the round's start instead, which leaves every timestamp equal)."""
    world.clock.t += round_seconds - world.game.rt()
    world.game.tick()


def upload(world, team, passed=(), path="submit"):
    return world.client.post("/api/ship/" + path, content=make_zip(passed=list(passed)), headers=world.team(team))


def points(world, team, *categories):
    rows = world.game.db.query("SELECT category, points FROM scores WHERE team_id = ?", (team,))
    return {r["category"]: r["points"] for r in rows if not categories or r["category"] in categories}


def fix_points(world, team):
    return points(world, team, "sabotage_fix", "sabotage_fix_first")


def together(*calls):
    out = []

    def go(call):
        try:
            out.append(call() or True)
        except GameError as error:
            out.append(error)
    threads = [threading.Thread(target=go, args=(call,)) for call in calls]
    [t.start() for t in threads]
    [t.join(30) for t in threads]
    return [r for r in out if not isinstance(r, Exception)]


def slow_reads(world, monkeypatch):
    """Hold the door open between a limit's check and its use, so an unguarded one always loses the race."""
    real = world.game._uses
    monkeypatch.setattr(world.game, "_uses", lambda *a: (real(*a), time.sleep(.1))[0])


# ------------------------------------------------------------------ nothing public or on a team's screen spells out a role
def test_no_public_or_team_payload_carries_a_score_that_tells_roles_apart(world):
    world.start()
    imp, _event = queue(world)
    crew = world.with_role("crewmate")[0]
    world.at(300)
    for team in (imp, crew):
        upload(world, team)
    assert points(world, imp)["survive"] != points(world, crew)["survive"]  # the ledger does tell them apart
    for path in ("/api/board", "/api/projector"):
        body = world.client.get(path).json()
        assert not any('"%s"' % key in json.dumps(body) for key in ("total", "points", "rank")), path
    ids = [r["id"] for r in world.client.get("/api/board").json()["rows"]]
    assert ids == sorted(ids)
    mine, theirs = (world.get(world.team(t), "/api/state").json() for t in (imp, crew))
    assert mine["scores"] == theirs["scores"] and mine["mission"]["drops"] == theirs["mission"]["drops"] == 1
    assert world.get(world.staff("mod1"), "/api/mod/overview").json()["roster"][0]["total"] > 0


def test_a_cover_fix_reads_like_any_fix_and_a_smear_leaves_no_trace_on_the_score_page(world):
    world.start()
    imp, crew = world.with_role("impostor")[0], world.with_role("crewmate")[0]
    bug = world.pack.organic(1)[2]
    for team in (imp, crew):
        upload(world, team, bug["detect"])
    world.post(world.team(imp), "/api/role/smear", {"target": crew, "text": "saw it"})
    scores = [world.get(world.team(t), "/api/state").json()["scores"] for t in (imp, crew)]
    assert scores[0] == scores[1] and scores[0]["total"] == 10 * bug["severity"]


def test_a_vote_never_pays_before_the_tally_nor_shows_its_target_was_an_impostor(world):
    world.start()
    imp, crew = world.with_role("impostor")[0], world.with_role("crewmate")
    world.at(1400)
    late = upload(world, crew[5]).json()["id"]
    world.at(1660)
    world.post(world.team(crew[0]), "/api/vote", {"target": imp})
    world.post(world.team(crew[1]), "/api/vote", {"target": crew[2]})
    world.post(world.staff("judge1"), "/api/admin/submission/%d/accept" % late)  # rescored while ballots can still change
    assert "vote_impostor" not in points(world, crew[0])
    world.at(1800)
    assert points(world, crew[0])["vote_impostor"] == config.VOTE_IMPOSTOR_POINTS
    assert "votes" not in json.dumps(world.get(world.team(crew[0]), "/api/state").json()["scores"])


def test_the_smear_form_answers_the_same_about_every_other_team(world):
    world.start()
    imp = world.with_role("impostor")[0]
    others = [t["id"] for t in world.game.db.query("SELECT id FROM teams WHERE id != ?", (imp,))]
    for text in ("", " "):
        assert len({world.post(world.team(imp), "/api/role/smear", {"target": t, "text": text}).text for t in others}) == 1
    ally = world.with_role("impostor")[1]
    assert world.post(world.team(imp), "/api/role/smear", {"target": ally, "text": "hm"}).status_code == 200


def test_no_tool_answers_an_impostor_in_words_a_crewmate_never_sees(world):
    world.game.db.execute("UPDATE event SET round_no = 2, status = 'break' WHERE id = 1")
    world.start(3)
    imp, crew = world.with_role("impostor")[1], world.with_role("crewmate")[0]
    assert upload(world, imp, path="reactor-check").text == upload(world, crew, path="reactor-check").text
    critical = next(e for e in world.pack.menu(3) if e["tier"] == "critical")
    _imp, event = queue(world, critical["id"])
    world.at(250)
    world.post(world.team(crew), "/api/ship/applied", {"event": event, "status": "applied"})
    replies = [upload(world, t, critical["detect"], "reactor-check") for t in (imp, crew)]
    assert replies[0].status_code == 200 and replies[0].json() == replies[1].json()
    assert [r["team_id"] for r in world.game.db.query("SELECT team_id FROM reactor")] == [crew]
    assert world.get(world.team(imp), "/api/tools/scan").status_code == 200


def test_crew_are_not_told_whether_a_patch_is_a_red_herring(world):
    world.start()
    world.game.submit_sabotage(world.with_role("impostor")[0], world.pack.herrings(1)[0]["id"], herring=True)
    laptop, browser = world.with_role("crewmate")[:2]
    world.post(world.team(browser), "/api/workspace/open")
    world.at(300)
    world.game.ws_tick()
    for body in (world.get(world.team(laptop), "/api/ship/pending"), world.get(world.team(browser), "/api/workspace")):
        assert body.json()["patches"] and "kind" not in body.json()["patches"][0] and "red_herring" not in body.text


# ------------------------------------------------------------------ a sabotage is repaired only where it landed
def test_code_the_patch_never_reached_earns_nothing_and_does_not_shrink_the_saboteurs_share(world):
    world.start()
    imp, event = queue(world)
    clean = detect(world, 1, "S1-01")
    away, early, fixer, stuck = world.with_role("crewmate")[:4]
    run_clock(world, 300)
    upload(world, early, clean)  # made before the patch reached this team
    run_clock(world, 310)
    for team, status in ((early, "applied"), (fixer, "applied"), (stuck, "conflict")):
        assert world.post(world.team(team), "/api/ship/applied", {"event": event, "status": status}).status_code == 200
    run_clock(world, 400)
    for team in (away, fixer, stuck):
        upload(world, team, clean)
    assert [fix_points(world, t) for t in (away, early, stuck)] == [{}, {}, {}]
    assert fix_points(world, fixer) == {"sabotage_fix": 15, "sabotage_fix_first": 5}
    # nine Crew teams, three of them out of its reach: one of the six others repaired it
    assert points(world, imp)["sabotage"] == pytest.approx(10 * 5 / 6, abs=.01)


def test_a_conflict_applied_by_hand_counts_from_then_on_and_only_the_zones_moderator_may_say_so(world):
    world.start()
    _imp, event = queue(world)
    crew = world.with_role("crewmate")[0]
    world.at(300)
    world.post(world.team(crew), "/api/ship/applied", {"event": event, "status": "conflict"})
    upload(world, crew, detect(world, 1, "S1-01"))
    assert fix_points(world, crew) == {}
    body = {"event": event, "team": crew}
    assert world.post(world.staff("mod2"), "/api/mod/conflict", body).status_code == 404
    assert world.post(world.staff("mod1"), "/api/mod/conflict", body).status_code == 200
    assert fix_points(world, crew) == {"sabotage_fix": 15, "sabotage_fix_first": 5}
    world.post(world.team(crew), "/api/ship/applied", {"event": event, "status": "conflict"})  # a retried report
    assert world.game.db.scalar("SELECT resolved_by FROM deliveries") == "mod1"


def test_a_team_cannot_report_a_patch_it_was_not_handed(world):
    world.start()
    imp, event = queue(world)
    laptop, browser = world.with_role("crewmate")[:2]
    world.post(world.team(browser), "/api/workspace/open")

    def report(team, status="applied"):
        return world.post(world.team(team), "/api/ship/applied", {"event": event, "status": status}).status_code
    assert report(laptop) == report(browser) == 404  # still queued
    world.at(300)
    assert report(browser) == report(imp) == 404 and report(laptop, "skipped") == 400
    assert world.game.ws_tick() == 1 and report(laptop) == 200


def test_the_reactor_pays_only_for_a_patch_that_arrived(world):
    world.game.db.execute("UPDATE event SET round_no = 2, status = 'break' WHERE id = 1")
    world.start(3)
    critical = next(e for e in world.pack.menu(3) if e["tier"] == "critical")
    _imp, event = queue(world, critical["id"])
    fast, stuck = world.with_role("crewmate")[:2]
    world.at(241)
    assert upload(world, fast, critical["detect"], "reactor-check").status_code == 409
    world.post(world.team(stuck), "/api/ship/applied", {"event": event, "status": "conflict"})
    assert "moderator" in upload(world, stuck, critical["detect"], "reactor-check").json()["error"]
    world.post(world.team(fast), "/api/ship/applied", {"event": event, "status": "applied"})
    assert upload(world, fast, critical["detect"], "reactor-check").json()["fixed"] is True
    world.at(600)
    assert points(world, fast)["reactor_fix"] == 10 and "reactor_penalty" not in points(world, stuck)
    assert points(world, world.with_role("crewmate")[2])["reactor_penalty"] == -10


def test_the_same_meltdown_sent_twice_is_one_bug(world):
    world.game.db.execute("UPDATE event SET round_no = 2, status = 'break' WHERE id = 1")
    world.start(3)
    critical = next(e for e in world.pack.menu(3) if e["tier"] == "critical")
    events = [queue(world, critical["id"], who)[1] for who in (0, 1)]
    fixer, slow = world.with_role("crewmate")[:2]
    world.at(241)
    for event in events:
        world.post(world.team(fixer), "/api/ship/applied", {"event": event, "status": "applied"})
    upload(world, fixer, critical["detect"], "reactor-check")
    upload(world, fixer, critical["detect"])
    world.at(600)
    rows = world.game.db.query("SELECT team_id, category FROM scores WHERE team_id IN (?, ?)", (fixer, slow))
    assert [r["category"] for r in rows if r["team_id"] == fixer].count("reactor_fix") == 1
    assert [r["category"] for r in rows if r["team_id"] == fixer].count("sabotage_fix") == 1
    assert [r["category"] for r in rows if r["team_id"] == slow].count("reactor_penalty") == 1


def test_blank_impostors_follow_the_chosen_zone_count(tmp_path):
    w = World(tmp_path, teams=23, assign=False)
    assert w.game.preview_roles(zones=2)["impostors"] == config.IMPOSTORS_PER_ZONE
    assert w.game.preview_roles(zones=1)["impostors"] == config.IMPOSTORS_PER_ZONE + 1


# ------------------------------------------------------------------ judges and prizes
def test_an_upload_the_scorer_crashed_on_can_be_scored_again_after_the_round(world):
    world.start()
    crew = world.with_role("crewmate")[0]
    bug = world.pack.organic(1)[2]
    working = world.game.scorer

    def crash(*_args, **_kwargs):
        raise RuntimeError("the sandbox went away")
    world.game.scorer = crash
    number = upload(world, crew, bug["detect"]).json()["id"]
    world.at(1800)
    world.game.scorer = working
    judge = world.staff("judge1")
    assert [(u["id"], u["status"]) for u in world.get(judge, "/api/admin/disputes").json()["late"]] == [(number, "error")]
    assert world.post(judge, "/api/admin/submission/%d/accept" % number).status_code == 200
    assert points(world, crew)["organic"] == 10 * bug["severity"] and world.get(judge, "/api/admin/disputes").json()["late"] == []
    assert world.post(judge, "/api/admin/submission/%d/accept" % number).status_code == 404


def test_prizes_go_by_exact_totals_not_by_the_rounded_ones_on_screen(world):
    first, second = world.with_role("impostor")[:2]
    for team, category, amount in ((first, "survive", 100), (first, "sabotage", 8.33), (second, "survive", 80), (second, "sabotage", 28.29)):
        world.game.db.execute("INSERT INTO scores (team_id, round_no, category, points) VALUES (?, 1, ?, ?)", (team, category, amount))
    assert world.game.results()["prizes"][0]["team"] == first


# ------------------------------------------------------------------ limits, clock, tokens
def test_two_teammates_cannot_spend_one_token_twice(world, monkeypatch):
    world.start()
    game, crew = world.game, world.with_role("crewmate")[0]
    detective, imp = world.with_role("detective")[0], world.with_role("impostor")[0]
    slow_reads(world, monkeypatch)
    last = game._last_sabotage_rt
    monkeypatch.setattr(game, "_last_sabotage_rt", lambda *a: (last(*a), time.sleep(.1))[0])
    assert len(together(*[lambda m=m: game.use_detective(detective, m) for m in ("billing", "reports")])) == 1
    assert len(together(*[lambda: game.use_hint(crew)] * 2)) == 1
    assert len(together(*[lambda: game.use_revert(crew, "orbitmart/billing.py")] * 2)) == 1
    assert len(together(*[lambda p=p: game.submit_sabotage(imp, p) for p in ("S1-01", "S1-02")])) == 1


def test_a_wildcard_is_checked_again_after_its_slow_vet(world):
    world.start()
    imp = world.with_role("impostor")[0]
    world.game.vetter = lambda *_a: (time.sleep(.3), {"ok": True, "detectors": ["hidden/x::y"], "reasons": []})[1]
    assert len(together(*[lambda k=k: world.game.submit_wildcard(imp, DIFF % k) for k in "bcd"])) == 1
    assert world.game._budget_used(imp, 1) == 1


def test_a_wildcard_nobody_reviewed_in_time_is_not_the_teams_one_for_the_game(world):
    world.start()
    imp = world.with_role("impostor")[0]
    world.game.vetter = lambda *_a: {"ok": True, "detectors": ["hidden/x::y"], "reasons": []}
    world.at(700)
    world.game.submit_wildcard(imp, DIFF % "b")
    world.at(1800)
    world.start(2)
    assert world.game.submit_wildcard(imp, DIFF % "c")["status"] == "pending_approval"


def test_changing_speed_while_paused_does_not_move_the_clock(world):
    world.start()
    run_clock(world, 1330)
    world.game.pause()
    world.clock.t += 120
    world.game.set_scale(2)
    assert world.game.rt() == pytest.approx(1330)
    world.game.resume()
    world.clock.t += 5
    assert world.game.rt() == pytest.approx(1340)


def test_the_vote_opening_wakes_every_screen(world):
    world.start()
    run_clock(world, 1640)
    version = world.game.version
    run_clock(world, 1645)
    assert world.game.version == version
    run_clock(world, 1651)
    assert world.game.version > version


def test_the_detective_hears_of_a_vent_in_the_round_its_clue_appears(world):
    world.start()
    imp, detective = world.with_role("impostor")[0], world.with_role("detective")[0]
    world.game.submit_sabotage(imp, "S1-01", vent=True)
    world.at(300)
    assert world.game.use_detective(detective, "billing")["answer"] is False
    world.at(1800)
    world.start(2)
    assert world.game.use_detective(detective, "billing")["answer"] is True


def test_a_leaked_pin_can_be_changed_mid_event_and_signs_the_team_out(world):
    world.start()
    team = world.team("T01")
    reply = world.post(world.staff("admin"), "/api/admin/teams", {"teams": [{"id": "T01", "name": "Team 1", "pin": "9999"}]})
    assert reply.status_code == 200 and world.get(team, "/api/state").status_code == 401
    assert world.client.post("/api/login", json={"code": "T01", "pin": "9999"}).status_code == 200


def test_an_event_cut_short_can_still_show_its_results(world):
    world.start(1)
    finale = lambda body: world.post(world.staff("mc"), "/api/admin/finale", body).status_code
    assert finale({"early": True}) == 409  # never while a round is running
    world.at(1801)
    world.game.tick()
    assert world.game.event()["status"] == "break" and finale({}) == 409  # an early end is asked for by name
    assert finale({"early": True}) == 200 and world.game.event()["status"] == "finished"
    world.clock.t += 60
    board = world.client.get("/api/board").json()
    assert board["revealed"] is True and board["results"]["prizes"]
    assert world.post(world.staff("admin"), "/api/admin/round/start", {"round": 2}).status_code == 409


def test_a_pressed_buzzer_stays_pressed(world):
    world.start()
    world.post(world.team("T01"), "/api/tools/buzzer")
    assert world.get(world.team("T01"), "/api/state").json()["tools"]["buzzer"] is True


def test_overlapping_buzzers_keep_max_until_rt_and_clock_keeps_running(world):
    world.start()
    # T02 buzzes first (rt=300), then T01 (rt=340); T01 sorts before T02 by PK.
    world.at(300)
    assert world.post(world.team("T02"), "/api/tools/buzzer").status_code == 200
    world.at(340)
    assert world.post(world.team("T01"), "/api/tools/buzzer").status_code == 200

    # Clock keeps running normally during a huddle.
    world.clock.t += 10
    state = world.get(world.team("T05"), "/api/state").json()
    assert state["event"]["paused"] is False
    assert state["event"]["rt"] == pytest.approx(350, abs=1)
    assert state["huddle"]["until_rt"] == pytest.approx(400, abs=1)

    # After T02's huddle expires, T01's later huddle remains active.
    world.at(365)
    assert world.get(world.team("T05"), "/api/state").json()["huddle"]["until_rt"] == pytest.approx(400, abs=1)
    world.at(405)
    assert world.get(world.team("T05"), "/api/state").json()["huddle"] is None


def test_buzzer_rejected_while_paused_and_at_or_after_hard_stop(world):
    world.start()
    world.at(100)
    assert world.post(world.staff("admin"), "/api/admin/round/pause").status_code == 200
    paused = world.post(world.team("T01"), "/api/tools/buzzer")
    assert paused.status_code == 409
    assert world.game.db.scalar("SELECT COUNT(*) FROM buzzers", default=0) == 0
    assert world.get(world.team("T01"), "/api/state").json()["tools"]["buzzer"] is False

    # Rejected press while paused did not consume the team's once-per-game buzzer.
    assert world.post(world.staff("admin"), "/api/admin/round/resume").status_code == 200
    assert world.post(world.team("T01"), "/api/tools/buzzer").status_code == 200
    assert world.post(world.team("T01"), "/api/tools/buzzer").status_code == 409

    # Reject at and after HARD_STOP (voting/resolution included).
    world.at(config.HARD_STOP)
    assert world.post(world.team("T02"), "/api/tools/buzzer").status_code == 409
    world.at(config.VOTING_AT + 10)
    assert world.post(world.team("T02"), "/api/tools/buzzer").status_code == 409
    assert world.game.db.scalar("SELECT COUNT(*) FROM buzzers", default=0) == 1


def test_reactor_fixed_count_ignores_completed_events_and_dedupes_teams(world):
    world.game.db.execute("UPDATE event SET round_no = 2, status = 'break' WHERE id = 1")
    world.start(3)
    critical = next(e for e in world.pack.menu(3) if e["tier"] == "critical")
    fast, slow = world.with_role("crewmate")[:2]

    # Window 1 meltdown, fixed by fast.
    _imp1, event1 = queue(world, critical["id"], 0)
    world.at(241)
    world.post(world.team(fast), "/api/ship/applied", {"event": event1, "status": "applied"})
    assert upload(world, fast, critical["detect"], "reactor-check").json()["fixed"] is True
    assert world.client.get("/api/projector").json()["reactor"][0]["fixed"] == 1

    # Window 1 meltdown expires and settles.
    world.at(240 + config.REACTOR_COUNTDOWN + 5)
    assert world.client.get("/api/projector").json()["reactor"] == []

    # Window 2 meltdown: fixed count must start at 0, not include window 1's fix.
    # Two Impostors drop simultaneously in window 2 so we also verify distinct-team counting.
    world.clock.t += 15
    _imp2, event2 = queue(world, critical["id"], 1)
    _imp3, event3 = queue(world, critical["id"], 2)
    world.at(541)
    alerts = world.client.get("/api/projector").json()["reactor"]
    assert len(alerts) == 1 and alerts[0]["count"] == 2 and alerts[0]["fixed"] == 0

    for event in (event2, event3):
        world.post(world.team(fast), "/api/ship/applied", {"event": event, "status": "applied"})
    assert upload(world, fast, critical["detect"], "reactor-check").json()["fixed"] is True
    assert world.client.get("/api/projector").json()["reactor"][0]["fixed"] == 1

    # After window 2 expires, scoring counts one reactor_fix/reactor_penalty per bug.
    world.at(540 + config.REACTOR_COUNTDOWN + 5)
    rows = world.game.db.query("SELECT team_id, category FROM scores WHERE team_id IN (?, ?)", (fast, slow))
    assert [r["category"] for r in rows if r["team_id"] == fast].count("reactor_fix") == 1
    assert [r["category"] for r in rows if r["team_id"] == slow].count("reactor_penalty") == 1


def test_reactor_check_rejected_while_paused_and_countdown_freezes(world):
    world.game.db.execute("UPDATE event SET round_no = 2, status = 'break' WHERE id = 1")
    world.start(3)
    critical = next(e for e in world.pack.menu(3) if e["tier"] == "critical")
    _imp, event = queue(world, critical["id"])
    fast, ws_team = world.with_role("crewmate")[:2]
    assert world.post(world.team(ws_team), "/api/workspace/open").status_code == 200
    world.at(241)
    world.post(world.team(fast), "/api/ship/applied", {"event": event, "status": "applied"})

    world.at(300)
    assert world.post(world.staff("admin"), "/api/admin/round/pause").status_code == 200
    world.clock.t += config.REACTOR_COUNTDOWN + 60
    assert world.game.tick() is False

    # Countdown and alarm remain frozen while paused.
    alerts = world.client.get("/api/projector").json()["reactor"]
    assert len(alerts) == 1 and alerts[0]["ends_rt"] == 240 + config.REACTOR_COUNTDOWN

    # Check rejected with 409 and no side effects (neither reactor row nor cooldown).
    ship_check = upload(world, fast, critical["detect"], "reactor-check")
    assert ship_check.status_code == 409
    assert ship_check.json()["error"] == "The clock is paused."
    ws_check = world.post(world.team(ws_team), "/api/workspace/reactor")
    assert ws_check.status_code == 409
    assert ws_check.json()["error"] == "The clock is paused."
    assert world.game.db.scalar("SELECT COUNT(*) FROM reactor", default=0) == 0

    # Resume: check succeeds immediately without waiting for cooldown.
    assert world.post(world.staff("admin"), "/api/admin/round/resume").status_code == 200
    resumed = upload(world, fast, critical["detect"], "reactor-check")
    assert resumed.status_code == 200 and resumed.json()["fixed"] is True
    assert world.game.db.scalar("SELECT COUNT(*) FROM reactor", default=0) == 1


@pytest.mark.parametrize("path, body, who", [
    ("/api/admin/adjust", {"team": "T01", "points": "1e999", "reason": "typo"}, "admin"),
    ("/api/admin/adjust", {"team": "T01", "points": 99999, "reason": "typo"}, "admin"),
    ("/api/admin/adjust", {"team": "T01", "points": "x", "reason": "typo"}, "admin"),
    ("/api/admin/adjust", {"team": "T01", "points": "inf", "reason": "typo"}, "admin"),
    ("/api/admin/override", {"round": 1, "test": "hidden/no_such.py::test", "pass": True, "reason": "typo"}, "admin"),
    ("/api/admin/override", {"reason": "typo"}, "admin"), ("/api/admin/round/scale", {}, "admin"), ("/api/admin/round/skip", {"rt": "x"}, "admin"),
    ("/api/ship/applied", {}, "T01"), ("/api/ship/test-report", {"modules": [1]}, "T01"), ("/api/ship/test-report", {"modules": {"billing": 1}}, "T01"),
])
def test_a_malformed_request_is_refused_in_a_sentence(world, path, body, who):
    world.start()
    reply = world.post(world.staff(who) if who == "admin" else world.team(who), path, body)
    assert reply.status_code == 400 and reply.json()["error"].endswith(".")
    assert world.client.get("/api/board").status_code == 200
