"""HTTP routes. Thin: every rule lives in the game object."""
import gzip
import socket
import threading
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi import Path as UrlPath
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.concurrency import run_in_threadpool

from . import config
from .engine import GameError, number_in
from .guard import client_address

MAX_ID = 2 ** 63 - 1  # the largest number SQLite holds: a longer one in a URL is a 422, not a crash
RowId = Annotated[int, UrlPath(ge=0, le=MAX_ID)]


def lan_address():
    """This machine's address on the venue network."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))
            return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def team_url(request):
    """The address to print on team cards. An admin on the server laptop often has localhost open, which no team laptop can use."""
    url = request.base_url
    if url.hostname in ("localhost", "127.0.0.1", "::1"):
        url = url.replace(hostname=lan_address())
    return str(url).rstrip("/")


def build_router(game, sandbox_mgr=None):
    router = APIRouter(prefix="/api")
    views = ViewCache(game, float(config.env("VIEW_CACHE", "1.0")))

    # ------------------------------------------------------------------------------------ auth
    def session_of(request: Request):
        header = request.headers.get("authorization", "")
        token = header[7:] if header.lower().startswith("bearer ") else None
        found = game.session(token)
        if not found:
            raise GameError("Sign in first.", 401)
        return found

    def team_session(request: Request):
        found = session_of(request)
        if found["kind"] != "team":
            raise GameError("That is a team-only action.", 403)
        if not game.db.one("SELECT 1 FROM teams WHERE id = ?", (found["subject"],)):
            raise GameError("Your team is no longer in this event. Sign in again.", 401)  # a removed team, or a demo that restarted
        return found

    def staff_session(*roles):
        def dependency(request: Request):
            found = session_of(request)
            if found["kind"] != "staff" or (roles and found["role"] not in roles):
                raise GameError("Not allowed for your role.", 403)
            return found
        return dependency

    mod_or_admin = staff_session("moderator", "admin")
    admin_only = staff_session("admin")
    any_staff = staff_session()
    judge_or_admin = staff_session("judge", "admin")
    mc_or_admin = staff_session("mc", "admin")

    def zone_for(session, zone):
        if session["role"] == "admin":
            if not zone:
                raise GameError("Pass ?zone=N as admin.")
            return int(zone)
        return session["zone"]

    # ------------------------------------------------------------------------------------ public
    @router.get("/health")
    def health():
        ev = game.event()
        return {"ok": True, "now": game.now(), "status": ev["status"], "round": ev["round_no"], "runner": game.runner_name,
                "version": game.version, "teams": game.db.scalar("SELECT COUNT(*) FROM teams", default=0), "demo": game.demo,
                **game.public_status()}

    @router.get("/time")
    def server_time():
        return {"now": game.now()}

    @router.get("/board")
    def board():
        return JSONResponse(views.get("board", game.board))

    @router.get("/projector")
    def projector():
        return JSONResponse(views.get("projector", game.projector))

    @router.post("/logout")
    def logout(s=Depends(session_of)):
        game.logout(s["token"])
        return {"ok": True}

    @router.post("/login")
    def login(request: Request, body: dict = Body(...)):
        token, team = game.login_team(body.get("code"), body.get("pin"), client=client_address(request.scope))
        return {"token": token, "team": team}

    @router.post("/register")
    def register(request: Request, body: dict = Body(...)):
        # X-Forwarded-For is only believed behind a proxy that writes it (AMONGUS_TRUST_PROXY): on a LAN any laptop could
        # send a new one with every request and dodge the per-connection registration limit. See guard.py.
        return game.register_team(body, client=client_address(request.scope))

    @router.post("/demo/login")
    def demo_login(body: dict = Body(...)):
        token, team = game.demo_login(body.get("role"))
        return {"token": token, "team": team}

    @router.post("/staff/login")
    def staff_login(body: dict = Body(...)):
        token, info = game.login_staff(body.get("username"), body.get("password"))
        return {"token": token, **info}

    # ------------------------------------------------------------------------------------ team
    @router.get("/state")
    def state(s=Depends(team_session)):
        game.note_team_seen(s["subject"])
        # Two members of a team, and every refetch after a nudge, share one build of the team's state.
        return JSONResponse(views.get(("state", s["subject"]), lambda: game.team_state(s["subject"])))

    @router.post("/security/event")
    def security_event(body: dict = Body(...), s=Depends(team_session)):
        return game.record_security_event(s["subject"], body.get("kind"), body.get("detail", ""))

    @router.get("/inbox")
    def inbox(s=Depends(team_session)):
        return {"rows": game.inbox(s["subject"])}

    @router.get("/evidence")
    def evidence(s=Depends(team_session)):
        return game.vote_evidence(s["subject"])

    @router.get("/uploads")
    def uploads(s=Depends(team_session)):
        return {"rows": game.upload_history(s["subject"])}

    @router.get("/admin/uploads/{team_id}")
    def admin_uploads(team_id: str, s=Depends(judge_or_admin)):
        return {"rows": game.upload_history(team_id.upper())}

    @router.get("/report")
    def report(s=Depends(team_session)):
        return game.team_report(s["subject"])

    @router.get("/lobby")
    def lobby(s=Depends(team_session)):
        return game.lobby(s["subject"])

    @router.post("/role/reveal")
    def reveal(s=Depends(team_session)):
        return game.reveal_role(s["subject"])

    @router.get("/role/sabotage")
    def sabotage_state(s=Depends(team_session)):
        return game.sabotage_state(s["subject"])

    @router.post("/role/sabotage")
    def sabotage(body: dict = Body(...), s=Depends(team_session)):
        return game.submit_sabotage(s["subject"], body.get("patch"), vent=bool(body.get("vent")),
                                    last_stand=bool(body.get("last_stand")), herring=bool(body.get("herring")))

    @router.post("/role/wildcard")
    def wildcard(body: dict = Body(...), s=Depends(team_session)):
        return game.submit_wildcard(s["subject"], str(body.get("diff", "")), str(body.get("note", "")))

    @router.post("/role/smear")
    def smear(body: dict = Body(...), s=Depends(team_session)):
        return game.smear_tip(s["subject"], body.get("target"), body.get("text", ""))

    @router.get("/role/backchannel")
    def backchannel(s=Depends(team_session)):
        return game.backchannel_inbox(s["subject"])

    @router.post("/role/backchannel")
    def backchannel_send(body: dict = Body(...), s=Depends(team_session)):
        return game.send_backchannel(s["subject"], body.get("text", ""))

    # (POST /api/role/detective removed — only Crewmates and Impostors remain)

    @router.get("/tools/scan")
    def scan(s=Depends(team_session)):
        return game.ship_scan(s["subject"])

    @router.post("/tools/hint")
    def hint(s=Depends(team_session)):
        return game.use_hint(s["subject"])

    @router.post("/tools/revert")
    def revert(body: dict = Body(...), s=Depends(team_session)):
        return game.use_revert(s["subject"], body.get("file"))

    @router.post("/tools/buzzer")
    def buzzer(s=Depends(team_session)):
        return game.press_buzzer(s["subject"])

    @router.post("/vote")
    def vote(body: dict = Body(...), s=Depends(team_session)):
        return game.cast_vote(s["subject"], body.get("target"), body.get("module"), body.get("window"))

    @router.post("/whisper")
    def whisper(body: dict = Body(...), s=Depends(team_session)):
        game.post_whisper(s["subject"], body.get("text", ""))
        return {"ok": True}

    @router.post("/dispute")
    def dispute(body: dict = Body(...), s=Depends(team_session)):
        game.raise_dispute(s["subject"], body.get("text", ""))
        return {"ok": True}

    # ------------------------------------------------------------------------------------ ship
    @router.get("/ship/config")
    def ship_config(s=Depends(team_session)):
        return game.ship_config(s["subject"])

    @router.get("/ship/status")
    def ship_status(s=Depends(team_session)):
        return game.ship_status(s["subject"])

    @router.get("/ship/release")
    def ship_release(s=Depends(team_session)):
        number, data = game.ship_release(s["subject"])
        return Response(content=data, media_type="application/zip", headers={"X-Round": str(number)})

    @router.get("/ship/pending")
    def ship_pending(s=Depends(team_session)):
        return {"patches": game.ship_pending(s["subject"]), "now": game.now()}

    @router.post("/ship/applied")
    def ship_applied(body: dict = Body(...), s=Depends(team_session)):
        game.ship_report_patch(s["subject"], body.get("event"), body.get("status"), body.get("detail", ""))
        return {"ok": True}

    @router.post("/ship/test-report")
    def ship_test_report(body: dict = Body(...), s=Depends(team_session)):
        game.ship_test_report(s["subject"], body.get("modules"))
        return {"ok": True}

    @router.post("/ship/doctor")
    def ship_doctor(body: dict = Body(...), s=Depends(team_session)):
        game.ship_doctor(s["subject"], body)
        return {"ok": True}

    @router.post("/ship/event")
    def ship_event(body: dict = Body(...), s=Depends(team_session)):
        game.ship_event(s["subject"], body.get("kind", "event"), body.get("data"))
        return {"ok": True}

    @router.post("/ship/submit")
    async def ship_submit(request: Request, kind: str = "manual", s=Depends(team_session)):
        data = await request.body()
        return await run_in_threadpool(game.ship_submit, s["subject"], data, kind if kind in ("manual", "final") else "manual")

    @router.post("/ship/reactor-check")
    async def ship_reactor(request: Request, s=Depends(team_session)):
        data = await request.body()
        return await run_in_threadpool(game.ship_reactor_check, s["subject"], data)

    @router.get("/ship/submission/{submission_id}")
    def ship_submission(submission_id: RowId, s=Depends(team_session)):
        return game.submission_status(s["subject"], submission_id)

    # ------------------------------------------------------------------------------------ browser workspace
    @router.get("/workspace")
    def workspace(s=Depends(team_session)):
        return JSONResponse(game.ws_view(s["subject"]))

    @router.post("/workspace/open")
    def workspace_open(body: dict = Body(default={}), s=Depends(team_session)):
        language = body.get("language") if isinstance(body, dict) else None
        return JSONResponse(game.ws_open(s["subject"], str(language) if language else None))

    def run_response(job):
        return JSONResponse(job, status_code=200 if job["status"] == "ready" else 202)

    @router.post("/workspace/run")
    async def workspace_run(queue: bool = False, body: dict = Body(default={}), s=Depends(team_session)):
        if queue:
            return run_response(await run_in_threadpool(game.ws_queue_run, s["subject"], body))
        return await game.ws_run_async(s["subject"])

    @router.get("/workspace/run/{ticket}")
    def workspace_run_status(ticket: str, s=Depends(team_session)):
        return run_response(game.ws_run_status(s["subject"], ticket))

    @router.get("/workspace/kit")
    def workspace_kit(request: Request, language: str = "", round: int | None = None, s=Depends(team_session)):
        kit = game.ws_kit(language or None)
        if round is not None and round != kit["round"]:
            raise GameError("The round changed. Open the current workspace for its tests.", 409)
        tag = '"%s"' % kit["etag"]
        headers = {"ETag": tag, "Cache-Control": "private, max-age=600"}
        if request.headers.get("if-none-match") == tag:
            return Response(status_code=304, headers=headers)
        return JSONResponse(kit, headers=headers)

    @router.put("/workspace/file")
    def workspace_save(body: dict = Body(...), s=Depends(team_session)):
        return game.ws_save(s["subject"], body.get("path"), body.get("content"), body.get("base_version"), expected=body)

    @router.post("/workspace/test-report")
    def workspace_report(body: dict = Body(...), s=Depends(team_session)):
        return game.ws_report(s["subject"], body.get("modules"))

    @router.post("/workspace/submit")
    def workspace_submit(body: dict = Body(default={}), s=Depends(team_session)):
        return game.ws_submit(s["subject"], expected=body)

    @router.post("/workspace/reactor")
    def workspace_reactor(s=Depends(team_session)):
        return game.ws_reactor(s["subject"])

    # ------------------------------------------------------------------------------------ moderator
    @router.get("/mod/overview")
    def mod_overview(zone: int = Query(0, ge=0, le=MAX_ID), s=Depends(mod_or_admin)):
        number = zone_for(s, zone)
        return JSONResponse(views.get(("mod", number), lambda: game.mod_overview(number)))

    @router.post("/mod/clue/{clue_id}/{action}")
    def mod_clue(clue_id: RowId, action: str, s=Depends(mod_or_admin)):
        if action not in ("approve", "reroll"):
            raise GameError("Unknown action.", 404)
        game.review_clue(clue_id, action == "approve", s["subject"], None if s["role"] == "admin" else s["zone"])
        return {"ok": True}

    @router.post("/mod/wildcard/{event_id}/{action}")
    def mod_wildcard(event_id: RowId, action: str, s=Depends(mod_or_admin)):
        if action not in ("approve", "reject"):
            raise GameError("Unknown action.", 404)
        return game.review_wildcard(event_id, action == "approve", s["subject"], None if s["role"] == "admin" else s["zone"])

    @router.post("/mod/ejection/{action}")
    def mod_ejection(action: str, zone: int = Query(0, ge=0, le=MAX_ID), s=Depends(mod_or_admin)):
        if action not in ("confirm", "cancel"):
            raise GameError("Unknown action.", 404)
        game.confirm_ejection(zone_for(s, zone), s["subject"], cancel=action == "cancel")
        return {"ok": True}

    @router.post("/mod/whisper/{whisper_id}/{action}")
    def mod_whisper(whisper_id: RowId, action: str, s=Depends(mod_or_admin)):
        if action not in ("publish", "reject"):
            raise GameError("Unknown action.", 404)
        game.review_whisper(whisper_id, action == "publish", s["subject"], None if s["role"] == "admin" else s["zone"])
        return {"ok": True}

    @router.post("/mod/conflict")
    def mod_conflict(body: dict = Body(...), s=Depends(mod_or_admin)):
        game.resolve_conflict(number_in(body.get("event"), "The patch number", whole=True), body.get("team"), s["subject"], None if s["role"] == "admin" else s["zone"])
        return {"ok": True}

    @router.post("/mod/free-hint")
    def mod_free_hint(body: dict = Body(...), zone: int = Query(0, ge=0, le=MAX_ID), s=Depends(mod_or_admin)):
        return game.grant_moderator_hint(body.get("team"), s["subject"], zone_for(s, zone))

    @router.post("/mod/dispute")
    def mod_dispute(body: dict = Body(...), zone: int = Query(0, ge=0, le=MAX_ID), s=Depends(mod_or_admin)):
        team_id = body.get("team") or None
        if team_id and s["role"] != "admin" and game.team(team_id)["zone"] != s["zone"]:
            raise GameError("That team belongs to another zone.", 403)
        game.raise_dispute(team_id, body.get("text", ""), actor=s["subject"], zone=zone_for(s, zone))
        return {"ok": True}

    @router.post("/staff/dispute/{dispute_id}/rule")
    def rule_dispute(dispute_id: RowId, body: dict = Body(...), s=Depends(judge_or_admin)):
        game.rule_dispute(dispute_id, body.get("ruling", ""), s["subject"])
        return {"ok": True}

    # ------------------------------------------------------------------------------------ MC and admin
    @router.post("/admin/chaos")
    def admin_chaos(s=Depends(mc_or_admin)):
        return {"card": game.announce_chaos(s["subject"])}

    @router.post("/admin/reveal")
    def admin_reveal(s=Depends(mc_or_admin)):
        game.open_reveal(s["subject"])
        return {"ok": True}

    @router.post("/admin/finale")
    def admin_finale(body: dict = Body(default={}), s=Depends(mc_or_admin)):
        game.start_finale(s["subject"], early=body.get("early") is True)
        return {"ok": True}

    @router.post("/admin/finale/{action}")
    def admin_finale_control(action: str, s=Depends(mc_or_admin)):
        game.finale_control(action, s["subject"])
        return {"ok": True}

    @router.post("/admin/notice")
    def admin_notice(body: dict = Body(...), s=Depends(mc_or_admin)):
        game.set_notice(body.get("text", ""), s["subject"])
        return {"ok": True}

    @router.get("/admin/overview")
    def admin_overview(s=Depends(admin_only)):
        return JSONResponse(views.get("admin", game.admin_overview))

    @router.get("/admin/preflight")
    def admin_preflight(s=Depends(admin_only)):
        return game.preflight()

    @router.post("/admin/preflight/selftest")
    def admin_selftest(s=Depends(admin_only)):
        return game.scorer_selftest()

    @router.post("/admin/round/{action}")
    def admin_round(action: str, body: dict = Body(default={}), s=Depends(admin_only)):
        actor = s["subject"]
        if action == "start":
            game.start_round(number_in(body.get("round") or game.event()["round_no"] + 1, "The round", whole=True), actor)
        elif action == "pause":
            game.pause(actor)
        elif action == "resume":
            game.resume(actor)
        elif action == "scale":
            game.set_scale(body.get("scale"), actor)
        elif action == "skip":
            game.skip_to(body.get("rt", 0), actor)
        else:
            raise GameError("Unknown action.", 404)
        return {"ok": True}

    @router.post("/admin/roles/assign")
    def admin_assign(body: dict = Body(default={}), s=Depends(admin_only)):
        if body.get("detectives") not in (None, "", 0, "0"):
            raise GameError("The Detective role has been removed. Only Crewmates and Impostors are assigned.")
        return game.assign_roles(body.get("seed") or None, body.get("zones"), body.get("impostors"), s["subject"],
                                 preserve_zones=bool(body.get("preserve_zones")))

    @router.post("/admin/roles/preview")
    def admin_preview(body: dict = Body(default={}), s=Depends(admin_only)):
        if body.get("detectives") not in (None, "", 0, "0"):
            raise GameError("The Detective role has been removed. Only Crewmates and Impostors are assigned.")
        return game.preview_roles(body.get("zones"), body.get("impostors"), preserve_zones=bool(body.get("preserve_zones")))

    @router.post("/admin/teams/{team_id}/verify")
    def admin_verify_team(team_id: str, body: dict = Body(default={}), s=Depends(admin_only)):
        return game.set_team_verified(team_id, body.get("verified", True), s["subject"])

    @router.post("/admin/teams/{team_id}/checkin")
    def admin_checkin_team(team_id: str, body: dict = Body(default={}), s=Depends(admin_only)):
        return game.set_team_checked_in(team_id, body.get("checked_in", True), s["subject"])

    @router.post("/admin/teams/{team_id}/tier")
    def admin_team_tier(team_id: str, body: dict = Body(...), s=Depends(admin_only)):
        return game.set_team_tier(team_id, body.get("tier"), s["subject"])

    @router.post("/admin/teams/{team_id}/zone")
    def admin_team_zone(team_id: str, body: dict = Body(...), s=Depends(admin_only)):
        return game.set_team_zone(team_id, body.get("zone"), s["subject"])

    @router.get("/admin/sandbox/status")
    def admin_sandbox_status(s=Depends(admin_only)):
        if not sandbox_mgr:
            raise GameError("Sandbox manager is unavailable.", 503)
        return sandbox_mgr.status()

    @router.get("/admin/security")
    def admin_security(limit: int = Query(250, ge=1, le=500), s=Depends(admin_only)):
        return game.security_overview(limit=limit)

    @router.post("/admin/security/{event_id}/dismiss")
    def admin_security_dismiss(event_id: RowId, s=Depends(admin_only)):
        return game.dismiss_security_event(event_id, s["subject"])

    @router.post("/admin/sandbox/seed")
    def admin_sandbox_seed(body: dict = Body(default={}), s=Depends(admin_only)):
        if not sandbox_mgr:
            raise GameError("Sandbox manager is unavailable.", 503)
        return sandbox_mgr.seed(body.get("teams", 24), body.get("zones"), body.get("seed", "sandbox"))

    @router.post("/admin/sandbox/reset")
    def admin_sandbox_reset(s=Depends(admin_only)):
        if not sandbox_mgr:
            raise GameError("Sandbox manager is unavailable.", 503)
        return sandbox_mgr.reset()

    @router.post("/admin/teams")
    def admin_teams(body: dict = Body(...), s=Depends(admin_only)):
        made = []
        rows = body.get("teams", [])
        if not isinstance(rows, list) or not all(isinstance(row, dict) and "id" in row and "name" in row for row in rows):
            raise GameError("Send teams as a list, each with an id and a name.")
        for row in rows:
            team_id, pin = game.add_team(row["id"], row["name"], row.get("members", []), row.get("contact", ""), row.get("tier", "intermediate"), row.get("pin"), row.get("seat", ""))
            made.append({"id": team_id, "pin": pin, "zone": game.team(team_id)["zone"]})
        return {"teams": made}

    @router.post("/admin/teams/withdraw")
    def admin_withdraw(body: dict = Body(...), s=Depends(admin_only)):
        return game.withdraw_team(body.get("id"), body.get("reason"), s["subject"])

    @router.post("/admin/teams/reinstate")
    def admin_reinstate(body: dict = Body(...), s=Depends(admin_only)):
        return game.reinstate_team(body.get("id"), s["subject"])

    @router.post("/admin/teams/remove")
    def admin_remove_team(body: dict = Body(...), s=Depends(admin_only)):
        return game.remove_team(body.get("id"), s["subject"])

    @router.post("/admin/adjust")
    def admin_adjust(body: dict = Body(...), s=Depends(judge_or_admin)):
        game.adjust_score(body.get("team"), body.get("points"), body.get("reason", ""), s["subject"], body.get("category", "adjust"))
        return {"ok": True}
    @router.post("/admin/incidents")
    def admin_incident(body: dict = Body(...), s=Depends(judge_or_admin)):
        return game.record_incident(
            body.get("team"),
            body.get("description", ""),
            s["subject"],
            body.get("penalty_points"),
            body.get("suspension_rounds"),
        )
    @router.post("/admin/override")
    def admin_override(body: dict = Body(...), s=Depends(judge_or_admin)):
        game.override_test(number_in(body.get("round"), "The round", whole=True), body.get("team") or None, body.get("test"), bool(body.get("pass")), body.get("reason", ""), s["subject"])
        return {"ok": True}

    @router.post("/admin/submission/{submission_id}/accept")
    def admin_accept(submission_id: RowId, s=Depends(judge_or_admin)):
        game.accept_late(submission_id, s["subject"])
        return {"ok": True}

    @router.post("/admin/snapshot")
    def admin_snapshot(body: dict = Body(default={}), s=Depends(admin_only)):
        return {"name": game.snapshot(body.get("name") or "event")}

    @router.post("/admin/restore")
    def admin_restore(body: dict = Body(...), s=Depends(admin_only)):
        game.restore_snapshot(body.get("name") or "event")
        return {"ok": True}

    @router.get("/admin/audit")
    def admin_audit(limit: int = Query(200, ge=0, le=MAX_ID), s=Depends(judge_or_admin)):
        return {"rows": game.db.query("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (min(limit, 1000),))}

    @router.get("/admin/audit/verify")
    def admin_audit_verify(limit: int = Query(0, ge=0, le=MAX_ID), s=Depends(judge_or_admin)):
        return game.db.verify_audit_chain(limit=limit or None)

    @router.get("/admin/disputes")
    def admin_disputes(s=Depends(judge_or_admin)):
        return {"disputes": game.db.query("SELECT * FROM disputes ORDER BY id DESC LIMIT 60"), "flagged": game.flagged_submissions(),
                "late": game.uploads_to_review()}

    @router.get("/admin/results")
    def admin_results(s=Depends(any_staff)):
        # who is likely to win names the Impostors: before the finale only the admin and the judges, who set the prizes, see it
        if s["role"] not in ("admin", "judge") and not game.event()["finale_at"]:
            raise GameError("Results open with the finale.", 403)
        return game.results()

    @router.post("/admin/registration")
    def admin_registration(body: dict = Body(...), s=Depends(admin_only)):
        return {"open": game.set_registration(bool(body.get("open")), s["subject"])}

    @router.post("/admin/start-time")
    def admin_start_time(body: dict = Body(...), s=Depends(admin_only)):
        return {"start_at": game.set_start_time(body.get("at"), s["subject"])}

    @router.get("/admin/export/{kind}.csv")
    def admin_export(kind: str, s=Depends(judge_or_admin)):
        if kind == "registrations" and s["role"] != "admin":
            raise GameError("Contact details are for the admin only.", 403)  # judges may export scores, never e-mail addresses
        text = game.export_csv(kind)
        if text is None:
            raise GameError("Unknown export.", 404)
        return PlainTextResponse(text, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=%s.csv" % kind})

    @router.get("/admin/cards")
    def admin_cards(request: Request, s=Depends(admin_only)):
        return HTMLResponse(game.cards_html(team_url(request)))

    return router


class ViewCache:
    """Reuse a read model for a moment, as long as the game state version has not moved.

    Every portal refetches within about half a second of each nudge, and a team's two members fetch the same state, so
    most builds repeat work that was done a few milliseconds earlier. A build is reused only while the state version is
    unchanged (every action and phase change bumps it) and for at most `ttl` seconds, so a clock-driven detail that
    does not bump the version (the vote form opening, a huddle ending) is never more than `ttl` seconds late. The
    portal's own fallback poll is 4 s. `now` is always fresh, because the portals set their clocks from it.
    AMONGUS_VIEW_CACHE=0 switches it off.
    """

    def __init__(self, game, ttl):
        self.game, self.ttl = game, ttl
        self.entries = {}

    def _fresh(self, key):
        version, stamp = self.game.version, self.game.now()
        hit = self.entries.get(key)
        return hit[2] if hit and hit[0] == version and 0 <= stamp - hit[1] < self.ttl else None

    def get(self, key, build):
        if self.ttl <= 0:
            return build()
        value = self._fresh(key)
        if value is None:
            # One SQLite connection serves every screen. Keep a view's short reads together
            # instead of passing the connection between dozens of threads after every SELECT.
            # A second request for the same key can reuse the first build once it has the lock.
            with self.game.db.lock:
                value = self._fresh(key)  # someone may have built it while this request waited
                if value is None:
                    version, stamp = self.game.version, self.game.now()
                    value = build()
                    # stored under the version read before the build, so a change during the build forces a rebuild
                    self.entries[key] = (version, stamp, value)
        return {**value, "now": self.game.now()} if isinstance(value, dict) and "now" in value else value


def install_error_handlers(app):
    @app.exception_handler(GameError)
    async def game_error(_request, error: GameError):
        retry = error.data.get("retry_in")
        headers = {"Retry-After": str(int(retry))} if retry and error.status in (429, 503) else None
        return JSONResponse({"error": error.message, **error.data}, status_code=error.status, headers=headers)


COMPRESSIBLE = {".wasm", ".mjs", ".js", ".css", ".json", ".svg", ".html", ".txt", ".map"}
_gzipped, _gzip_lock = {}, threading.Lock()


def _compressed(target: Path):
    """gzip of a static file, made once and kept: 70 laptops fetching the 10 MB WebAssembly runtime at round start must not make the
    server compress it 70 times (the file shrinks to about a third, which is what keeps a venue LAN calm)."""
    stat = target.stat()
    key = (str(target), stat.st_mtime_ns, stat.st_size)
    found = _gzipped.get(key)
    if found is None:
        with _gzip_lock:
            found = _gzipped.get(key)
            if found is None:
                if len(_gzipped) > 64:  # a rebuilt portal leaves old entries behind: start over rather than grow
                    _gzipped.clear()
                found = _gzipped[key] = gzip.compress(target.read_bytes(), compresslevel=6, mtime=0)
    return found


def spa_response(dist: Path, path: str, accept_encoding: str = ""):
    """Serve the built portal, falling back to index.html for client-side routes."""
    try:
        target = (dist / path).resolve()
        found = bool(path) and target.is_file() and dist.resolve() in target.parents
    except (OSError, ValueError):  # a name the filesystem cannot hold: too long, or with a NUL in it
        found = False
    if found:
        # hashed build files and the version-named runtime folder never change; the scene art may be replaced, so it is cached for a day only
        immutable = path.startswith(("assets/", "runtime/"))
        headers = {"Cache-Control": "public, max-age=31536000, immutable" if immutable else "public, max-age=86400"}
        if target.suffix in COMPRESSIBLE and target.stat().st_size > 1024:
            headers["Vary"] = "Accept-Encoding"
            if "gzip" in accept_encoding.lower():
                headers["Content-Encoding"] = "gzip"
                return Response(content=_compressed(target), media_type=_mime(target.suffix), headers=headers)
        return Response(content=target.read_bytes(), media_type=_mime(target.suffix), headers=headers)
    index = dist / "index.html"
    if index.exists():
        return HTMLResponse(index.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Among Us Live</h1><p>The portal is not built yet. Run <code>make ui</code> (needs Node), "
                        "or use the API under <code>/api</code>.</p>", status_code=200)


def _mime(suffix):
    return {".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm", ".zip": "application/zip", ".whl": "application/zip",
            ".css": "text/css", ".html": "text/html", ".svg": "image/svg+xml", ".png": "image/png",
            ".ico": "image/x-icon", ".json": "application/json", ".woff2": "font/woff2", ".woff": "font/woff", ".map": "application/json", ".txt": "text/plain",
            ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".avif": "image/avif"}.get(suffix, "application/octet-stream")


__all__ = ["build_router", "install_error_handlers", "spa_response", "config"]
