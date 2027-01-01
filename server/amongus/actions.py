"""Everything a team or a staff member can DO. Mixed into Game."""
import hashlib
import random
from pathlib import Path

from . import config
from .clock import next_window, window_label
from .db import dumps, loads
from .engine import CREW, MODULES, GameError, atomic, number_in
from .rules import vet as vet_rules
from .rules.clues import level_for_heat
from .sandbox import SubmissionError, inspect_zip


class ActionsMixin:
    # ------------------------------------------------------------------------------------ helpers
    def _running(self):
        ev = self.event()
        if ev["status"] != "running":
            raise GameError("No round is running right now.", 409)
        return ev, self.rt(ev)

    def _in_play(self, team_id):
        team = self.team(team_id)
        if team["status"] == "suspended":
            raise GameError("This team is temporarily suspended.", 403)
        if team["status"] == "withdrawn":
            raise GameError("This team has been withdrawn.", 403)
        if team["status"] != "active":
            raise GameError("Ejected teams are ghosts: no sabotage, no votes and no patches.", 403)
        return team

    def _uses(self, team_id, kind, round_no=None):
        if round_no is None:
            return self.db.scalar("SELECT COUNT(*) FROM tokens WHERE team_id = ? AND kind = ?", (team_id, kind), default=0)
        return self.db.scalar("SELECT COUNT(*) FROM tokens WHERE team_id = ? AND kind = ? AND round_no = ?", (team_id, kind, round_no), default=0)

    def _use(self, team_id, kind, round_no, data=None):
        self.db.execute("INSERT INTO tokens (team_id, kind, round_no, at, data) VALUES (?, ?, ?, ?, ?)",
                        (team_id, kind, round_no, self.now(), dumps(data) if data is not None else None))

    # ------------------------------------------------------------------------------------ role reveal
    def reveal_role(self, team_id):
        ev = self.event()
        if not ev["roles_sealed"]:
            raise GameError("Roles have not been assigned yet.", 409)
        if not ev["reveal_open"]:
            raise GameError("The MC has not opened the role reveal yet.", 409)
        team = self.team(team_id)
        self.db.audit(team_id, "role_reveal")
        ally = None
        if team["role"] == "impostor" and team["ally"]:
            other = self._ally_of(team)
            ally = {"id": other["id"], "name": other["name"]} if other else None
        out = {"role": team["role"], "ally": ally}
        if team["role"] == "detective":
            out["asked"] = self.detective_answers(team_id)
        return out

    def open_reveal(self, actor="admin"):
        self.db.execute("UPDATE event SET reveal_open = 1 WHERE id = 1")
        self.db.audit(actor, "role_reveal_opened")
        self.touch()

    # ------------------------------------------------------------------------------------ sabotage
    def _budget_used(self, team_id, number):
        return self.db.scalar("SELECT COALESCE(SUM(budget_cost), 0) FROM sabotage_events WHERE round_no = ? AND team_id = ? AND status IN ('pending_approval', 'queued', 'released')",
                              (number, team_id), default=0)

    def _last_sabotage_rt(self, team_id, number):
        return self.db.scalar("SELECT MAX(queued_rt) FROM sabotage_events WHERE round_no = ? AND team_id = ? AND budget_cost > 0 AND status != 'rejected'",
                              (number, team_id))

    def sabotage_state(self, team_id):
        team = self.team(team_id)
        if team["role"] != "impostor":
            raise GameError("No access.", 403)
        ev = self.event()
        number = ev["round_no"]
        rt = self.rt(ev) if ev["status"] == "running" else 0
        if not number or not self.pack.round(number):
            return {"open": False, "reason": "No round is running."}
        budget_used = self._budget_used(team_id, number)
        last = self._last_sabotage_rt(team_id, number)
        cooldown = max(0, int(config.SABOTAGE_COOLDOWN - (rt - last))) if last is not None else 0
        nxt = next_window(rt)
        reactor_used = self._uses(team_id, "reactor") > 0
        why = None
        if ev["status"] != "running":
            why = "No round is running."
        elif team["status"] != "active":
            why = "Ejected teams cannot sabotage."
        elif nxt is None:
            why = "No drop windows are left this round."
        elif budget_used >= config.SABOTAGE_BUDGET:
            why = "Sabotage budget spent."
        elif cooldown:
            why = "Cooling down."
        menu = []
        for entry in self.pack.menu(number) + self.pack.cascades(number):
            locked = None
            if entry["tier"] == "critical" and (number not in config.REACTOR_ROUNDS or reactor_used):
                locked = "Reactor Meltdown can be used once per team, in rounds 3 to 5."
            menu.append({"id": entry["id"], "tier": entry["tier"], "module": entry["module"], "title": entry["title"],
                         "points": config.TIER_POINTS[entry["tier"]] * (config.CASCADE_SCALE if entry.get("modules") else 1), "cascade": bool(entry.get("modules")), "heat": config.TIER_HEAT[entry["tier"]],
                         "visible": entry["visible"], "locked": locked})
        events = self.db.query("SELECT id, kind, patch_id, tier, status, window, module, title, release_rt, heat FROM sabotage_events WHERE round_no = ? AND team_id = ? ORDER BY id", (number, team_id))
        heat = self.heat_totals(number).get(team_id, 0)
        last_stand_available = (
            ev["status"] == "running"
            and not ev["paused_at"]
            and team["status"] == "active"
            and nxt is not None
            and number == config.LAST_STAND_ROUND
            and self._uses(team_id, "last_stand") == 0
        )
        return {
            "open": why is None, "reason": why, "round": number,
            "budget": {"used": budget_used, "total": config.SABOTAGE_BUDGET},
            "cooldown": cooldown, "next_window": {"number": nxt[0], "at": nxt[1], "label": window_label(nxt[0])} if nxt else None,
            "menu": menu,
            "herrings": [{"id": h["id"], "module": h["module"], "title": h["title"]} for h in self.pack.herrings(number)],
            "wildcard": {"used": self._wildcard_event(team_id) is not None, "limit": config.WILDCARD_MAX_LINES},
            "vent_used": self._uses(team_id, "vent") > 0,
            "reactor_used": reactor_used,
            "last_stand": {"round": config.LAST_STAND_ROUND, "available": last_stand_available},
            "smear": {"used": self._uses(team_id, "smear") > 0, "cost": config.SMEAR_COST},
            "heat": {"total": heat, "level": level_for_heat(heat) if heat else 0},
            "queue": events,
        }

    def _wildcard_event(self, team_id):
        return self.db.one("SELECT * FROM sabotage_events WHERE team_id = ? AND kind = 'wildcard' AND status IN ('pending_approval', 'queued', 'released') ORDER BY id DESC LIMIT 1", (team_id,))

    def _gate(self, team_id, free=False):
        ev, rt = self._running()
        team = self.team(team_id)
        if team["role"] != "impostor":
            raise GameError("No access.", 403)
        if team["status"] != "active":
            raise GameError("Ejected teams cannot sabotage.", 403)
        if ev["paused_at"]:
            raise GameError("The clock is paused.", 409)
        number = ev["round_no"]
        window = next_window(rt)
        if window is None:
            raise GameError("No drop windows are left this round.", 409)
        if not free:
            if self._budget_used(team_id, number) >= config.SABOTAGE_BUDGET:
                raise GameError("Your sabotage budget is spent (%d per round)." % config.SABOTAGE_BUDGET, 409)
            last = self._last_sabotage_rt(team_id, number)
            if last is not None and rt - last < config.SABOTAGE_COOLDOWN:
                raise GameError("Cooling down: %d s left." % int(config.SABOTAGE_COOLDOWN - (rt - last)), 409)
        return team, number, rt, window

    def _insert_event(self, **fields):
        columns = ", ".join(fields)
        marks = ", ".join("?" for _ in fields)
        cursor = self.db.execute("INSERT INTO sabotage_events (%s) VALUES (%s)" % (columns, marks), tuple(fields.values()))
        return cursor.lastrowid

    @atomic  # the budget, the cooldown and the drop window are read and used in one step, so two teammates cannot both spend the last one
    def submit_sabotage(self, team_id, patch_id, vent=False, last_stand=False, herring=False):
        team, number, rt, (window, release_at) = self._gate(team_id, free=last_stand)
        kind_name, entry = self.pack.find(number, patch_id)
        if entry is None:
            raise GameError("That patch is not on this round's menu.", 404)
        if herring != (kind_name == "herring"):
            raise GameError("That is not a red herring." if herring else "Red herrings are picked from their own list.")
        with self.db.tx():
            if kind_name == "herring":
                event = dict(kind="red_herring", tier=None, heat=0, detect="[]", visible_from_round=999, budget_cost=config.RED_HERRING_COST)
            else:
                tier = entry["tier"]
                event = dict(kind="sabotage", tier=tier, heat=config.TIER_HEAT[tier], detect=dumps(entry["detect"]),
                             visible_from_round=number, budget_cost=1, points_scale=config.CASCADE_SCALE if kind_name == "cascade" else 1.0)
                if tier == "critical":
                    if number not in config.REACTOR_ROUNDS and not last_stand:
                        raise GameError("Reactor Meltdown unlocks in round 3.", 409)
                    if not last_stand and self._uses(team_id, "reactor") > 0:
                        raise GameError("You have already used your Reactor Meltdown.", 409)
                    event["kind"] = "reactor"
                    if not last_stand:
                        self._use(team_id, "reactor", number)
                elif last_stand:
                    raise GameError("Last Stand is a free Critical patch.")
                if vent:
                    if tier == "critical":
                        raise GameError("A Reactor Meltdown cannot be vented: its alarm is public.")
                    if self._uses(team_id, "vent") > 0:
                        raise GameError("You have already used your Vent.", 409)
                    self._use(team_id, "vent", number)
                    event.update(kind="vent", visible_from_round=number + config.VENT_ROUND_DELAY)
                if last_stand:
                    if number != config.LAST_STAND_ROUND or self._uses(team_id, "last_stand") > 0:
                        raise GameError("Last Stand is not available.", 409)
                    self._use(team_id, "last_stand", number)
                    event.update(heat=0, budget_cost=0, last_stand=1)
            event_id = self._insert_event(
                round_no=number, zone=team["zone"], team_id=team_id, patch_id=patch_id, module=entry["module"],
                pattern=entry.get("pattern"), title=entry["title"], window=window, status="queued", queued_at=self.now(),
                queued_rt=rt, release_rt=release_at, sha256=entry["sha256"], **event)
            self.db.audit(team_id, "sabotage_queued", patch_id, {"event": event_id, "window": window, "kind": event["kind"]})
        self.touch()
        return {"event": event_id, "window": window, "label": window_label(window), "drops_in": max(0, int(release_at - rt))}

    def submit_wildcard(self, team_id, diff_text, note=""):
        if not self.allow_uploads:
            raise GameError("Wildcards run code during the vet, so they are switched off on this public demo.", 403)
        team, number, rt, _window = self._gate(team_id)
        if self._wildcard_event(team_id):
            raise GameError("You already have a wildcard in play. One per team per game.", 409)
        report = vet_rules.vet_diff(diff_text, self.pack.editable)
        if not report["ok"]:
            raise GameError("Vet failed: " + "; ".join(report["reasons"]))
        dynamic = self.vetter(number, diff_text) if self.vetter else {"ok": True, "detectors": [], "reasons": []}
        if not dynamic["ok"]:
            raise GameError("Vet failed: " + "; ".join(dynamic["reasons"]))
        sha = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
        module = Path(report["files"][0]).stem if report["files"] else None
        with self.db.tx():
            # the vet takes seconds: a teammate may have queued something, or the last window or the round may have gone, meanwhile
            _team, now_number, rt, _window = self._gate(team_id)
            if self._wildcard_event(team_id):
                raise GameError("You already have a wildcard in play. One per team per game.", 409)
            if now_number != number:
                raise GameError("The round changed while your patch was being checked.", 409)
            event_id = self._insert_event(
                round_no=number, zone=team["zone"], team_id=team_id, patch_id="WILDCARD", kind="wildcard", tier=config.WILDCARD_TIER,
                heat=config.TIER_HEAT[config.WILDCARD_TIER], module=module, pattern="custom", title=(note or "Wildcard patch")[:120],
                window=None, status="pending_approval", queued_at=self.now(), queued_rt=rt, visible_from_round=number,
                detect=dumps(dynamic["detectors"]), sha256=sha, diff=diff_text, budget_cost=1,
                meta=dumps({"vet": report, "lines": report["lines"]}))
            self.db.audit(team_id, "wildcard_submitted", str(event_id), {"lines": report["lines"], "files": report["files"]})
        self.touch()
        return {"event": event_id, "status": "pending_approval", "lines": report["lines"]}

    @atomic
    def review_wildcard(self, event_id, approve, actor, zone=None):
        event = self.db.one("SELECT * FROM sabotage_events WHERE id = ? AND kind = 'wildcard'", (event_id,))
        if not event or event["status"] != "pending_approval":
            raise GameError("No wildcard waiting for approval.", 404)
        if zone is not None and event["zone"] != zone:
            raise GameError("That wildcard belongs to another zone.", 403)
        if not approve:
            self.db.execute("UPDATE sabotage_events SET status = 'rejected' WHERE id = ?", (event_id,))
            self.db.audit(actor, "wildcard_rejected", str(event_id))
            self.touch()
            return {"status": "rejected"}
        ev, rt = self._running()
        window = next_window(rt)
        if window is None or ev["round_no"] != event["round_no"]:
            raise GameError("Too late: no drop windows are left this round.", 409)
        self.db.execute("UPDATE sabotage_events SET status = 'queued', window = ?, release_rt = ? WHERE id = ?",
                        (window[0], window[1], event_id))
        self.db.audit(actor, "wildcard_approved", str(event_id), {"window": window[0], "sha256": event["sha256"]})
        self.touch()
        return {"status": "queued", "window": window[0]}

    @atomic
    def smear_tip(self, team_id, target, text):
        team, number, _rt, _w = self._gate(team_id, free=True)
        if self._uses(team_id, "smear") > 0:
            raise GameError("You have already posted your Smear Tip.", 409)
        # Never look at the target's role here: a refusal that depends on it would tell an Impostor who the others are.
        victim = self.db.one("SELECT * FROM teams WHERE id = ?", (str(target or "").upper(),))
        if not victim or victim["zone"] != team["zone"] or victim["status"] != "active" or victim["id"] == team_id:
            raise GameError("A Smear Tip must be about another active team in your zone.")
        text = " ".join(str(text or "").split())[:140]
        if not text:
            raise GameError("Write the tip.")
        with self.db.tx():
            self._use(team_id, "smear", number)
            self.add_points(team_id, "smear", -config.SMEAR_COST, "Smear Tip about " + victim["id"], team_id, number)
            self.db.execute("INSERT INTO whispers (round_no, zone, team_id, kind, text, status, at) VALUES (?, ?, ?, 'smear', ?, 'published', ?)",
                            (number, team["zone"], team_id, "Unverified tip about %s: %s" % (victim["id"], text), self.now()))
            self.db.audit(team_id, "smear_tip", victim["id"])
        self.touch()
        return {"cost": config.SMEAR_COST}

    # ------------------------------------------------------------------------------------ crew tools
    @atomic
    def use_detective(self, team_id, module):
        team = self._in_play(team_id)
        ev, _rt = self._running()
        number = ev["round_no"]
        if team["role"] != "detective":
            raise GameError("No access.", 403)
        if module not in MODULES:
            raise GameError("Pick one of: " + ", ".join(MODULES))
        if self._uses(team_id, "detective", number):
            raise GameError("You have already asked this round.", 409)
        yes = bool(self.db.scalar("SELECT COUNT(*) FROM sabotage_events WHERE zone = ? AND status = 'released' AND kind != 'red_herring' AND ' + ' || module || ' + ' LIKE ? AND COALESCE(visible_from_round, round_no) = ?",
                                  (team["zone"], "% + " + module + " + %", number), default=0))  # a vent counts in the round after it dropped, as in the clue
        self._use(team_id, "detective", number, {"module": module, "answer": yes})
        self.db.audit(team_id, "detective_question", module, {"answer": yes})
        self.touch()
        return {"module": module, "answer": yes}

    @atomic
    def ship_scan(self, team_id):
        """Every active team may run it: a refusal would announce an Impostor to whoever is looking at the screen."""
        team = self._in_play(team_id)
        ev, _rt = self._running()
        number = ev["round_no"]
        previous = self.db.one("SELECT data FROM tokens WHERE team_id = ? AND kind = 'scan' AND round_no = ?", (team_id, number))
        if previous:
            return loads(previous["data"])
        runs = self.db.query("SELECT t.modules FROM test_runs t JOIN teams m ON m.id = t.team_id WHERE t.round_no = ? AND m.zone = ? AND m.status = 'active' AND m.role IN ('crewmate', 'detective')",
                             (number, team["zone"]))
        bars = []
        for module in MODULES:
            seen = green = 0
            for run in runs:
                stats = loads(run["modules"], {}).get(module)
                if stats and (stats.get("passed", 0) + stats.get("failed", 0)) > 0:
                    seen += 1
                    green += 1 if stats.get("failed", 0) == 0 else 0
            bars.append({"module": module, "teams": seen, "green": green, "share": round(green / seen, 2) if seen else None})
        result = {"round": number, "bars": bars, "teams_reporting": len(runs)}
        self._use(team_id, "scan", number, result)
        self.db.audit(team_id, "ship_scan")
        self.touch()
        return result

    @atomic
    def use_revert(self, team_id, file):
        self._in_play(team_id)
        ev, _rt = self._running()
        editable = self._ws_pack(team_id, ev["round_no"]).editable if self.ws_active(team_id, ev["round_no"]) else self.pack.editable
        if file not in editable:
            raise GameError("Only these files can be reverted: " + ", ".join(editable))
        if self._uses(team_id, "revert"):
            raise GameError("Your Revert Token is spent: one per game.", 409)
        self._use(team_id, "revert", ev["round_no"], {"file": file})
        self.db.audit(team_id, "revert_token", file)
        restored = self.ws_revert_file(team_id, ev["round_no"], file)  # a browser team's copy is restored here; a laptop does `git checkout`
        self.touch()
        return {"file": file, "restored": restored}

    def _hint_bug(self, team_id, event, number):
        solved = set()
        last = self.db.one("SELECT result FROM submissions WHERE team_id = ? AND round_no = ? AND status = 'scored' ORDER BY id DESC LIMIT 1", (team_id, number))
        if last:
            solved = set(loads(last["result"], {}).get("passed", []))
        organic = self.pack.organic(number)
        open_bugs = [bug for bug in organic if not all(detector in solved for detector in bug["detect"])] or organic
        index = self._uses(team_id, "hint")
        return random.Random("%s:%s:%d:%d" % (event["seed"], team_id, number, index)).choice(sorted(open_bugs, key=lambda bug: bug["id"]))

    @atomic
    def use_hint(self, team_id):
        self._in_play(team_id)
        ev, _rt = self._running()
        number = ev["round_no"]
        if self._uses(team_id, "hint", number):
            raise GameError("One Hint Token per round.", 409)
        bug = self._hint_bug(team_id, ev, number)
        self._use(team_id, "hint", number, {"module": bug["module"], "free": False})
        self.add_points(team_id, "hint", -config.HINT_COST, "Hint Token", team_id, number)
        self.db.audit(team_id, "hint_token", bug["module"], {"cost": config.HINT_COST})
        self.touch()
        return {"module": bug["module"], "cost": config.HINT_COST}

    @atomic
    def grant_moderator_hint(self, team_id, actor, zone):
        """Grant the round-one minute-ten hint to a struggling Crew team in the moderator's zone."""
        ev, rt = self._running()
        number = ev["round_no"]
        if number != 1 or rt < 600:
            raise GameError("The free moderator hint is available from minute 10 of round 1.", 409)
        team = self._in_play(str(team_id or "").upper())
        if team["zone"] != zone:
            raise GameError("That team belongs to another zone.", 403)
        if team["role"] != "crewmate":
            raise GameError("The free moderator hint is for Crewmate teams.", 403)
        report = self.db.one("SELECT failed FROM test_runs WHERE team_id = ? AND round_no = ?", (team["id"], number))
        if not report or report["failed"] <= 0:
            raise GameError("A free hint is reserved for a team with a failing ship test.", 409)
        if self._uses(team["id"], "hint", number):
            raise GameError("This team has already used its hint this round.", 409)
        bug = self._hint_bug(team["id"], ev, number)
        self._use(team["id"], "hint", number, {"module": bug["module"], "free": True, "granted_by": actor})
        self.db.audit(actor, "moderator_free_hint", team["id"], {"module": bug["module"], "round": number})
        self.touch()
        return {"team": team["id"], "module": bug["module"], "cost": 0, "granted_by": actor}

    @atomic
    def press_buzzer(self, team_id):
        team = self._in_play(team_id)
        ev, rt = self._running()
        if ev["paused_at"]:
            raise GameError("The clock is paused.", 409)
        if rt >= config.HARD_STOP:
            raise GameError("The emergency buzzer closes at the hard stop.", 409)
        if self.db.one("SELECT 1 FROM buzzers WHERE team_id = ?", (team_id,)):
            raise GameError("One press per team per game.", 409)
        self.db.execute("INSERT INTO buzzers (round_no, team_id, zone, at, rt) VALUES (?, ?, ?, ?, ?)", (ev["round_no"], team_id, team["zone"], self.now(), rt))
        self.db.audit(team_id, "emergency_buzzer")
        self.touch()
        return {"huddle_seconds": config.BUZZER_HUDDLE}

    def _ally_of(self, team):
        """The next Impostor along the ally ring that is still in the event."""
        seen, step = {team["id"]}, team["ally"]
        while step and step not in seen:
            seen.add(step)
            other = self.team(step)
            if other["status"] != "withdrawn":
                return other
            step = other["ally"]
        return None

    # ------------------------------------------------------------------------------------ talk
    @atomic
    def send_backchannel(self, team_id, text):
        team = self._in_play(team_id)
        ev, _rt = self._running()
        other = self._ally_of(team) if team["role"] == "impostor" else None
        if not other:
            raise GameError("No access.", 403)
        number = ev["round_no"]
        sent = self.db.scalar("SELECT COUNT(*) FROM backchannel WHERE round_no = ? AND from_team = ?", (number, team_id), default=0)
        if sent >= config.BACKCHANNEL_PER_ROUND:
            raise GameError("You have used your %d messages this round." % config.BACKCHANNEL_PER_ROUND, 409)
        text = " ".join(str(text).split())[:140]
        if not text:
            raise GameError("Write a message.")
        self.db.execute("INSERT INTO backchannel (round_no, from_team, to_team, text, at) VALUES (?, ?, ?, ?, ?)", (number, team_id, other["id"], text, self.now()))
        self.db.audit(team_id, "backchannel", other["id"])
        self.touch()
        return {"left": config.BACKCHANNEL_PER_ROUND - sent - 1}

    def backchannel_inbox(self, team_id):
        team = self.team(team_id)
        if team["role"] != "impostor":
            raise GameError("No access.", 403)
        number = self.event()["round_no"]
        sent = self.db.scalar("SELECT COUNT(*) FROM backchannel WHERE round_no = ? AND from_team = ?", (number, team_id), default=0)
        rows = self.db.query("SELECT round_no, from_team, to_team, text, at FROM backchannel WHERE from_team = ? OR to_team = ? ORDER BY id", (team_id, team_id))
        return {"left": max(0, config.BACKCHANNEL_PER_ROUND - sent), "messages": [
            {"round": r["round_no"], "mine": r["from_team"] == team_id, "text": r["text"], "at": r["at"]} for r in rows]}

    @atomic
    def post_whisper(self, team_id, text):
        team = self.team(team_id)
        ev = self.event()
        if team["status"] != "ejected" or team["role"] not in CREW:
            raise GameError("Only ejected Crewmates can whisper.", 403)
        number = ev["round_no"]
        words = str(text).split()
        if not words or len(words) > config.WHISPER_WORDS:
            raise GameError("A whisper is 1 to %d words." % config.WHISPER_WORDS)
        if self.db.scalar("SELECT COUNT(*) FROM whispers WHERE round_no = ? AND team_id = ? AND kind = 'whisper'", (number, team_id), default=0):
            raise GameError("One whisper per round.", 409)
        self.db.execute("INSERT INTO whispers (round_no, zone, team_id, kind, text, status, at) VALUES (?, ?, ?, 'whisper', ?, 'pending', ?)",
                        (number, team["zone"], team_id, " ".join(words), self.now()))
        self.db.audit(team_id, "whisper")
        self.touch()

    def review_whisper(self, whisper_id, publish, actor, zone=None):
        row = self.db.one("SELECT * FROM whispers WHERE id = ? AND kind = 'whisper'", (whisper_id,))
        if not row or (zone is not None and row["zone"] != zone):
            raise GameError("No such whisper.", 404)
        self.db.execute("UPDATE whispers SET status = ? WHERE id = ?", ("published" if publish else "rejected", whisper_id))
        self.db.audit(actor, "whisper_" + ("published" if publish else "rejected"), str(whisper_id))
        self.touch()

    def raise_dispute(self, team_id, text, actor=None, zone=None):
        team = self.team(team_id) if team_id else None
        ev = self.event()
        self.db.execute("INSERT INTO disputes (round_no, team_id, zone, text, logged_by, at) VALUES (?, ?, ?, ?, ?, ?)",
                        (ev["round_no"], team_id, team["zone"] if team else zone, str(text)[:500], actor or team_id, self.now()))
        self.db.audit(actor or team_id, "dispute", team_id)
        self.touch()

    def rule_dispute(self, dispute_id, ruling, actor):
        if not self.db.one("SELECT 1 FROM disputes WHERE id = ?", (dispute_id,)):
            raise GameError("No such dispute.", 404)
        self.db.execute("UPDATE disputes SET status = 'ruled', ruling = ?, ruled_by = ?, ruled_at = ? WHERE id = ?", (str(ruling)[:500], actor, self.now(), dispute_id))
        self.db.audit(actor, "dispute_ruled", str(dispute_id))
        self.touch()

    # ------------------------------------------------------------------------------------ votes
    @atomic
    def cast_vote(self, team_id, target, module=None, window=None):
        team = self._in_play(team_id)
        ev, rt = self._running()
        if not (config.VOTING_AT <= rt < config.VOTING_LOCK):
            raise GameError("The vote form is closed.", 409)
        if target not in (None, "", "skip"):
            target = str(target).upper()
            other = self.db.one("SELECT * FROM teams WHERE id = ?", (target,))
            if not other or other["zone"] != team["zone"] or other["status"] != "active" or other["id"] == team_id:
                raise GameError("Pick another active team in your zone, or Skip.")
        else:
            target = None
        module = module if module in MODULES else None
        window = int(window) if window in (1, 2, 3, "1", "2", "3") else None
        self.db.execute("INSERT OR REPLACE INTO votes (round_no, voter, zone, target, module, window, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (ev["round_no"], team_id, team["zone"], target, module, window, self.now()))
        self.db.audit(team_id, "vote", target or "skip")
        self.touch()
        return {"target": target, "module": module, "window": window}

    # ------------------------------------------------------------------------------------ clues
    def review_clue(self, clue_id, approve, actor, zone=None):
        clue = self.db.one("SELECT * FROM clues WHERE id = ?", (clue_id,))
        if not clue or (zone is not None and clue["zone"] != zone):
            raise GameError("No such clue.", 404)
        if clue["status"] != "draft":
            raise GameError("That clue is already approved.", 409)
        if approve:
            self.db.execute("UPDATE clues SET status = 'approved', approved_at = ?, approved_by = ? WHERE id = ?", (self.now(), actor, clue_id))
            self.db.audit(actor, "clue_approved", str(clue_id), {"source_event": clue["source_event_id"]})
        else:
            reroll = clue["reroll"] + 1
            fresh = self.build_clue(clue["round_no"], clue["zone"], reroll)
            self.db.execute("UPDATE clues SET text = ?, level = ?, source_event_id = ?, fields = ?, reroll = ? WHERE id = ?",
                            (fresh["text"], fresh["level"], fresh["source_event_id"], dumps(fresh), reroll, clue_id))
            self.db.audit(actor, "clue_rerolled", str(clue_id), {"reroll": reroll})
        self.touch()

    @atomic
    def confirm_ejection(self, zone, actor, cancel=False):
        number = self.event()["round_no"]
        if cancel:
            row = self.db.one("SELECT * FROM ejections WHERE round_no = ? AND zone = ? AND status = 'pending'", (number, zone))
            if not row:
                raise GameError("Nothing to cancel.", 404)
            self.db.execute("UPDATE ejections SET status = 'none', confirmed_by = ?, at = ? WHERE round_no = ? AND zone = ?", (actor, self.now(), number, zone))
            self.db.audit(actor, "ejection_cancelled", row["team_id"])
            self.touch()
            return
        self.apply_ejection(number, zone, actor)

    # ------------------------------------------------------------------------------------ ship API
    def ship_config(self, team_id):
        ev = self.event()
        number = ev["round_no"]
        return {
            "now": self.now(), "poll": config.SHIP_POLL_SECONDS, "round": number, "status": ev["status"],
            "hmac_key": self.hmac_key, "allowlist": self.pack.allowlist_for(number) if number else {},
            "editable": self.pack.editable, "module_map": self.pack.module_map,
            "hard_stop": config.HARD_STOP, "uploads": self.allow_uploads,
        }

    def ship_status(self, team_id):
        ev = self.event()
        row = self.round_row(ev["round_no"]) if ev["round_no"] else None
        comms_down = bool(self.comms_down_remaining(ev))
        team = self.team(team_id)
        return {"now": self.now(), "round": ev["round_no"], "run": repr(row["started_at"]) if row else None, "status": ev["status"], "rt": self.rt(ev), "scale": ev["time_scale"],
                "paused": bool(ev["paused_at"]), "comms_down": comms_down, "hard_stop": config.HARD_STOP,
                "team_status": team["status"], "uploads": self.allow_uploads}

    def _landed(self, number):
        """{event id: {team id: when the patch reached its code}}. A conflict counts once a moderator says a volunteer applied it."""
        out = {}
        for d in self.db.query("SELECT d.event_id, d.team_id, d.at FROM deliveries d JOIN sabotage_events e ON e.id = d.event_id WHERE e.round_no = ? "
                               "AND (d.status = 'applied' OR (d.status IN ('conflict', 'rejected') AND d.resolved_by IS NOT NULL))", (number,)):
            out.setdefault(d["event_id"], {})[d["team_id"]] = d["at"] or 0
        return out

    def ship_release(self, team_id):
        ev = self.event()
        if ev["status"] != "running":
            raise GameError("The next release is locked until the MC starts the round.", 423)
        return ev["round_no"], self.pack.release_zip(ev["round_no"])

    def _pending_events(self, team, number):
        """Released sabotage events of the team's zone that were not delivered to it yet. Impostors stay on the clean release and
        ghosts receive no patches."""
        if team["role"] not in CREW or team["status"] != "active":
            return []
        out = []
        for event in self.db.query("SELECT * FROM sabotage_events WHERE round_no = ? AND zone = ? AND status = 'released' ORDER BY id", (number, team["zone"])):
            if not self.db.one("SELECT 1 FROM deliveries WHERE event_id = ? AND team_id = ?", (event["id"], team["id"])):
                out.append(event)
        return out

    def ship_pending(self, team_id):
        team = self.team(team_id)
        ev = self.event()
        if ev["status"] != "running":
            return []
        number = ev["round_no"]
        if self.ws_active(team_id, number):
            return []  # a browser team: the server applies its patches, so none may land twice
        out = []
        for event in self._pending_events(team, number):
            diff = event["diff"] if event["diff"] else self.pack.patch_bytes(number, event["patch_id"]).decode("utf-8")
            out.append({"id": event["id"], "patch": event["patch_id"], "window": event["window"], "sha256": event["sha256"],
                        "signature": event["signature"], "diff": diff, "zone": event["zone"], "round": number})
        return out

    @atomic
    def ship_report_patch(self, team_id, event_id, status, detail=""):
        """What a laptop says happened to a patch it was handed. It may only speak about a patch it was handed: reporting one before it
        drops, or for a team whose code is in the browser, would keep the sabotage away from the team."""
        if status not in ("applied", "conflict", "rejected"):
            raise GameError("Unknown delivery status.")
        team = self.team(team_id)
        event = self.db.one("SELECT * FROM sabotage_events WHERE id = ? AND zone = ? AND status = 'released'", (number_in(event_id, "The patch number", whole=True), team["zone"]))
        if not event or team["role"] not in CREW or team["status"] != "active" or self.ws_active(team_id, event["round_no"]):
            raise GameError("Unknown patch.", 404)
        if self.db.one("SELECT 1 FROM deliveries WHERE event_id = ? AND team_id = ?", (event["id"], team_id)):
            return  # a retry: the first report stands, with any moderator's resolution
        self.ship_applied(team_id, event["id"], status, detail)

    def ship_applied(self, team_id, event_id, status, detail=""):
        """Record a delivery. Trusted callers only (the browser workspace, the bots); a laptop comes through ship_report_patch."""
        self.db.execute("INSERT OR REPLACE INTO deliveries (event_id, team_id, status, detail, at) VALUES (?, ?, ?, ?, ?)",
                        (event_id, team_id, status, str(detail)[:400], self.now()))
        self.db.audit(team_id, "ship_patch_" + status, str(event_id), {"detail": str(detail)[:200]})
        self.touch()

    @atomic
    def resolve_conflict(self, event_id, team_id, actor, zone=None):
        """A volunteer applied the patch by hand. From here on the team is a target of the sabotage like any other."""
        row = self.db.one("SELECT e.round_no, e.zone FROM deliveries d JOIN sabotage_events e ON e.id = d.event_id "
                          "WHERE d.event_id = ? AND d.team_id = ? AND d.status IN ('conflict', 'rejected')", (event_id, team_id))
        if not row or (zone is not None and row["zone"] != zone):
            raise GameError("No such conflict.", 404)
        self.db.execute("UPDATE deliveries SET resolved_by = ? WHERE event_id = ? AND team_id = ?", (actor, event_id, team_id))
        self.db.audit(actor, "conflict_resolved", team_id, {"event": event_id})
        self.recompute_scores(row["round_no"])
        self.touch()

    def ship_test_report(self, team_id, modules):
        ev = self.event()
        if ev["status"] != "running":
            return
        remaining = self.comms_down_remaining(ev)
        if remaining:
            raise GameError("Comms Down: running tests is disabled for %d s." % remaining, 409, {"retry_in": remaining})
        if not isinstance(modules or {}, dict) or not all(isinstance(s, dict) for s in (modules or {}).values()):
            raise GameError("Send the test counts per module.")
        clean = {m: {key: number_in(s.get(key, 0), "A test count", whole=True) for key in ("passed", "failed")}
                 for m, s in (modules or {}).items() if m in MODULES}
        passed = sum(s["passed"] for s in clean.values())
        failed = sum(s["failed"] for s in clean.values())
        self.db.execute("INSERT OR REPLACE INTO test_runs (team_id, round_no, modules, passed, failed, at) VALUES (?, ?, ?, ?, ?, ?)",
                        (team_id, ev["round_no"], dumps(clean), passed, failed, self.now()))
        self.db.audit(team_id, "ship_test", None, {"passed": passed, "failed": failed})
        self.touch()

    @staticmethod
    def _small(report):
        """A client's report is kept for good (the audit log cannot be pruned) and sent to the staff screens."""
        if len(dumps(report)) > 16 * 1024:
            raise GameError("That report is too large.", 413)

    def ship_doctor(self, team_id, report):
        self._small(report)
        if report.get("via") == "browser":  # the page says its in-browser Python runs: that makes a browser team ready for the lobby
            earlier = loads(self.team(team_id)["doctor"], None)
            if earlier and earlier.get("via") != "browser":
                return  # but a laptop's own `ship doctor`, pass or fail, always outranks it
        self.db.execute("UPDATE teams SET doctor = ?, doctor_at = ? WHERE id = ?", (dumps(report), self.now(), team_id))
        self.db.audit(team_id, "ship_doctor", None, {"ok": report.get("ok")})
        self.touch()

    def ship_event(self, team_id, kind, data=None):
        self._small(data)
        self.db.audit(team_id, "ship_" + str(kind)[:30], None, data)

    def ship_submit(self, team_id, data, kind="manual", trusted=False, language=None, expected_round=None, workspace_round=None):
        """`workspace_round` is the server's own upload of a browser workspace. That copy locked at the hard stop, so it is on time however
        late it is sent: after an outage, or even once the round is over."""
        if not (self.allow_uploads or trusted):
            raise GameError("Uploads are switched off on this server.", 403)
        ev, rt = (self.event(), config.HARD_STOP) if workspace_round else self._running()
        if expected_round is not None and (expected_round != ev["round_no"] or self.ws_language(team_id, expected_round) != language):
            raise self._ws_changed()
        try:
            inspect_zip(data)
        except SubmissionError as error:
            raise GameError(str(error))
        number = workspace_round or ev["round_no"]
        if kind == "final" and not workspace_round and language is None and self.ws_edited(team_id, number):
            self.db.audit(team_id, "laptop_final_ignored", str(number))  # a forgotten `ship watch`: its old copy must not replace the team's work
            return {"id": 0, "status": "not used: your team works in the browser this round", "late": False}
        if kind != "final" and not trusted and self.db.scalar("SELECT COUNT(*) FROM submissions WHERE team_id = ? AND status IN ('queued', 'running')", (team_id,), default=0) >= config.UPLOADS_WAITING:
            raise GameError("Your last %d uploads are still being scored. Wait for one to finish, then upload again." % config.UPLOADS_WAITING, 429)
        sha = hashlib.sha256(data).hexdigest()
        folder = self.data_dir / "submissions" / ("R%d" % number) / team_id
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ("%d-%s.zip" % (int(self.now() * 1000), sha[:10]))
        path.write_bytes(data)
        late = rt > config.HARD_STOP + config.SUBMIT_GRACE
        twin = self.db.one("SELECT * FROM submissions WHERE team_id = ? AND round_no = ? AND sha256 = ? AND status = 'scored' ORDER BY id DESC LIMIT 1", (team_id, number, sha))
        language = language or self.pack.language
        if twin and (twin.get("language") or self.pack.language) != language:
            twin = None  # the same bytes in another language are another program
        cursor = self.db.execute(
            "INSERT INTO submissions (team_id, round_no, kind, received_at, rt, path, sha256, size, status, late, result, scored_at, runner, language, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (team_id, number, kind, self.now(), rt, str(path), sha, len(data), "late" if late else ("scored" if twin else "queued"), 1 if late else 0,
             twin["result"] if twin and not late else None, self.now() if twin and not late else None, twin["runner"] if twin else None, language, "browser" if expected_round or workspace_round else "laptop"))
        sub_id = cursor.lastrowid
        self.db.audit(team_id, "submission_received", str(sub_id), {"kind": kind, "late": late, "bytes": len(data), "cached": bool(twin)})
        if not late:
            if twin:
                self.recompute_scores(number)
            else:
                self.enqueue_scoring(sub_id)
        self.touch()
        return {"id": sub_id, "status": "late" if late else ("scored" if twin else "queued"), "late": late}

    def accept_late(self, submission_id, actor):
        """Score an upload that waits for a person: a late one, or one the scorer crashed on."""
        with self.db.tx():
            row = self.db.one("SELECT * FROM submissions WHERE id = ?", (submission_id,))
            if not row or row["status"] not in ("late", "error"):
                raise GameError("That submission is not waiting for a judge.", 404)
            crashed = row["status"] == "error"
            self.db.execute("UPDATE submissions SET status = 'queued', accepted = ?, error = NULL WHERE id = ?", (row["accepted"] if crashed else 1, submission_id))
            self.db.audit(actor, "rescored" if crashed else "late_accepted", str(submission_id))
        self.enqueue_scoring(submission_id)
        self.touch()

    def submission_status(self, team_id, submission_id):
        row = self.db.one("SELECT id, team_id, round_no, status, late, received_at, scored_at, error, result FROM submissions WHERE id = ?", (submission_id,))
        if not row or row["team_id"] != team_id:
            raise GameError("Unknown submission.", 404)
        result = loads(row.pop("result"), None)
        row["summary"] = {"visible_green": result["visible_green"], "lint_clean": result["lint_clean"],
                          "hidden_passed": len([t for t in result["passed"] if t.startswith("hidden/")])} if result else None
        return row

    def ship_reactor_check(self, team_id, data, trusted=False, language=None):
        if not (self.allow_uploads or trusted):
            raise GameError("Uploads are switched off on this server.", 403)
        team = self._in_play(team_id)
        ev, rt = self._running()
        if ev["paused_at"]:
            raise GameError("The clock is paused.", 409)
        events = self.db.query("SELECT * FROM sabotage_events WHERE round_no = ? AND zone = ? AND kind = 'reactor' AND status = 'released'", (ev["round_no"], team["zone"]))
        live = [e for e in events if rt < e["release_rt"] + config.REACTOR_COUNTDOWN]
        if not live:
            raise GameError("There is no meltdown to fix.", 409)
        crew = team["role"] in CREW
        if crew:  # clean code the patch never reached is not a repair
            landed = self._landed(ev["round_no"])
            waiting = [e for e in live if team_id not in landed.get(e["id"], {})]
            live = [e for e in live if e not in waiting]
            if not live:
                stuck = self.db.one("SELECT 1 FROM deliveries WHERE event_id = ? AND team_id = ?", (waiting[0]["id"], team_id))
                raise GameError("The patch could not merge with your code. Ask your moderator to apply it by hand." if stuck
                                else "The patch has not reached your code yet. Try again in a few seconds.", 409)
        stamp = self.now()
        if stamp - self._reactor_checks.get(team_id, 0) < 10:
            raise GameError("Wait a few seconds between checks.", 429)
        self._reactor_checks[team_id] = stamp
        try:
            inspect_zip(data)
        except SubmissionError as error:
            raise GameError(str(error))
        results = {}
        for event in live:
            detect = loads(event["detect"], [])
            outcome = self.scorer(ev["round_no"], data, only=detect, language=language) if language and language != self.pack.language \
                else self.scorer(ev["round_no"], data, only=detect)
            ok = all(test in set(outcome["passed"]) for test in detect)
            results[event["id"]] = ok
            if ok and crew:  # an Impostor's check answers like anyone's, and counts for nothing
                self.db.execute("INSERT OR IGNORE INTO reactor (event_id, team_id, passed_rt) VALUES (?, ?, ?)", (event["id"], team_id, rt))
        self.db.audit(team_id, "reactor_check", None, {"results": {str(k): v for k, v in results.items()}})
        self.recompute_scores(ev["round_no"])
        self.touch()
        return {"fixed": all(results.values()), "results": {str(k): v for k, v in results.items()}}

    # ------------------------------------------------------------------------------------ staff
    @atomic
    def override_test(self, round_no, team_id, test_id, forced, reason, actor):
        if not str(reason).strip():
            raise GameError("A reason is required.")
        info = self.pack.round(round_no)
        if not info or test_id not in (*self.pack.suite(round_no), *info["visible_ids"]):
            raise GameError("Round %d has no test called %s." % (round_no, test_id))  # a typo would be logged as a ruling and change nothing
        if team_id:
            self.team(team_id)
        self.db.execute("INSERT INTO overrides (round_no, team_id, test_id, forced, reason, by, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (round_no, team_id or None, test_id, 1 if forced else 0, str(reason)[:300], actor, self.now()))
        self.db.audit(actor, "test_override", test_id, {"round": round_no, "team": team_id, "forced": bool(forced), "reason": reason})
        self.recompute_scores(round_no)
        self.touch()

    @atomic
    def adjust_score(self, team_id, points, reason, actor, category="adjust"):
        reason = str(reason).strip()[:300]
        if not reason:
            raise GameError("A reason is required.")
        if category not in ("adjust", "strategy", "penalty"):
            raise GameError("Unknown category.")
        self.team(team_id)
        points = number_in(points, "Points")
        if abs(points) > 10000:
            raise GameError("That is more points than anyone can earn.")
        if category == "strategy":
            spent = self.db.scalar("SELECT COALESCE(SUM(points), 0) FROM scores WHERE team_id = ? AND category = 'strategy'", (team_id,), default=0)
            if points < 0 or spent + points > config.STRATEGY_MAX:
                raise GameError("Judges can award at most %d strategy points per game." % config.STRATEGY_MAX)
        if category == "penalty":
            points = -abs(points)
        self.add_points(team_id, category, points, reason, actor)
        self.db.audit(actor, "score_" + category, team_id, {"points": points, "reason": reason})
        self.touch()

    @atomic
    def record_incident(self, team_id, description, actor, penalty_points=None, suspension_rounds=None):
        description = str(description or "").strip()[:500]
        if not description:
            raise GameError("An incident description is required.")

        ev = self.event()
        if ev["round_no"] < 1 or ev["finale_at"]:
            raise GameError("Incidents can only be recorded during the event.", 409)

        team = self.team(str(team_id or "").strip().upper())
        if team["status"] in ("withdrawn", "ejected"):
            raise GameError("This team is no longer eligible for disciplinary action.", 409)

        incident_no = self.db.scalar(
            "SELECT COUNT(*) FROM disciplinary_incidents WHERE team_id = ?",
            (team["id"],), default=0
        ) + 1

        actions = {
            1: "warning",
            2: "point_penalty",
            3: "suspension",
            4: "disqualification",
        }
        action = actions[min(incident_no, 4)]

        number = ev["round_no"] if ev["status"] == "running" else ev["round_no"] + 1
        if number not in self.pack.rounds():
            raise GameError("No remaining round is available for disciplinary action.", 409)
        points = None
        suspension_start = None
        suspension_until = None

        if action == "point_penalty":
            points = number_in(penalty_points, "Penalty points")
            if points <= 0 or points > 10000:
                raise GameError("Penalty points must be between 0 and 10000.")

        elif action == "suspension":
            rounds = number_in(suspension_rounds, "Suspension rounds", whole=True)
            if rounds < 1 or number + int(rounds) - 1 > self.pack.last_round():
                raise GameError("Suspension must fit within the remaining event rounds.")
            suspension_start = number
            suspension_until = number + int(rounds) - 1

            self.db.execute(
                "UPDATE teams SET status = 'suspended', suspended_until_round = ? WHERE id = ?",
                (suspension_until, team["id"])
            )
            self.db.execute(
                "DELETE FROM sessions WHERE kind = 'team' AND subject = ?",
                (team["id"],)
            )
            self.db.execute(
                "UPDATE sabotage_events SET status = 'rejected' "
                "WHERE team_id = ? AND status IN ('pending_approval', 'queued')",
                (team["id"],)
            )
            self.db.execute(
                "UPDATE ejections SET status = 'none', team_id = NULL "
                "WHERE team_id = ? AND status = 'pending'",
                (team["id"],)
            )

        elif action == "disqualification":
            self.db.execute(
                "UPDATE teams SET status = 'withdrawn', withdrawn_round = ? WHERE id = ?",
                (number, team["id"])
            )
            self.db.execute(
                "DELETE FROM sessions WHERE kind = 'team' AND subject = ?",
                (team["id"],)
            )
            self.db.execute(
                "UPDATE sabotage_events SET status = 'rejected' "
                "WHERE team_id = ? AND status IN ('pending_approval', 'queued')",
                (team["id"],)
            )
            self.db.execute(
                "UPDATE ejections SET status = 'none', team_id = NULL "
                "WHERE team_id = ? AND status = 'pending'",
                (team["id"],)
            )

        self.db.execute(
            "INSERT INTO disciplinary_incidents "
            "(team_id, incident_no, round_no, description, action, penalty_points, "
            "suspension_rounds, suspension_start_round, suspension_until_round, logged_by, at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (team["id"], incident_no, number, description, action, points,
             suspension_rounds if action == "suspension" else None,
             suspension_start, suspension_until, actor, self.now())
        )

        if action == "point_penalty":
            self.add_points(
                team["id"], "penalty", -points, description, actor, round_no=number
            )

        self.db.audit(actor, "disciplinary_incident", team["id"], {
            "incident_no": incident_no,
            "action": action,
            "description": description,
            "penalty_points": points,
            "suspension_start_round": suspension_start,
            "suspension_until_round": suspension_until,
        })

        self.recompute_scores(ev["round_no"])
        self.touch()

        return {
            "team": team["id"],
            "incident_no": incident_no,
            "action": action,
            "round": number,
        }
