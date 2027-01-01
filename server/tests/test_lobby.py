"""Public registration, the zone lobby, the scheduled start and the demo quick sign-in."""
import sqlite3
import sys

import pytest
from fastapi.testclient import TestClient

from conftest import PACK, ROOT

sys.path.insert(0, str(ROOT))

from amongus.demo import seed_demo  # noqa: E402
from amongus.main import create_app  # noqa: E402

FORM = {"name": "SCI-Fi", "members": ["Shyam", "Prasad"], "emails": ["shyam@example.edu", "prasad@example.edu"], "phone": "+91 98765 43210",
        "college": "REC", "tier": "advanced", "consent": True, "zone_pref": 5}
FORBIDDEN = {"role", "ally", "pin", "email", "emails", "phone", "contact", "tier", "seat"}


def keys_anywhere(value, found=None):
    found = set() if found is None else found
    if isinstance(value, dict):
        for k, v in value.items():
            found.add(k)
            keys_anywhere(v, found)
    elif isinstance(value, list):
        for v in value:
            keys_anywhere(v, found)
    return found


def demo_app(tmp_path, teams=24):
    app = create_app(data_dir=tmp_path, pack_dir=PACK, demo=True, lite=True, start_loops=False)
    seed_demo(app.state.game, teams, "demo")
    return TestClient(app), app.state.game


# ------------------------------------------------------------------------------------ registration
def test_registration_is_closed_on_a_real_event_until_the_admin_opens_it(bare):
    assert bare.client.post("/api/register", json=FORM).status_code == 403
    assert bare.client.get("/api/health").json()["registration"] is False
    assert bare.post(bare.staff("admin"), "/api/admin/registration", {"open": True}).json() == {"open": True}
    reply = bare.client.post("/api/register", json=FORM)
    assert reply.status_code == 200, reply.text
    assert bare.post(bare.staff("admin"), "/api/admin/registration", {"open": False}).json() == {"open": False}
    assert bare.client.post("/api/register", json={**FORM, "name": "Other"}).status_code == 403


def test_a_registered_team_gets_a_code_a_pin_and_a_session(bare):
    bare.game.set_registration(True)
    reply = bare.client.post("/api/register", json=FORM).json()
    assert reply["team"]["id"] == "T13" and len(reply["pin"]) == 6 and reply["team"]["name"] == "SCI-Fi"
    signed_in = bare.client.get("/api/state", headers={"Authorization": "Bearer " + reply["token"]})
    assert signed_in.status_code == 200
    assert bare.client.post("/api/login", json={"code": "T13", "pin": reply["pin"]}).status_code == 200
    stored = bare.game.db.one("SELECT * FROM registrations WHERE team_id = 'T13'")
    assert stored["college"] == "REC" and stored["phone"] == "+919876543210" and stored["zone_pref"] == 5
    assert bare.game.db.one("SELECT zone FROM teams WHERE id = 'T13'")["zone"] is None  # the preference is a note, not a placement


def test_registration_persists_both_colleges_and_phone_without_tier(bare):
    bare.game.set_registration(True)
    payload = {
        "name": "Dual Campus",
        "members": ["Aarav Rao", "Diya Nair"],
        "colleges": ["IIT Madras", "NIT Trichy"],
        "college": "IIT Madras / NIT Trichy",
        "emails": ["dual@example.edu"],
        "phone": "+91 98765 43210",
        "consent": True,
    }
    res = bare.client.post("/api/register", json=payload)
    assert res.status_code == 200, res.text
    reply = res.json()
    assert reply["team"]["id"] == "T13" and len(reply["pin"]) == 6 and reply["token"]
    stored = bare.game.db.one("SELECT * FROM registrations WHERE team_id = 'T13'")
    team = bare.game.db.one("SELECT tier, contact FROM teams WHERE id = 'T13'")
    assert stored["college_1"] == "IIT Madras"
    assert stored["college_2"] == "NIT Trichy"
    assert stored["college"] == "IIT Madras / NIT Trichy"
    assert stored["phone"] == "+919876543210"
    assert team["tier"] == "intermediate" and team["contact"] == "+919876543210"
    csv_text = bare.get(bare.staff("admin"), "/api/admin/export/registrations.csv").text
    assert "college_1,college_2" in csv_text and "IIT Madras" in csv_text and "NIT Trichy" in csv_text


@pytest.mark.parametrize("raw_tier", [None, "", "   "])
def test_registration_defaults_empty_or_null_tier_to_intermediate(bare, raw_tier):
    bare.game.set_registration(True)
    body = {k: v for k, v in FORM.items() if k != "tier"}
    body["name"] = "Default Tier %s" % repr(raw_tier)
    body["tier"] = raw_tier
    res = bare.client.post("/api/register", json=body)
    assert res.status_code == 200, res.text
    tid = res.json()["team"]["id"]
    assert bare.game.db.one("SELECT tier FROM teams WHERE id = ?", (tid,))["tier"] == "intermediate"


def test_default_intermediate_teams_assign_cleanly_under_balancing_rules(tmp_path):
    app = create_app(data_dir=tmp_path, pack_dir=PACK, demo=False, lite=True, start_loops=False)
    client = TestClient(app)
    game = app.state.game
    game.set_registration(True)
    issued = []
    for n in range(1, 13):
        res = client.post("/api/register", json={
            "name": "Squad %d" % n,
            "members": ["Lead %d" % n, "Mate %d" % n],
            "colleges": ["College A %d" % n, "College B %d" % n],
            "emails": ["s%d@example.edu" % n],
            "phone": "98765432%02d" % n,
            "consent": True,
        })
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["team"]["id"] == "T%02d" % n and len(data["pin"]) == 6
        assert data["team"]["tier"] == "intermediate"
        issued.append((data["team"]["id"], data["pin"]))
    info = game.assign_roles(seed="balance-check", zones=2, impostors=2)
    assert info["teams"] == 12 and info["zones"] == 2
    assert game.db.scalar("SELECT COUNT(*) FROM teams WHERE role = 'detective'", default=0) == 0
    zones = {z: game.db.scalar("SELECT COUNT(*) FROM teams WHERE zone = ?", (z,)) for z in (1, 2)}
    assert zones == {1: 6, 2: 6}
    for tid, pin in issued[:2]:
        assert client.post("/api/login", json={"code": tid, "pin": pin}).status_code == 200


def test_admin_verify_checkin_tier_manual_zone_and_sandbox_isolation(tmp_path):
    from amongus.demo import seed_demo

    app = create_app(data_dir=tmp_path, pack_dir=PACK, demo=False, lite=True, start_loops=False)
    client = TestClient(app)
    game = app.state.game

    # Fresh live database starts with zero teams
    assert game.db.scalar("SELECT COUNT(*) FROM teams", default=0) == 0
    assert client.get("/api/board").json()["rows"] == []

    # Admin login
    secrets = app.state.secrets["staff"]
    admin_tok = client.post("/api/staff/login", json={"username": "admin", "password": secrets["admin"]}).json()["token"]
    judge_tok = client.post("/api/staff/login", json={"username": "judge1", "password": secrets["judge1"]}).json()["token"]
    ah = {"Authorization": "Bearer " + admin_tok}
    jh = {"Authorization": "Bearer " + judge_tok}

    # Sandbox is strictly admin-only and never contaminates live DB
    assert client.get("/api/admin/sandbox/status", headers=jh).status_code == 403
    seeded = client.post("/api/admin/sandbox/seed", headers=ah, json={"teams": 12, "zones": 1})
    assert seeded.status_code == 200 and seeded.json()["teams"] == 12
    assert game.db.scalar("SELECT COUNT(*) FROM teams", default=0) == 0
    assert client.get("/api/board").json()["rows"] == []

    # seed_demo refuses non-demo live DB directly
    with pytest.raises(RuntimeError):
        seed_demo(game, teams=6)

    # Register 12 real teams (no tier field)
    client.post("/api/admin/registration", headers=ah, json={"open": True})
    for n in range(1, 13):
        r = client.post("/api/register", json={
            "name": "Live Squad %d" % n,
            "members": ["P1 %d" % n, "P2 %d" % n],
            "colleges": ["Col A", "Col B"],
            "emails": ["l%d@example.edu" % n],
            "phone": "99887766%02d" % n,
            "consent": True,
        })
        assert r.status_code == 200, r.text

    # Verify, check-in, organizer tier edit, manual pre-seal zone assignment
    assert client.post("/api/admin/teams/T01/verify", headers=ah, json={"verified": True}).status_code == 200
    assert client.post("/api/admin/teams/T01/checkin", headers=ah, json={"checked_in": True}).status_code == 200
    assert client.post("/api/admin/teams/T01/tier", headers=ah, json={"tier": "advanced"}).status_code == 200
    assert client.post("/api/admin/teams/T01/zone", headers=ah, json={"zone": 2}).status_code == 200
    assert client.post("/api/admin/teams/T01/zone", headers=jh, json={"zone": 1}).status_code == 403

    ov = client.get("/api/admin/overview", headers=ah).json()
    assert ov["summary"] == {
        "registered_teams": 12, "participants_count": 24,
        "verified_count": 1, "checked_in_count": 1, "pending_checkin_count": 11,
    }
    t01 = next(t for t in ov["teams"] if t["id"] == "T01")
    assert t01["college_1"] == "Col A" and t01["college_2"] == "Col B" and t01["tier"] == "advanced" and t01["zone"] == 2

    # Assign with preserve_zones=True -> T01 stays in Zone 2, 9/3 or balanced Crew/Imp, 0 Detectives
    assigned = client.post("/api/admin/roles/assign", headers=ah, json={"zones": 2, "impostors": 2, "preserve_zones": True})
    assert assigned.status_code == 200, assigned.text
    assert game.team("T01")["zone"] == 2
    assert game.db.scalar("SELECT COUNT(*) FROM teams WHERE role = 'detective'", default=0) == 0

    # Once sealed, manual zone and tier edits are strictly locked (409)
    assert client.post("/api/admin/teams/T01/zone", headers=ah, json={"zone": 1}).status_code == 409
    assert client.post("/api/admin/teams/T01/tier", headers=ah, json={"tier": "beginner"}).status_code == 409

    # Reject detectives > 0
    assert client.post("/api/admin/roles/preview", headers=ah, json={"detectives": 1}).status_code == 400

    # Sandbox reset clears only sandbox DB; live teams untouched
    assert client.post("/api/admin/sandbox/reset", headers=ah).status_code == 200
    assert game.db.scalar("SELECT COUNT(*) FROM teams", default=0) == 12
    app.state.sandbox_mgr._close()


@pytest.mark.parametrize("change,fragment", [
    ({"consent": False}, "fair-play"),
    ({"members": ["Only One"]}, "Both team members"),
    ({"emails": ["not-an-address"], "phone": ""}, "e-mail"),
    ({"emails": [], "phone": ""}, "reach you"),
    ({"phone": "12"}, "phone"),
    ({"phone": "98+76543210"}, "phone"),
    ({"colleges": "MIT"}, "colleges as a list"),
    ({"tier": "legend"}, "skill tier"),
    ({"tier": False}, "skill tier"),
    ({"tier": 123}, "skill tier"),
    ({"name": "x"}, "name"),
    ({"name": "Team 1"}, "taken"),
])
def test_registration_refuses_incomplete_or_clashing_forms(bare, change, fragment):
    bare.game.set_registration(True)
    reply = bare.client.post("/api/register", json={**FORM, **change})
    assert reply.status_code in (400, 409) and fragment in reply.json()["error"], reply.text
    assert bare.game.db.scalar("SELECT COUNT(*) FROM teams") == 12


def test_one_connection_cannot_flood_the_registration_page(tmp_path):
    client, _ = demo_app(tmp_path, teams=10)
    for n in range(6):
        assert client.post("/api/register", json={**FORM, "name": "Visitor %d" % n}).status_code == 200
    assert client.post("/api/register", json={**FORM, "name": "Visitor 7"}).status_code == 429


def test_a_public_demo_takes_a_visitors_team_in_mid_event_and_a_real_event_does_not(tmp_path, world):
    client, game = demo_app(tmp_path / "demo")
    game.start_round(1)
    reply = client.post("/api/register", json=FORM)
    assert reply.status_code == 200, reply.text
    team = game.team(reply.json()["team"]["id"])
    assert team["role"] == "crewmate" and team["zone"] in (1, 2, 3, 4, 5)  # joins the smallest zone as Crew
    world.game.set_registration(True)
    world.start()
    closed = world.client.post("/api/register", json=FORM)
    assert closed.status_code == 403 and "closed" in closed.json()["error"]  # a real event closes the door at round 1


def test_an_event_code_keeps_strangers_out_of_a_public_registration_page(bare, monkeypatch):
    bare.post(bare.staff("admin"), "/api/admin/registration", {"open": True})
    assert bare.client.get("/api/health").json()["registration_code"] is False
    monkeypatch.setenv("AMONGUS_REGISTRATION_CODE", "Orbit-Mart-7")
    assert bare.client.get("/api/health").json()["registration_code"] is True
    assert bare.client.post("/api/register", json=FORM).status_code == 403  # no code
    wrong = bare.client.post("/api/register", json={**FORM, "code": "orbit-mart-8"})
    assert wrong.status_code == 403 and "event code" in wrong.json()["error"]
    assert bare.game.db.scalar("SELECT COUNT(*) FROM teams WHERE name = 'SCI-Fi'", default=0) == 0
    right = bare.client.post("/api/register", json={**FORM, "code": "  ORBIT-mart-7 "})  # case and stray spaces do not matter
    assert right.status_code == 200, right.text
    assert "code" not in str(bare.game.db.query("SELECT * FROM registrations"))  # the invite is never stored with a team
    for n in range(40):  # guessing is throttled like registering is
        last = bare.client.post("/api/register", json={**FORM, "name": "Guess %d" % n, "code": "nope-%d" % n})
    assert last.status_code == 429


def test_the_contact_export_is_for_the_admin_only(bare):
    bare.game.set_registration(True)
    bare.client.post("/api/register", json=FORM)
    assert bare.get(bare.staff("judge1"), "/api/admin/export/registrations.csv").status_code == 403
    csv_text = bare.get(bare.staff("admin"), "/api/admin/export/registrations.csv").text
    assert "shyam@example.edu" in csv_text and "REC" in csv_text
    assert bare.get(bare.staff("judge1"), "/api/admin/export/totals.csv").status_code == 200


def test_restoring_a_snapshot_from_an_older_build_keeps_registration_working(bare):
    bare.game.set_registration(True)
    bare.game.snapshot("old")
    path = bare.game.data_dir / "snapshots" / "old.sqlite"
    old = sqlite3.connect(str(path))
    old.executescript("DROP TABLE registrations; DROP TABLE settings;")  # what a snapshot saved before these tables looks like
    old.close()
    bare.game.restore_snapshot("old")
    bare.game.set_registration(True)
    assert bare.client.post("/api/register", json=FORM).status_code == 200


# ------------------------------------------------------------------------------------ lobby
def test_the_lobby_lists_the_zone_with_readiness_and_never_a_role_or_a_contact(world):
    world.game.ship_doctor("T03", {"ok": True, "checks": []})
    body = world.get(world.team("T01"), "/api/lobby").json()
    assert body["zone"] == 1 and body["zone_name"] and body["moderator"] == "mod1"
    assert len(body["roster"]) == 12 and sum(1 for r in body["roster"] if r["ready"]) == 1
    assert [r["id"] for r in body["roster"] if r["you"]] == ["T01"]
    assert body["zones"][0]["teams"] == 12 and body["zones"][0]["ready"] == 1
    assert body["roster"][0]["members"] == ["A", "B"]
    assert not (keys_anywhere(body) & FORBIDDEN), keys_anywhere(body) & FORBIDDEN


def test_the_lobby_looks_the_same_to_an_impostor_and_a_crewmate(world):
    impostor, crew = world.with_role("impostor")[0], world.with_role("crewmate")[0]
    a, b = (world.get(world.team(t), "/api/lobby").json() for t in (impostor, crew))
    assert keys_anywhere(a) == keys_anywhere(b)
    assert [(r["id"], r["name"], r["ready"]) for r in a["roster"]] == [(r["id"], r["name"], r["ready"]) for r in b["roster"]]


def test_a_team_without_a_zone_sees_how_many_have_registered(bare):
    body = bare.get(bare.team("T01"), "/api/lobby").json()
    assert body["zone"] is None and body["roster"] == [] and body["registered"] == 12


def test_the_lobby_counts_down_to_the_scheduled_start_when_there_is_one(world):
    assert world.get(world.team("T01"), "/api/lobby").json()["start_at"] is None
    at = world.game.now() + 600
    assert world.post(world.staff("admin"), "/api/admin/start-time", {"at": at}).json() == {"start_at": at}
    assert world.get(world.team("T01"), "/api/lobby").json()["start_at"] == at
    assert world.post(world.staff("mc"), "/api/admin/start-time", {"at": at}).status_code == 403
    assert world.post(world.staff("admin"), "/api/admin/start-time", {"at": None}).json() == {"start_at": None}
    assert world.post(world.staff("admin"), "/api/admin/start-time", {"at": world.game.now() + 90 * 86400}).status_code == 400


# ------------------------------------------------------------------------------------ voting extras
def test_the_ballot_carries_member_names_turnout_and_the_ejected_without_leaking_anything_else(world):
    world.start(1)
    world.at(1660)
    me = world.with_role("crewmate")[0]
    state = world.get(world.team(me), "/api/state").json()["voting"]
    assert state["turnout"] == {"cast": 0, "eligible": 12}
    assert state["candidates"][0]["members"] == ["A", "B"] and state["ghosts"] == []
    other = next(c["id"] for c in state["candidates"])
    assert world.post(world.team(me), "/api/vote", {"target": other}).status_code == 200
    assert world.get(world.team(me), "/api/state").json()["voting"]["turnout"] == {"cast": 1, "eligible": 12}
    assert not (keys_anywhere(state) & (FORBIDDEN - {"tier"})), keys_anywhere(state) & FORBIDDEN


# ------------------------------------------------------------------------------------ demo sign-in and routes
def test_a_public_demo_signs_a_visitor_into_a_sample_crew_or_impostor_team(tmp_path):
    client, game = demo_app(tmp_path)
    for role in ("crewmate", "impostor"):
        reply = client.post("/api/demo/login", json={"role": role})
        assert reply.status_code == 200, reply.text
        assert game.team(reply.json()["team"]["id"])["role"] == role
        assert "role" not in reply.json()["team"]  # the answer carries no role: the visitor still has to reveal it


def test_a_real_event_has_no_demo_sign_in(world):
    assert world.client.post("/api/demo/login", json={"role": "impostor"}).status_code == 404


@pytest.mark.parametrize("path", ["/register", "/login", "/lobby", "/mission", "/role", "/clues", "/voting", "/leaderboard", "/play/anything"])
def test_every_client_route_is_answered_with_the_app_by_the_python_server(world, path):
    reply = world.client.get(path)
    assert reply.status_code == 200 and "text/html" in reply.headers["content-type"]


# ------------------------------------------------------------------------------------ mission block and the public board
def test_the_mission_block_reports_counts_from_the_teams_own_laptop_and_names_no_bug(world):
    world.start(1)
    me = world.with_role("crewmate")[0]
    world.game.ship_doctor(me, {"ok": True, "checks": []})
    world.game.ship_test_report(me, {"billing": {"passed": 3, "failed": 1}, "reports": {"passed": 2, "failed": 0}})
    mission = world.get(world.team(me), "/api/state").json()["mission"]
    assert mission["tests"]["passed"] == 5 and mission["tests"]["failed"] == 1 and mission["tests"]["modules"]["billing"] == {"passed": 3, "failed": 1}
    assert mission["doctor"]["ok"] is True and mission["attempts"] == 1 and mission["drops"] == 0 and len(mission["brief"]) == 3
    assert not any(word in " ".join(mission["brief"]).lower() for word in ("impostor teams drop", "hidden test name"))


def test_the_public_board_hides_roles_and_the_split_until_the_finale(world):
    world.start(1)
    during = world.client.get("/api/board").json()
    assert during["revealed"] is False and len(during["rows"]) == 12 and during["results"] is None
    hidden = {"role", "fixes", "sabotage", "votes", "ally", "pin", "total", "rank"}
    assert not (keys_anywhere(during["rows"]) & hidden)
    world.at(1800)
    world.game.db.execute("UPDATE event SET status = 'finished' WHERE id = 1")
    world.game.start_finale()
    world.clock.t += 5  # the projector is still turning cards over: a phone must not run ahead of it
    early = world.client.get("/api/board").json()
    assert early["revealed"] is False and early["results"] is None and not (keys_anywhere(early["rows"]) & hidden)
    world.clock.t += 60
    after = world.client.get("/api/board").json()
    assert after["revealed"] is True and {r["role"] for r in after["rows"]} >= {"impostor", "crewmate"} and "fixes" in after["rows"][0]
    assert after["results"]["prizes"]


def test_registration_closes_by_itself_when_round_one_starts_on_a_real_event(world):
    world.game.set_registration(True)
    assert world.client.get("/api/health").json()["registration"] is True
    world.start()
    assert world.client.get("/api/health").json()["registration"] is False
    assert world.get(world.staff("admin"), "/api/admin/overview").json()["registration"]["open"] is False


def test_a_demo_restart_keeps_staff_and_seed_teams_signed_in_but_not_visitors_teams(tmp_path):
    client, game = demo_app(tmp_path, teams=12)
    game.snapshot("fresh")
    seed = client.post("/api/login", json={"code": "T05", "pin": "1005"}).json()["token"]
    staff = client.post("/api/staff/login", json={"username": "admin", "password": "demo"}).json()["token"]
    visitor = client.post("/api/register", json=FORM).json()
    assert game.team(visitor["team"]["id"])
    game.restore_snapshot("fresh", keep_sessions=True)
    assert client.get("/api/state", headers={"Authorization": "Bearer " + seed}).status_code == 200
    assert client.get("/api/admin/overview", headers={"Authorization": "Bearer " + staff}).status_code == 200
    gone = client.get("/api/state", headers={"Authorization": "Bearer " + visitor["token"]})
    assert gone.status_code == 401  # signed out, not stuck on a 404
    again = client.post("/api/register", json={**FORM, "name": "Next Visitor"}).json()
    assert again["team"]["id"] == visitor["team"]["id"] and again["token"] != visitor["token"]  # the code is reused, the old session is not


def test_a_team_that_was_removed_gets_a_401_not_a_404(bare):
    token = bare.team("T03")
    bare.game.remove_team("T03")
    assert bare.client.get("/api/state", headers=token).status_code == 401
