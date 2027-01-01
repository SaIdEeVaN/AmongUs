"""Read models: what each screen needs, shaped so the team payload never depends on the team's role.

The team state is identical in shape for every team. Anything role-specific (the sabotage panel, the
Detective's question) sits behind separate endpoints, so a glance at a neighbour's screen reveals nothing.
"""
import html
import io

from . import config
from .patching import patch_paths
from .clock import mmss, phase_at, window_label
from .db import loads
from .engine import MODULES
from .lobby import _first_names
from .rules import prizes
from .sheet import SheetWriter

# neutral score buckets: a team's score page must not spell out its role
BUCKETS = {
    "organic": "fixes", "cover_fix": "fixes", "ghost_fix": "fixes",
    "sabotage_fix": "sabotage fixes", "sabotage_fix_first": "sabotage fixes",
    "visible_green": "quality", "lint_clean": "quality",
    "vote_impostor": "votes", "vote_evidence": "votes",
    "survive": "survival",
    "sabotage": "bonuses", "misdirection": "bonuses", "reactor_fix": "bonuses", "strategy": "bonuses",
    "reactor_penalty": "penalties", "hint": "penalties", "smear": "penalties", "penalty": "penalties", "adjust": "adjustments",
}

# how the finale leaderboard groups the score categories (fixes / sabotage / votes; everything else is left out of the split)
SPLIT = {"organic": "fixes", "cover_fix": "fixes", "ghost_fix": "fixes", "sabotage_fix": "fixes", "sabotage_fix_first": "fixes", "visible_green": "fixes",
         "lint_clean": "fixes", "sabotage": "sabotage", "misdirection": "sabotage", "vote_impostor": "votes", "vote_evidence": "votes"}


# Until the reveal a team's own page shows only what reads the same for every role: a bug is worth full points on it, whoever fixed it.
OPEN_CATEGORIES = {"organic": 1, "cover_fix": 2, "ghost_fix": 1, "hint": 1, "penalty": 1, "adjust": 1}

# The projector's finale, in real seconds (originally mirrored STEP/REPLAY_SECONDS in the retired portal/src/Projector.jsx; live stage is src/pages/ProjectorPage.tsx).
REVEAL_STEP, REVEAL_PAUSE, REPLAY_SECONDS = 0.32, 2.5, 10


class ViewsMixin:
    def finale_marks(self):
        """Where the finale's parts begin, in seconds from its start: the role wall, each zone's replay, the results."""
        teams = self.db.scalar("SELECT COUNT(*) FROM teams WHERE zone IS NOT NULL", default=0)
        zones = self.db.scalar("SELECT COUNT(DISTINCT zone) FROM sabotage_events WHERE status = 'released'", default=0)
        replay = teams * REVEAL_STEP + REVEAL_PAUSE
        return [0.0] + [replay + i * REPLAY_SECONDS for i in range(max(1, zones) + 1)]

    def finale_elapsed(self, ev):
        """Seconds of the finale that have played: it stands still while the MC holds it."""
        return (ev["finale_paused_at"] or self.now()) - ev["finale_at"]

    def revealed(self, ev=None):
        """Has the projector's finale reached its results? Until then no team screen shows a role, a score or a prize."""
        ev = ev or self.event()
        if not ev["finale_at"]:
            return False
        return self.finale_elapsed(ev) >= self.finale_marks()[-1]

    # ------------------------------------------------------------------------------------ shared pieces
    def _event_block(self, ev=None):
        ev = ev or self.event()
        rt = self.rt(ev)
        running = ev["status"] == "running"
        return {
            "status": ev["status"], "round": ev["round_no"], "title": config.ROUND_TITLES.get(ev["round_no"], ""),
            "phase": phase_at(rt) if running else ev["status"], "rt": rt, "scale": ev["time_scale"],
            "paused": bool(ev["paused_at"]), "started_at": ev["round_started_at"], "paused_total": ev["paused_total"],
            "paused_at": ev["paused_at"], "total_rounds": self.pack.last_round(), "reveal_open": bool(ev["reveal_open"]),
            "notice": ev["notice"], "finale": bool(ev["finale_at"]), "finale_paused": bool(ev["finale_paused_at"]), "windows": list(config.DROP_WINDOWS), "hard_stop": config.HARD_STOP,
            "round_seconds": config.ROUND_SECONDS, "voting_at": config.VOTING_AT, "voting_lock": config.VOTING_LOCK,
            "discussion_at": config.DISCUSSION_AT, "clue_draft_at": config.CLUE_DRAFT_AT,
        }

    def _chaos_block(self, ev=None):
        ev = ev or self.event()
        row = self.round_row(ev["round_no"]) if ev["round_no"] else None
        if not row or not row["chaos"] or not row["chaos_at"]:
            return None
        card = row["chaos"]
        end = (row["chaos_rt"] or 0) + config.COMMS_DOWN_SECONDS if card == "comms_down" else None
        return {"card": card, "text": config.CHAOS_TEXT[card], "started_rt": row["chaos_rt"], "ends_rt": end,
                "swap_every": config.DRIVER_SWAP_SECONDS if card == "driver_swap" else None}

    def _reactor_block(self, ev=None):
        ev = ev or self.event()
        if ev["status"] != "running" or not ev["round_no"]:
            return []
        rt = self.rt(ev)
        zones, active_ids = {}, {}
        for event in self.db.query("SELECT id, zone, release_rt FROM sabotage_events WHERE round_no = ? AND kind = 'reactor' AND status = 'released'", (ev["round_no"],)):
            end = event["release_rt"] + config.REACTOR_COUNTDOWN
            if rt < end:  # two Impostors can melt down one zone at once: one alarm, the most urgent clock
                alert = zones.setdefault(event["zone"], {"zone": event["zone"], "ends_rt": end, "count": 0})
                alert["ends_rt"] = min(alert["ends_rt"], end)
                alert["count"] += 1
                active_ids.setdefault(event["zone"], []).append(event["id"])
        for zone, alert in zones.items():
            ids = active_ids[zone]
            marks = ",".join("?" for _ in ids)
            alert["fixed"] = self.db.scalar(
                "SELECT COUNT(DISTINCT team_id) FROM reactor WHERE event_id IN (%s)" % marks,
                tuple(ids), default=0)
        return sorted(zones.values(), key=lambda a: a["zone"])

    def _published_notes(self, number, zone):
        return [{"kind": w["kind"], "text": w["text"]} for w in self.db.query(
            "SELECT kind, text FROM whispers WHERE round_no = ? AND zone = ? AND status = 'published' ORDER BY id", (number, zone))]

    # ------------------------------------------------------------------------------------ team state
    def team_state(self, team_id):
        ev = self.event()
        team = self.team(team_id)
        number = ev["round_no"]
        rt = self.rt(ev)
        running = ev["status"] == "running"
        zone = team["zone"]
        block = self._event_block(ev)

        clue = None
        if number and zone:
            row = self.db.one("SELECT * FROM clues WHERE round_no = ? AND zone = ? AND status = 'approved'", (number, zone))
            if row and (not running or rt >= config.HARD_STOP):
                clue = {"round": number, "text": row["text"], "notes": self._published_notes(number, zone)}
        history = []
        for row in self.db.query("SELECT round_no, text FROM clues WHERE zone = ? AND status = 'approved' AND round_no < ? ORDER BY round_no", (zone, number)):
            history.append({"round": row["round_no"], "text": row["text"], "notes": self._published_notes(row["round_no"], zone)})

        voting = {"open": False}
        resolution = None
        if number and zone:
            mine = self.db.one("SELECT target, module, window FROM votes WHERE round_no = ? AND voter = ?", (number, team_id))
            zone_rows = self.db.query("SELECT id, name, members, status FROM teams WHERE zone = ? ORDER BY id", (zone,))
            card = lambda t: {"id": t["id"], "name": t["name"], "members": _first_names(t["members"])}
            candidates = [card(t) for t in zone_rows if t["status"] == "active" and t["id"] != team_id]
            eligible = [t["id"] for t in zone_rows if t["status"] == "active"]
            cast = self.db.scalar("SELECT COUNT(*) FROM votes WHERE round_no = ? AND voter IN (%s)" % ",".join("?" * len(eligible)),
                                  (number, *eligible), default=0) if eligible else 0
            voting = {"open": running and config.VOTING_AT <= rt < config.VOTING_LOCK and team["status"] == "active",
                      "mine": mine, "candidates": candidates, "modules": list(MODULES),
                      "ghosts": [card(t) for t in zone_rows if t["status"] == "ejected"],
                      "turnout": {"cast": cast, "eligible": len(eligible)},
                      "windows": [{"id": i, "label": window_label(i)} for i in (1, 2, 3)]}
            ejection = self.db.one("SELECT * FROM ejections WHERE round_no = ? AND zone = ?", (number, zone))
            if ejection:
                tally = loads(ejection["tally"], {})
                names = {t["id"]: t["name"] for t in self.db.query("SELECT id, name FROM teams WHERE zone = ?", (zone,))}
                resolution = {"status": ejection["status"], "reason": tally.get("reason"), "valid": tally.get("valid"), "skips": tally.get("skips"),
                              "counts": [{"id": k, "name": names.get(k, k), "votes": v} for k, v in sorted(tally.get("counts", {}).items(), key=lambda kv: -kv[1])],
                              "ejected": None}
                if ejection["status"] == "confirmed":
                    out = self.team(ejection["team_id"])
                    resolution["ejected"] = {"id": out["id"], "name": out["name"], "role": out["role"]}  # the role reveal

        rows = self.db.query("SELECT round_no, category, points, note FROM scores WHERE team_id = ? ORDER BY round_no, id", (team_id,))
        revealed = self.revealed(ev)
        if not revealed:  # survival, quality, votes and the rest each spell out a role: this team's own, or the one it voted for
            rows = [{**r, "points": r["points"] * OPEN_CATEGORIES[r["category"]]} for r in rows if r["category"] in OPEN_CATEGORIES]
        by_round, lines = {}, {}
        for row in rows:
            bucket = BUCKETS.get(row["category"], "adjustments")
            by_round.setdefault(row["round_no"], {})
            by_round[row["round_no"]][bucket] = round(by_round[row["round_no"]].get(bucket, 0) + row["points"], 2)
            if row["category"] in ("hint", "smear", "penalty", "adjust", "strategy"):
                lines.setdefault(row["round_no"], []).append({"label": row["note"] or row["category"], "points": row["points"]})
        ranking = sorted(self.db.query("SELECT t.id, COALESCE(SUM(s.points), 0) AS total FROM teams t LEFT JOIN scores s ON s.team_id = t.id WHERE t.zone = ? GROUP BY t.id", (zone,)),
                         key=lambda r: (-r["total"], r["id"])) if zone and revealed else []
        rank = next((i + 1 for i, r in enumerate(ranking) if r["id"] == team_id), None)

        used = lambda kind, scope=None: bool(self._uses(team_id, kind, scope)) if scope is not None else bool(self._uses(team_id, kind))
        tests = self.db.one("SELECT modules, passed, failed, at FROM test_runs WHERE team_id = ? AND round_no = ?", (team_id, number)) if number else None
        doctor = loads(team["doctor"], None)
        upload = self.db.one("SELECT status, late, received_at FROM submissions WHERE team_id = ? AND round_no = ? ORDER BY id DESC LIMIT 1", (team_id, number)) if number else None
        mission = {
            "brief": list((config.ROUND_BRIEFS_WEB if self.ws_active(team_id, number) else config.ROUND_BRIEFS).get(number, ())),
            "tests": {"modules": loads(tests["modules"], {}), "passed": tests["passed"], "failed": tests["failed"], "at": tests["at"]} if tests else None,
            "doctor": {"ok": bool(doctor.get("ok")), "at": team["doctor_at"]} if doctor else None,
            "upload": {"status": upload["status"], "late": bool(upload["late"]), "at": upload["received_at"]} if upload else None,
            "attempts": self.db.scalar("SELECT COUNT(*) FROM audit_log WHERE actor = ? AND kind = 'ship_test' AND ts >= ?", (team_id, ev["round_started_at"] or 0), default=0) if number else 0,
            "drops": self.db.scalar("SELECT COUNT(*) FROM sabotage_events WHERE zone = ? AND round_no = ? AND status = 'released'", (zone, number), default=0) if number else 0,  # the zone's, since an Impostor's own count is always 0
        }
        huddle = None
        if running and zone:
            until = max(
                (buzz["rt"] + config.BUZZER_HUDDLE
                 for buzz in self.db.query("SELECT rt FROM buzzers WHERE zone = ? AND round_no = ?", (zone, number))
                 if buzz["rt"] <= rt < buzz["rt"] + config.BUZZER_HUDDLE),
                default=None,
            )
            if until is not None:
                huddle = {"until_rt": until}
        return {
            "now": self.now(), "event": block, "team": {**self.public_team(team), "ghost": team["status"] == "ejected"},
            "chaos": self._chaos_block(ev), "reactor": self._reactor_block(ev), "huddle": huddle,
            "clue": clue, "history": history, "voting": voting, "resolution": resolution,
            "scores": {"total": round(sum(r["points"] for r in rows), 2), "by_round": by_round, "lines": lines, "rank": rank, "zone_size": len(ranking)},
            "tools": {"scan": used("scan", number), "hint": used("hint", number), "revert": used("revert"), "buzzer": bool(self.db.one("SELECT 1 FROM buzzers WHERE team_id = ?", (team_id,)))},
            "release": {"round": number, "available": running}, "mission": mission,
            "uploads": self.allow_uploads, "demo": self.demo, "workspace": self.ws_summary(team_id),
        }

    # ------------------------------------------------------------------------------------ leaderboard, projector
    def standings(self):
        """Every team, best first, on exact totals (to the hundredth): what prizes are decided on."""
        rows = self.db.query("SELECT t.id, t.name, t.zone, t.status, COALESCE(SUM(s.points), 0) AS total FROM teams t LEFT JOIN scores s ON s.team_id = t.id WHERE t.zone IS NOT NULL GROUP BY t.id")
        for row in rows:
            row["total"] = round(row["total"], 2)
        rows.sort(key=lambda r: (r["status"] == "withdrawn", -r["total"], r["id"]))  # a team that is out ranks below everyone
        return rows

    def leaderboard(self):
        """The same order with the totals as screens print them, to a tenth. Staff only until the reveal."""
        return [{**row, "total": round(row["total"], 1)} for row in self.standings()]

    def _public_rows(self):
        """Who is playing and who is still in, by zone and code. No score and no order that hints at one: totals give roles away."""
        return self.db.query("SELECT id, name, zone, status FROM teams WHERE zone IS NOT NULL ORDER BY zone, id")

    def projector(self):
        ev = self.event()
        board = self._public_rows()
        zones = {}
        for row in board:
            zones.setdefault(str(row["zone"]), []).append(row)
        payload = {
            "now": self.now(), "event": self._event_block(ev), "chaos": self._chaos_block(ev), "reactor": self._reactor_block(ev),
            "roster": zones,
            "teams": len(board), "ejected": sum(1 for r in board if r["status"] == "ejected"), "demo": self.demo,
        }
        if ev["finale_at"]:
            payload["finale"] = self.finale_payload(ev)
        return payload

    def board(self):
        """The board page. During the game: who is playing and who is still in. Ranks, totals, roles and the fixes / sabotage / votes
        split appear when the finale on the projector reaches its results, so no phone runs ahead of the reveal wall."""
        ev = self.event()
        revealed = self.revealed(ev)
        rows = self.leaderboard() if revealed else self._public_rows()
        split = {}
        if revealed:
            for r in self.db.query("SELECT team_id, category, SUM(points) AS pts FROM scores GROUP BY team_id, category"):
                bucket = SPLIT.get(r["category"], "other")
                split.setdefault(r["team_id"], {}).setdefault(bucket, 0)
                split[r["team_id"]][bucket] = round(split[r["team_id"]][bucket] + r["pts"], 2)
        roles = {t["id"]: t["role"] for t in self.db.query("SELECT id, role FROM teams")} if revealed else {}
        out = []
        for i, r in enumerate(rows, 1):
            row = {"id": r["id"], "name": r["name"], "zone": r["zone"], "status": r["status"]}
            if revealed:
                row.update({"rank": None if r["status"] == "withdrawn" else i, "total": r["total"], "role": roles.get(r["id"]), **{k: split.get(r["id"], {}).get(k, 0) for k in ("fixes", "sabotage", "votes")}})
            out.append(row)
        zones = {}
        for r in out:
            z = zones.setdefault(r["zone"], {"zone": r["zone"], "teams": 0, "alive": 0})
            z["teams"] += 1
            z["alive"] += 1 if r["status"] == "active" else 0
        return {"now": self.now(), "event": self._event_block(ev), "revealed": revealed, "rows": out, "zones": sorted(zones.values(), key=lambda z: z["zone"]),
                "results": self.results() if revealed else None}

    def finale_payload(self, ev=None):
        ev = ev or self.event()
        teams = self.db.query("SELECT id, name, zone, role, status, ejected_round FROM teams WHERE zone IS NOT NULL ORDER BY zone, id")
        replay = {}
        for e in self.db.query("SELECT e.id, e.round_no, e.zone, e.team_id, e.kind, e.tier, e.module, e.title, e.window, e.release_rt, t.name FROM sabotage_events e JOIN teams t ON t.id = e.team_id WHERE e.status = 'released' ORDER BY e.round_no, e.release_rt, e.id"):
            replay.setdefault(str(e["zone"]), []).append({
                "round": e["round_no"], "at": mmss(e["release_rt"] or 0), "team": e["team_id"], "name": e["name"], "kind": e["kind"],
                "tier": e["tier"], "module": e["module"], "title": e["title"]})
        return {"started_at": ev["finale_at"], "paused_at": ev["finale_paused_at"], "teams": teams, "replay": replay, "results": self.results()}

    # ------------------------------------------------------------------------------------ results and prizes
    def results(self):
        """Prize standings, computed live so the judges can preview them before the finale."""
        ev = self.event()
        number = ev["round_no"] if ev["status"] == "finished" else self.pack.last_round()  # an event may end early
        totals = {r["id"]: r for r in self.standings()}
        last = self._finals(number)
        suite = set(self.pack.round(number)["hidden_suite"])  # hidden_suite only: the cascade detectors do not count in the tie-break
        hints = {r["team_id"]: r["n"] for r in self.db.query("SELECT team_id, COUNT(*) AS n FROM tokens WHERE kind = 'hint' GROUP BY team_id")}
        sabotage = {r["team_id"]: r["total"] for r in self.db.query(
            "SELECT team_id, SUM(points) AS total FROM scores WHERE category = 'sabotage' GROUP BY team_id")}
        teams = []
        impostor_total = impostor_active = 0
        for t in self.db.query("SELECT * FROM teams WHERE zone IS NOT NULL AND status != 'withdrawn' ORDER BY id"):
            final = last.get(t["id"])
            passed = len([p for p in (final["result"].get("passed", []) if final else []) if p in suite])
            survived = (t["ejected_round"] - 1) if t["ejected_round"] else ev["round_no"]
            teams.append({"id": t["id"], "name": t["name"], "zone": t["zone"], "role": t["role"], "status": t["status"],
                          "total": totals.get(t["id"], {}).get("total", 0), "hidden_passed_r5": passed,
                          "hints": hints.get(t["id"], 0), "final_at": final["received_at"] if final else None,
                          "rounds_survived": survived, "survival_share_total": sabotage.get(t["id"], 0)})
            if t["role"] == "impostor":
                impostor_total += 1
                impostor_active += 1 if t["status"] == "active" else 0
        share = prizes.survival_share(impostor_active, impostor_total)
        zone_winners = {}
        for team in sorted(teams, key=lambda x: (-x["total"], x["id"])):
            zone_winners.setdefault(team["zone"], team["id"])
        return {"survival_share": round(share, 3), "impostors_active": impostor_active, "impostors_total": impostor_total,
                "band": prizes.band(share), "prizes": prizes.award(teams, share), "zone_winners": zone_winners,
                "final": ev["status"] == "finished"}

    # ------------------------------------------------------------------------------------ moderator console
    def mod_overview(self, zone):
        ev = self.event()
        number = ev["round_no"]
        teams = self.db.query("SELECT * FROM teams WHERE zone = ? ORDER BY id", (zone,))
        names = {t["id"]: t["name"] for t in teams}
        roster = []
        for t in teams:
            run = self.db.one("SELECT passed, failed, at FROM test_runs WHERE team_id = ? AND round_no = ?", (t["id"], number))
            last = self.db.one("SELECT status, late, received_at FROM submissions WHERE team_id = ? AND round_no = ? ORDER BY id DESC LIMIT 1", (t["id"], number))
            doctor = loads(t["doctor"], None)
            roster.append({"id": t["id"], "name": t["name"], "role": t["role"], "status": t["status"], "seat": t["seat"], "tier": t["tier"],
                           "ally": t["ally"], "tests": run, "last_submission": last, "doctor_ok": bool(doctor and doctor.get("ok")),
                           "client": "browser" if self.ws_active(t["id"], number) else "laptop", "total": self.total(t["id"])})
        events = []
        for e in self.db.query("SELECT * FROM sabotage_events WHERE zone = ? AND round_no = ? ORDER BY id", (zone, number)):
            applied = self.db.scalar("SELECT COUNT(*) FROM deliveries WHERE event_id = ? AND status = 'applied'", (e["id"],), default=0)
            events.append({"id": e["id"], "team": e["team_id"], "name": names.get(e["team_id"]), "patch": e["patch_id"], "kind": e["kind"], "tier": e["tier"],
                           "module": e["module"], "title": e["title"], "status": e["status"], "window": e["window"], "applied": applied,
                           "release_rt": e["release_rt"], "lines": loads(e["meta"], {}).get("lines"), "detect": len(loads(e["detect"], []))})
        wildcards = []
        for e in self.db.query("SELECT * FROM sabotage_events WHERE zone = ? AND kind = 'wildcard' AND status = 'pending_approval'", (zone,)):
            wildcards.append({"id": e["id"], "team": e["team_id"], "name": names.get(e["team_id"]), "title": e["title"], "module": e["module"],
                              "diff": e["diff"], "lines": loads(e["meta"], {}).get("lines"), "detectors": loads(e["detect"], [])})
        conflicts = [{"event": c["event_id"], "team": c["team_id"], "name": names.get(c["team_id"]), "status": c["status"], "detail": c["detail"], "at": c["at"],
                      "resolved_by": c["resolved_by"]} for c in self.db.query(
            "SELECT d.* FROM deliveries d JOIN teams t ON t.id = d.team_id WHERE t.zone = ? AND d.status IN ('conflict', 'rejected') ORDER BY d.at DESC", (zone,))]
        clue = self.db.one("SELECT * FROM clues WHERE round_no = ? AND zone = ?", (number, zone)) if number else None
        if clue:
            clue["fields"] = loads(clue["fields"], {})
        voters = [t for t in teams if t["status"] == "active"]
        voted = self.db.scalar("SELECT COUNT(*) FROM votes WHERE round_no = ? AND zone = ?", (number, zone), default=0) if number else 0
        ejection = self.db.one("SELECT * FROM ejections WHERE round_no = ? AND zone = ?", (number, zone)) if number else None
        if ejection:
            ejection["tally"] = loads(ejection["tally"], {})
        return {
            "now": self.now(), "event": self._event_block(ev), "zone": zone, "roster": roster, "events": events,
            "zones": [r["zone"] for r in self.db.query("SELECT DISTINCT zone FROM teams WHERE zone IS NOT NULL ORDER BY zone")],
            "wildcards": wildcards,
            "conflicts": conflicts, "clue": clue, "turnout": {"voted": voted, "eligible": len(voters)}, "ejection": ejection,
            "backchannel": [{"round": m["round_no"], "from": m["from_team"], "to": m["to_team"], "text": m["text"]} for m in self.db.query(
                "SELECT * FROM backchannel WHERE from_team IN (SELECT id FROM teams WHERE zone = ?) ORDER BY id", (zone,))],
            "whispers": self.db.query("SELECT id, round_no, team_id, text, status FROM whispers WHERE zone = ? AND kind = 'whisper' ORDER BY id", (zone,)),
            "smears": self.db.query("SELECT team_id, text, round_no FROM whispers WHERE zone = ? AND kind = 'smear' ORDER BY id", (zone,)),
            "buzzers": self.db.query("SELECT team_id, rt, round_no FROM buzzers WHERE zone = ? AND round_no = ?", (zone, number)),
            "drops_so_far": self.db.scalar("SELECT COUNT(*) FROM sabotage_events WHERE zone = ? AND round_no = ? AND status = 'released'", (zone, number), default=0) if number else 0,
            "disputes": self.db.query("SELECT * FROM disputes WHERE zone = ? ORDER BY id DESC LIMIT 30", (zone,)),
            "late": self.db.query("SELECT s.id, s.team_id, s.round_no, s.received_at FROM submissions s JOIN teams t ON t.id = s.team_id WHERE t.zone = ? AND s.status = 'late' AND s.accepted = 0", (zone,)),
            "chaos": self._chaos_block(ev),
        }

    # ------------------------------------------------------------------------------------ admin console
    def _round_scoring(self, number):
        """Count one latest upload per zoned team, including ghosts who still score."""
        rows = self.db.query(
            "SELECT latest.status, COUNT(*) AS n FROM teams AS team "
            "LEFT JOIN submissions AS latest ON latest.id = ("
            "  SELECT id FROM submissions WHERE team_id = team.id AND round_no = ? "
            "  ORDER BY received_at DESC, id DESC LIMIT 1"
            ") WHERE team.zone IS NOT NULL GROUP BY latest.status",
            (number,),
        )
        counts = {row["status"]: row["n"] for row in rows}
        teams = sum(counts.values())
        missing = counts.get(None, 0)
        return {
            "round": number, "teams": teams, "received": teams - missing, "missing": missing,
            "scored": counts.get("scored", 0), "queued": counts.get("queued", 0),
            "running": counts.get("running", 0), "errors": counts.get("error", 0), "late": counts.get("late", 0),
        }

    def admin_overview(self):
        ev = self.event()
        teams = self.db.query(
            "SELECT t.*, r.college, r.college_1, r.college_2, r.phone, r.emails, r.zone_pref, r.source "
            "FROM teams t LEFT JOIN registrations r ON r.team_id = t.id ORDER BY t.id"
        )
        board = {r["id"]: r["total"] for r in self.leaderboard()}
        rows = []
        participants_count = 0
        for t in teams:
            doctor = loads(t["doctor"], None)
            members = loads(t["members"], []) or []
            emails = loads(t["emails"], []) or []
            participants_count += len(members) if members else 2
            rows.append({
                "id": t["id"], "name": t["name"], "zone": t["zone"], "tier": t["tier"], "role": t["role"],
                "status": t["status"], "seat": t["seat"], "pin": t["pin"], "total": board.get(t["id"], 0),
                "doctor": doctor, "doctor_at": t["doctor_at"], "members": members,
                "college": t["college"] or "", "college_1": t["college_1"] or "", "college_2": t["college_2"] or "",
                "phone": t["phone"] or t["contact"] or "", "emails": emails, "zone_pref": t["zone_pref"],
                "verified_at": t["verified_at"], "verified_by": t["verified_by"],
                "checked_in_at": t["checked_in_at"], "checked_in_by": t["checked_in_by"],
                "suspended_until_round": t["suspended_until_round"],
            })
        verified_count = sum(1 for r in rows if r["verified_at"])
        checked_in_count = sum(1 for r in rows if r["checked_in_at"])
        number = ev["round_no"]
        return {
            "now": self.now(), "event": self._event_block(ev), "chaos": self._chaos_block(ev), "teams": rows, "seed": ev["seed"],
            "summary": {
                "registered_teams": len(rows),
                "participants_count": participants_count,
                "verified_count": verified_count,
                "checked_in_count": checked_in_count,
                "pending_checkin_count": len(rows) - checked_in_count,
            },
            "roles_sealed": bool(ev["roles_sealed"]), "queue": self.queue_stats(), "scoring": self._round_scoring(number),
            "backup": self.backup_status, "runner": self.runner_name,
            "compiler": {"enabled": self.workspace_enabled and self.code_runs_enabled, **self.ws_queue_stats()},
            "uploads": self.allow_uploads, "round_info": {"organic": len(self.pack.organic(number)) if number and self.pack.round(number) else 0},
            "ready": {"doctor_ok": sum(1 for r in rows if r["doctor"] and r["doctor"].get("ok")), "teams": len(rows)},
            "late": self.uploads_to_review(),
            "disputes": self.db.query("SELECT * FROM disputes ORDER BY id DESC LIMIT 40"),
                        "incidents": self.db.query(
                "SELECT * FROM disciplinary_incidents ORDER BY id DESC LIMIT 100"
            ),
            "snapshots": sorted(p.stem for p in (self.data_dir / "snapshots").glob("*.sqlite")),
            "results": self.results(), "pending_clues": self.db.scalar("SELECT COUNT(*) FROM clues WHERE status = 'draft'", default=0),
            "flagged": self.flagged_submissions(),
            "registration": {"open": self.registration_open(), "web_teams": self.db.scalar("SELECT COUNT(*) FROM registrations WHERE source = 'web'", default=0),
                             "start_at": self.start_time(), "demo": self.demo},
            "setup": {"recommended": self.recommended_setup(), "max_zones": config.MAX_ZONES, "max_teams": config.MAX_TEAMS,
                      "workers": config.workers(), "zones_in_use": len({r["zone"] for r in rows if r["zone"]})},
        }

    def upload_history(self, team_id):
        """Every upload a team sent, newest first, and which one each round is scored on. It shows nothing the upload's own
        status did not already tell the team."""
        self.team(team_id)
        counting = {}
        rows = self.db.query("SELECT id, round_no, kind, source, received_at, status, late, accepted, language, result FROM submissions "
                             "WHERE team_id = ? ORDER BY id DESC", (team_id,))
        # the same rule as _finals, on this team's rows only: every open screen polls this
        for row in sorted(rows, key=lambda r: (r["received_at"], r["id"])):
            if row["status"] == "scored" and (not row["late"] or row["accepted"]):
                counting[row["round_no"]] = row["id"]
        out = []
        for row in rows:
            result = loads(row.pop("result"), None)
            passed = len([t for t in result["passed"] if t.startswith("hidden/")]) if result and row["status"] == "scored" else None
            out.append({**row, "late": bool(row["late"]), "accepted": bool(row["accepted"]), "hidden_passed": passed,
                        "counts": counting.get(row["round_no"]) == row["id"]})
        return out

    def vote_evidence(self, team_id):
        """What a team can lay beside its ballot: the patches that reached its own code, its zone's approved clues and its own
        votes. Nothing it has not already been shown: no sender, no patch title, no kind."""
        team = self.team(team_id)
        patches = []
        if team["role"] == "impostor":
            # An Impostor's code is never patched. An empty board would say so to anyone looking over their shoulder, so it lists
            # what reached the crews of the zone, which is what a crew's board beside them shows.
            query, key = ("SELECT e.round_no, e.window, e.module, e.patch_id, e.diff, 'applied' AS status FROM sabotage_events e WHERE e.zone = ? "
                          "AND EXISTS (SELECT 1 FROM deliveries d WHERE d.event_id = e.id AND d.status != 'skipped') "
                          "ORDER BY e.round_no DESC, e.window, e.id"), team["zone"]
        else:
            query, key = ("SELECT e.round_no, e.window, e.module, e.patch_id, e.diff, d.status FROM deliveries d JOIN sabotage_events e "
                          "ON e.id = d.event_id WHERE d.team_id = ? AND d.status != 'skipped' ORDER BY e.round_no DESC, e.window, e.id"), team_id
        for row in self.db.query(query, (key,)):
            diff = row["diff"]
            if not diff:  # a catalogue patch: the pack holds its text, and a linked pair touches two modules
                diff = self.pack.patch_bytes(row["round_no"], row["patch_id"]).decode("utf-8")
            modules = sorted({path.rsplit("/", 1)[-1].split(".")[0] for path in patch_paths(diff)}) or [row["module"]]
            patches.append({"round": row["round_no"], "window": row["window"], "when": window_label(row["window"]) if row["window"] else "",
                            "modules": modules, "merged": row["status"] == "applied"})
        ev = self.event()
        # this round's clue is read aloud at the hard stop, however early the moderator approved it
        heard = ev["round_no"] - 1 if ev["status"] == "running" and self.rt(ev) < config.HARD_STOP else ev["round_no"]
        clues = self.db.query("SELECT round_no AS round, text FROM clues WHERE zone = ? AND status = 'approved' AND round_no <= ? "
                              "ORDER BY round_no DESC", (team["zone"], heard))
        votes = [{"round": v["round_no"], "target": v["target"], "name": self.team(v["target"])["name"] if v["target"] else "Skip"}
                 for v in self.db.query("SELECT round_no, target FROM votes WHERE voter = ? ORDER BY round_no DESC", (team_id,))]
        return {"patches": patches, "clues": clues, "votes": votes}

    def inbox(self, team_id):
        """Answers a team was given once: bought hints and its disputes with the rulings. Newest first."""
        self.team(team_id)
        items = []
        for row in self.db.query("SELECT round_no, at, data FROM tokens WHERE team_id = ? AND kind = 'hint'", (team_id,)):
            items.append({"kind": "hint", "round": row["round_no"], "at": row["at"], "text": "Look in %s." % loads(row["data"], {}).get("module")})
        for row in self.db.query("SELECT round_no, at, text, status, ruling, ruled_at, logged_by FROM disputes WHERE team_id = ?", (team_id,)):
            ruled = row["status"] == "ruled"
            items.append({"kind": "dispute", "round": row["round_no"], "at": row["ruled_at"] if ruled else row["at"],
                          # a moderator's note is for the judges: the team reads only what it wrote itself, and the ruling
                          "text": "%s %s" % (row["text"].rstrip(".") + "." if row["logged_by"] == team_id else "Dispute logged in round %d." % row["round_no"],
                                             "Ruling: " + row["ruling"] if ruled else "Waiting for the judges.")})
        return sorted(items, key=lambda item: -(item["at"] or 0))

    def uploads_to_review(self):
        """Late uploads a judge may accept, and a team's latest upload when the scorer crashed on it, to be scored again."""
        return self.db.query("SELECT id, team_id, round_no, received_at, status FROM submissions s WHERE (status = 'late' AND accepted = 0) OR (status = 'error' AND id = "
                             "(SELECT MAX(id) FROM submissions n WHERE n.team_id = s.team_id AND n.round_no = s.round_no)) ORDER BY id")

    def flagged_submissions(self):
        """Submissions that added code the release never needed (imports of os or atexit, exec, eval ...). Judges clear them."""
        out = []
        for row in self.db.query("SELECT id, team_id, round_no, result FROM submissions WHERE status = 'scored' AND result LIKE '%\"flags\":[\"%' ORDER BY id DESC LIMIT 40"):
            out.append({"id": row["id"], "team": row["team_id"], "round": row["round_no"], "flags": loads(row["result"], {}).get("flags", [])})
        return out

    # ------------------------------------------------------------------------------------ exports
    def export_csv(self, kind):
        out = io.StringIO()
        writer = SheetWriter(out)
        if kind == "scores":
            writer.writerow(["team", "name", "zone", "role", "round", "category", "points", "ref", "note", "by"])
            for r in self.db.query("SELECT s.*, t.name, t.zone, t.role FROM scores s JOIN teams t ON t.id = s.team_id ORDER BY s.team_id, s.round_no, s.id"):
                writer.writerow([r["team_id"], r["name"], r["zone"], r["role"], r["round_no"], r["category"], r["points"], r["ref"], r["note"], r["by"]])
        elif kind == "totals":
            writer.writerow(["rank", "team", "name", "zone", "total"])
            for i, r in enumerate(self.leaderboard(), 1):
                writer.writerow(["" if r["status"] == "withdrawn" else i, r["id"], r["name"], r["zone"], r["total"]])
        elif kind == "votes":
            writer.writerow(["round", "zone", "voter", "target", "module", "window", "at"])
            for r in self.db.query("SELECT * FROM votes ORDER BY round_no, zone, voter"):
                writer.writerow([r["round_no"], r["zone"], r["voter"], r["target"] or "skip", r["module"], r["window"], r["at"]])
        elif kind == "audit":
            writer.writerow(["id", "ts", "actor", "kind", "subject", "data"])
            for r in self.db.query("SELECT * FROM audit_log ORDER BY id"):
                writer.writerow([r["id"], r["ts"], r["actor"], r["kind"], r["subject"], r["data"]])
        elif kind == "registrations":
            return self.registrations_csv()
        elif kind == "roles":
            writer.writerow(["team", "name", "zone", "role", "ally", "tier"])
            for r in self.db.query("SELECT * FROM teams ORDER BY zone, id"):
                writer.writerow([r["id"], r["name"], r["zone"], r["role"], r["ally"], r["tier"]])
        elif kind == "incidents":
            writer.writerow([
                "id", "team", "incident_no", "round", "description",
                "action", "penalty_points", "suspension_rounds",
                "suspension_start_round", "suspension_until_round",
                "logged_by", "at"
            ])
            for r in self.db.query(
                "SELECT * FROM disciplinary_incidents ORDER BY id"
            ):
                writer.writerow([
                    r["id"], r["team_id"], r["incident_no"], r["round_no"],
                    r["description"], r["action"], r["penalty_points"],
                    r["suspension_rounds"], r["suspension_start_round"],
                    r["suspension_until_round"], r["logged_by"], r["at"]
                ])
        else:
            return None

        return out.getvalue()

    def cards_html(self, server_url=""):
        """Printable team cards (code and PIN) and per-zone paper ballots."""
        esc = html.escape
        teams = self.db.query("SELECT * FROM teams ORDER BY zone, id")
        cards = "".join(
            '<div class="card"><div class="tag">TEAM CARD</div><div class="code">%s</div><div class="name">%s</div>'
            '<div class="row"><span>PIN</span><b>%s</b></div><div class="row"><span>Zone</span><b>%s</b></div>'
            '<div class="row"><span>Seat</span><b>%s</b></div><div class="url">%s</div></div>'
            % (esc(t["id"]), esc(t["name"]), esc(t["pin"]), esc(str(t["zone"] or "-")), esc(t["seat"] or "-"), esc(server_url)) for t in teams)
        ballots = ""
        zones = sorted({t["zone"] for t in teams if t["zone"]})
        for zone in zones:
            members = [t for t in teams if t["zone"] == zone]
            boxes = "".join('<li><span class="box"></span> %s <small>%s</small></li>' % (esc(t["id"]), esc(t["name"])) for t in members)
            ballots += ('<section class="ballot"><h2>Paper ballot: Zone %s</h2><p>Team code: ________ &nbsp; Round: ____ &nbsp; Tick ONE.</p>'
                        '<ul>%s<li><span class="box"></span> SKIP</li></ul><p>Module: accounts / inventory / shipping / billing / reports &nbsp; '
                        'Window: 0-4 / 4-9 / 9-14 min</p></section>') % (zone, boxes)
        return (
            "<!doctype html><meta charset=utf-8><title>Team cards and ballots</title><style>"
            "body{font:14px system-ui,sans-serif;margin:16px}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}"
            ".card{border:1px dashed #555;border-radius:8px;padding:12px;break-inside:avoid}.tag{font-size:10px;letter-spacing:.2em;color:#555}"
            ".code{font:700 34px ui-monospace,monospace}.name{margin-bottom:8px}.row{display:flex;justify-content:space-between;border-top:1px solid #ddd;padding:3px 0}"
            ".row b{font:700 20px ui-monospace,monospace}.url{font-size:11px;color:#555;margin-top:6px}"
            ".ballot{page-break-before:always}.ballot ul{list-style:none;padding:0;columns:2}.ballot li{padding:5px 0}"
            ".box{display:inline-block;width:16px;height:16px;border:2px solid #000;vertical-align:middle;margin-right:6px}"
            "@media print{body{margin:0}}</style><h1>Team cards</h1><div class=grid>%s</div>%s" % (cards, ballots))
