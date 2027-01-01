"""The game engine: every rule that touches state lives behind this class.

Concurrency model: HTTP handlers run on a thread pool and mutate state inside `db.tx()`; ONE
async tick loop (main.py) calls `tick()` to advance the round clock and `drain_dirty()` to decide
when to push to WebSocket clients. Handlers never touch sockets.
"""
import hashlib
import functools
import hmac
import json
import math
import os
import random
import re
import secrets
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory, mkstemp
from .file_security import owner_only
from . import config
from .clock import RoundClock, phase_at, windows_passed
from .db import dumps, loads
from .recovery import BACKUP_NAME, publish_backup, write_backup
from .rules import clues as clue_rules
from .rules import roles as role_rules
from .rules import scoring, voting

CREW = ("crewmate",)
MODULES = ("accounts", "inventory", "shipping", "billing", "reports")
TIERS = ("beginner", "intermediate", "advanced")
TEAM_ID = re.compile(r"[A-Z0-9_-]{1,12}")


class GameError(Exception):
    def __init__(self, message, status=400, data=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.data = data or {}  # extra fields for the reply, e.g. the current copy of a file that changed under an editor


def atomic(method):
    """Run a rule in one transaction: what it checks (a budget, a token, the clock) cannot change before it acts on it."""
    @functools.wraps(method)
    def run(self, *args, **kwargs):
        with self.db.tx():
            return method(self, *args, **kwargs)
    return run


def number_in(value, label, whole=False):
    """A finite number from a request body, or a sentence the sender can act on."""
    try:
        found = float(value)
    except (TypeError, ValueError, OverflowError):
        found = math.nan
    if not math.isfinite(found) or (whole and (found != int(found) or abs(found) >= 2 ** 53)):
        raise GameError("%s must be a %snumber." % (label, "whole " if whole else ""))
    return int(found) if whole else found


def _hash(secret, salt):
    return hashlib.pbkdf2_hmac("sha256", str(secret).encode("utf-8"), salt.encode("utf-8"), 20000).hex()


def _session_key(token):
    """Only store the fingerprint of the randomly generated 192-bit bearer token."""
    return "sha256:" + hashlib.sha256(token.encode("utf-8")).hexdigest()


def _check_snapshot(connection, name):
    """Restoring replaces the whole database, so look first: an empty or damaged file would wipe the event."""
    try:
        sound = connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok" \
            and connection.execute("SELECT COUNT(*) FROM event").fetchone()[0] == 1
        connection.execute("SELECT 1 FROM teams, sessions, audit_log LIMIT 1")
    except sqlite3.DatabaseError:
        sound = False
    if not sound:
        raise GameError("The snapshot %r is damaged. Nothing was changed." % name, 409)


class GameCore:
    def __init__(self, db, pack, data_dir, scorer, now=time.time, hmac_key=None, allow_uploads=True,
                 runner_name="local", inline_scoring=False, demo=False):
        self.db = db
        self.pack = pack
        self.data_dir = Path(data_dir)
        (self.data_dir / "submissions").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "snapshots").mkdir(parents=True, exist_ok=True)
        self.scorer = scorer
        self._now = now
        db.now = self.now
        self._session_seconds = config.session_seconds()
        self._upgrade_sessions()
        self.hmac_key = hmac_key or secrets.token_hex(16)
        self.allow_uploads = allow_uploads
        self.runner_name = runner_name
        self.demo = demo
        self.inline_scoring = inline_scoring
        self.version = 0
        self._dirty = False
        self._stage = None  # what the clock alone last changed on the screens; see tick()
        self._guard = threading.Lock()
        self._failures = {}
        self._reactor_checks = {}
        self.pool = ThreadPoolExecutor(max_workers=config.workers(), thread_name_prefix="score")
        self.backup_status = {"last": None, "error": None}
        self.vetter = None  # callable(round_no, diff) -> {ok, reasons, detectors}; set by the app

    # ------------------------------------------------------------------------------------ time
    def now(self):
        return self._now()

    def event(self):
        return self.db.one("SELECT * FROM event WHERE id = 1")

    def clock(self, ev=None):
        ev = ev or self.event()
        return RoundClock(ev["round_started_at"], ev["paused_total"] or 0.0, ev["paused_at"], ev["time_scale"] or 1.0)

    def rt(self, ev=None):
        ev = ev or self.event()
        return self.clock(ev).round_time(self.now())

    def phase(self, ev=None):
        ev = ev or self.event()
        if ev["status"] != "running":
            return ev["status"]
        return phase_at(self.rt(ev))

    def comms_down_remaining(self, ev=None):
        """Whole round-seconds remaining while Comms Down is active (0 otherwise). Freezes while paused."""
        ev = ev or self.event()
        if ev["status"] != "running" or not ev["round_no"]:
            return 0
        row = self.round_row(ev["round_no"])
        if not row or row["chaos"] != "comms_down" or not row["chaos_at"]:
            return 0
        left = config.COMMS_DOWN_SECONDS - (self.rt(ev) - (row["chaos_rt"] or 0.0))
        return math.ceil(left) if left > 0 else 0

    def round_row(self, round_no=None):
        round_no = round_no if round_no is not None else self.event()["round_no"]
        return self.db.one("SELECT * FROM rounds WHERE round_no = ?", (round_no,))

    def touch(self):
        with self._guard:
            self.version += 1
            self._dirty = True

    def drain_dirty(self):
        with self._guard:
            dirty, self._dirty = self._dirty, False
            return dirty, self.version

    # ------------------------------------------------------------------------------------ auth
    def _prune_sessions(self):
        self.db.execute("DELETE FROM sessions WHERE created_at <= ?", (self.now() - self._session_seconds,))

    def _upgrade_sessions(self):
        """Keep live browsers signed in when upgrading a database that stored bare tokens."""
        with self.db.tx():
            self._prune_sessions()
            for row in self.db.query("SELECT token FROM sessions WHERE token NOT LIKE 'sha256:%'"):
                self.db.execute("UPDATE sessions SET token = ? WHERE token = ?", (_session_key(row["token"]), row["token"]))

    def ensure_staff(self, accounts):
        """accounts: {username: (role, zone, password)}, from secrets.json. A password changed there takes over, and signs
        that account out everywhere."""
        for username, (role, zone, password) in accounts.items():
            row = self.db.one("SELECT pw_hash, salt FROM staff WHERE username = ?", (username,))
            if row and hmac.compare_digest(row["pw_hash"], _hash(password, row["salt"])):
                continue
            salt = secrets.token_hex(8)
            with self.db.tx():
                self.db.execute("INSERT OR REPLACE INTO staff (username, role, zone, pw_hash, salt) VALUES (?, ?, ?, ?, ?)",
                                (username, role, zone, _hash(password, salt), salt))
                if row:
                    self.db.execute("DELETE FROM sessions WHERE kind = 'staff' AND subject = ?", (username,))
                    self.db.audit("system", "staff_password_changed", username)

    def _attempt(self, key, limit=8):
        """Count a sign-in before it is checked, so that guesses sent all at once cannot all get in under the limit.
        A sign-in that works is taken off the count again."""
        with self._guard:
            stamp = self.now()
            recent = [t for t in self._failures.get(key, []) if stamp - t < 60]
            self._failures[key] = recent
            if len(recent) >= limit:
                raise GameError("Too many attempts. Wait a minute.", 429)
            recent.append(stamp)
        return stamp

    def _succeeded(self, key, stamp):
        with self._guard:
            recent = self._failures.get(key, [])
            if stamp in recent:
                recent.remove(stamp)

    def login_team(self, code, pin, client=""):
        code = str(code or "").strip().upper()
        # Eight tries a minute from one device, so a stranger guessing cannot lock a team out of its own account; the team-wide
        # ceiling still stops guesses spread over many addresses.
        key, everywhere = "team:%s:%s" % (code[:32], client), "team:" + code[:32]
        attempt = self._attempt(key)
        total = self._attempt(everywhere, limit=60)
        with self.db.lock:  # issue the session before a concurrent PIN change can revoke it
            team = self.db.one("SELECT * FROM teams WHERE upper(id) = ?", (code,))
            if not team or str(team["pin"]) != str(pin or "").strip():
                raise GameError("Wrong team code or PIN.", 401)
            self._succeeded(key, attempt)
            self._succeeded(everywhere, total)
            if team["status"] == "withdrawn":
                raise GameError("This team has been withdrawn from the event. Ask a moderator.", 403)
            if team["status"] == "suspended":
                raise GameError("This team is temporarily suspended.", 403)
            return self._open_team_session(team)

    def _open_team_session(self, team):
        token = secrets.token_urlsafe(24)
        self.db.execute("INSERT INTO sessions (token, kind, subject, role, zone, created_at) VALUES (?, 'team', ?, 'team', ?, ?)",
                        (_session_key(token), team["id"], team["zone"], self.now()))
        self.db.audit(team["id"], "login")
        return token, self.public_team(team)

    def login_staff(self, username, password):
        username = str(username or "").strip().lower()
        key = "staff:" + username[:32]
        attempt = self._attempt(key)
        row = self.db.one("SELECT * FROM staff WHERE username = ?", (username,))
        if not row or not hmac.compare_digest(row["pw_hash"], _hash(password or "", row["salt"])):
            raise GameError("Wrong username or password.", 401)
        self._succeeded(key, attempt)
        token = secrets.token_urlsafe(24)
        self.db.execute("INSERT INTO sessions (token, kind, subject, role, zone, created_at) VALUES (?, 'staff', ?, ?, ?, ?)",
                        (_session_key(token), username, row["role"], row["zone"], self.now()))
        self.db.audit(username, "staff_login")
        return token, {"username": username, "role": row["role"], "zone": row["zone"]}

    def session(self, token):
        if not token:
            return None
        # Polling must not keep an unattended browser signed in forever. Enforce
        # the deadline on every lookup, independently of the periodic cleanup.
        row = self.db.one("SELECT kind, subject, role, zone, created_at FROM sessions WHERE token = ? AND created_at > ?",
                          (_session_key(token), self.now() - self._session_seconds))
        if row:
            row["token"] = token  # /logout revokes this device's bearer
        return row

    def logout(self, token):
        self.db.execute("DELETE FROM sessions WHERE token = ?", (_session_key(token),))

    # ------------------------------------------------------------------------------------ teams
    def team(self, team_id):
        row = self.db.one("SELECT * FROM teams WHERE id = ?", (team_id,)) if isinstance(team_id, str) else None
        if not row:
            raise GameError("Unknown team.", 404)
        return row

    @staticmethod
    def public_team(row):
        return {"id": row["id"], "name": row["name"], "zone": row["zone"], "tier": row["tier"],
                "status": row["status"], "seat": row["seat"]}

    def add_team(self, team_id, name, members=(), contact="", tier="intermediate", pin=None, seat="", allow_started=False):
        """Add a team, or correct one that exists: name, members, contact, tier, PIN and seat change, its zone
        and role never do. After roles are sealed and before round 1 a new team is placed at once as Crew in the
        smallest zone, so a walk-in never forces a reshuffle of a role list that is already printed."""
        team_id = str(team_id).strip().upper()
        if not TEAM_ID.fullmatch(team_id):  # the code names a folder of uploads
            raise GameError("A team code is 1 to 12 letters, digits, - or _.")
        if tier not in TIERS:
            raise GameError("Tier must be beginner, intermediate or advanced.")
        if self.event()["round_no"] > 0 and not allow_started and not self.db.one("SELECT 1 FROM teams WHERE id = ?", (team_id,)):
            raise GameError("The event has started; teams can no longer be added.")  # a correction (a lost or leaked PIN) is always allowed
        if not isinstance(name, str) or not name.strip():
            raise GameError("A team needs a name.")
        if not isinstance(members, (list, tuple)) or not all(isinstance(m, str) for m in members) \
                or not all(isinstance(v, str) for v in (contact, seat)):
            raise GameError("Members, contact and seat must be text.")
        with self.db.tx():
            existing = self.db.one("SELECT pin FROM teams WHERE id = ?", (team_id,))
            if not existing and self.db.scalar("SELECT COUNT(*) FROM teams", default=0) >= config.MAX_TEAMS:
                raise GameError("At most %d teams (codes T01 to T%d)." % (config.MAX_TEAMS, config.MAX_TEAMS))
            pin = str(pin) if pin else (existing["pin"] if existing else "%06d" % random.SystemRandom().randrange(1000000))
            if existing:
                if existing["pin"] != pin:
                    self.db.execute("DELETE FROM sessions WHERE kind = 'team' AND subject = ?", (team_id,))
                self.db.execute("UPDATE teams SET name = ?, members = ?, contact = ?, tier = ?, pin = ?, seat = ? WHERE id = ?",
                                (name.strip(), dumps(list(members)), contact, tier, pin, seat, team_id))
                self.db.audit("admin", "team_updated", team_id)
            else:
                self.db.execute("INSERT INTO teams (id, name, members, contact, tier, pin, seat) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (team_id, name.strip(), dumps(list(members)), contact, tier, pin, seat))
                self.db.audit("admin", "team_added", team_id)
                if self.event()["roles_sealed"]:
                    self._place_late(team_id)
        self.touch()
        return team_id, pin

    def _place_late(self, team_id):
        """A team that arrives after the roles were sealed becomes Crew in the smallest zone (lowest number on a tie)."""
        sizes = self.db.query("SELECT zone, COUNT(*) AS n FROM teams WHERE zone IS NOT NULL GROUP BY zone ORDER BY n, zone")
        if not sizes:
            return None
        zone = sizes[0]["zone"]
        self.db.execute("UPDATE teams SET zone = ?, role = 'crewmate', ally = NULL, status = 'active' WHERE id = ?", (zone, team_id))
        self.db.execute("UPDATE sessions SET zone = ? WHERE kind = 'team' AND subject = ?", (zone, team_id))
        self.db.audit("admin", "team_placed_late", team_id, {"zone": zone, "role": "crewmate"})
        self._write_sealed()
        return zone

    def remove_team(self, team_id, actor="admin"):
        """Drop a no-show before round 1. The Impostor ally ring closes around the gap; if the team held a special
        role the answer says so, because the zone is now a seat short (assign roles again, or play on)."""
        if self.event()["round_no"] > 0:
            raise GameError("The event has started; teams can no longer be removed.")
        team_id = str(team_id).strip().upper()
        row = self.db.one("SELECT * FROM teams WHERE id = ?", (team_id,))
        if not row:
            raise GameError("No such team.", 404)
        with self.db.tx():
            if row["role"] == "impostor":
                for other in self.db.query("SELECT id FROM teams WHERE ally = ?", (team_id,)):
                    heal = row["ally"] if row["ally"] and row["ally"] != other["id"] else None
                    self.db.execute("UPDATE teams SET ally = ? WHERE id = ?", (heal, other["id"]))
            self.db.execute("DELETE FROM sessions WHERE kind = 'team' AND subject = ?", (team_id,))
            self.db.execute("DELETE FROM teams WHERE id = ?", (team_id,))
            self.db.audit(actor, "team_removed", team_id, {"zone": row["zone"], "role": row["role"]})
        warnings = []
        if row["role"] == "impostor":
            warnings.append("Zone %s lost its impostor. Assign roles again, or play on with one fewer." % row["zone"])
        self._write_sealed()
        self.touch()
        return {"removed": team_id, "warnings": warnings}

    def withdraw_team(self, team_id, reason="", actor="admin"):
        """Take a team out once the event is running: it left, or the judges disqualified it. From this round on it has no
        ballot, no patches, no points and no prize. What it earned in finished rounds stays in the ledger."""
        with self.db.tx():
            ev = self.event()
            if ev["round_no"] < 1:
                raise GameError("Before round 1, remove the team instead.", 409)
            if ev["finale_at"]:
                raise GameError("The finale has started.", 409)
            team = self.team(str(team_id or "").strip().upper())
            if team["status"] == "withdrawn":
                raise GameError("That team is already withdrawn.", 409)
            number = ev["round_no"] if ev["status"] == "running" else ev["round_no"] + 1
            self.db.execute("UPDATE teams SET status = 'withdrawn', withdrawn_round = ? WHERE id = ?", (number, team["id"]))
            self.db.execute("DELETE FROM sessions WHERE kind = 'team' AND subject = ?", (team["id"],))
            self.db.execute("UPDATE sabotage_events SET status = 'rejected' WHERE team_id = ? AND status IN ('pending_approval', 'queued')", (team["id"],))
            self.db.execute("UPDATE ejections SET status = 'none', team_id = NULL WHERE team_id = ? AND status = 'pending'", (team["id"],))
            self.db.audit(actor, "team_withdrawn", team["id"], {"round": number, "reason": str(reason or "")[:200]})
        self.recompute_scores(ev["round_no"])
        self.touch()
        warnings = []
        if team["role"] == "impostor":
            warnings.append("Zone %s is now one Impostor short." % team["zone"])
        return {"withdrawn": team["id"], "warnings": warnings}

    def reinstate_team(self, team_id, actor="admin"):
        """Undo a withdrawal. The team signs in again; patches it had queued are not restored."""
        with self.db.tx():
            if self.event()["finale_at"]:
                raise GameError("The finale has started.", 409)
            team = self.team(str(team_id or "").strip().upper())
            if team["status"] != "withdrawn":
                raise GameError("That team is not withdrawn.", 409)
            self.db.execute("UPDATE teams SET status = ?, withdrawn_round = NULL WHERE id = ?",
                            ("ejected" if team["ejected_round"] else "active", team["id"]))
            self.db.audit(actor, "team_reinstated", team["id"])
        for number in range(team["withdrawn_round"], self.event()["round_no"] + 1):
            self.recompute_scores(number)
        self.touch()
        return {"reinstated": team["id"]}

    # ------------------------------------------------------------------------------------ admin verification & pre-seal controls
    def set_team_verified(self, team_id, verified, actor="admin"):
        tid = str(team_id or "").strip().upper()
        self.team(tid)
        val = bool(verified)
        self.db.execute("UPDATE teams SET verified_at = ?, verified_by = ? WHERE id = ?",
                        (self.now() if val else None, actor if val else None, tid))
        self.db.audit(actor, "team_verified" if val else "team_unverified", tid)
        self.touch()
        return {"id": tid, "verified": val}

    def set_team_checked_in(self, team_id, checked_in, actor="admin"):
        tid = str(team_id or "").strip().upper()
        self.team(tid)
        val = bool(checked_in)
        self.db.execute("UPDATE teams SET checked_in_at = ?, checked_in_by = ? WHERE id = ?",
                        (self.now() if val else None, actor if val else None, tid))
        self.db.audit(actor, "team_checked_in" if val else "team_check_in_cleared", tid)
        self.touch()
        return {"id": tid, "checked_in": val}

    def set_team_tier(self, team_id, tier, actor="admin"):
        ev = self.event()
        if ev["roles_sealed"] or ev["round_no"] > 0:
            raise GameError("Skill tier cannot be changed after roles are sealed.", 409)
        tid = str(team_id or "").strip().upper()
        self.team(tid)
        clean_tier = str(tier or "").strip().lower()
        if clean_tier not in TIERS:
            raise GameError("Tier must be beginner, intermediate or advanced.")
        self.db.execute("UPDATE teams SET tier = ? WHERE id = ?", (clean_tier, tid))
        self.db.audit(actor, "team_tier_updated", tid, {"tier": clean_tier})
        self.touch()
        return {"id": tid, "tier": clean_tier}

    def set_team_zone(self, team_id, zone, actor="admin"):
        """Guarded manual zone assignment: permitted only BEFORE roles are sealed, reveal opens, or round 1 starts."""
        ev = self.event()
        if ev["roles_sealed"] or ev["reveal_open"] or ev["round_no"] > 0:
            raise GameError("Zones are locked after roles are sealed.", 409)
        tid = str(team_id or "").strip().upper()
        self.team(tid)
        if zone in (None, "", 0):
            target_zone = None
        else:
            try:
                target_zone = int(zone)
            except (TypeError, ValueError):
                raise GameError("Zone must be a whole number or empty.")
            if not 1 <= target_zone <= config.MAX_ZONES:
                raise GameError("Choose a zone between 1 and %d." % config.MAX_ZONES)
        with self.db.tx():
            self.db.execute("UPDATE teams SET zone = ? WHERE id = ?", (target_zone, tid))
            self.db.execute("UPDATE sessions SET zone = ? WHERE kind = 'team' AND subject = ?", (target_zone, tid))
            self.db.audit(actor, "team_zone_assigned", tid, {"zone": target_zone})
        self.touch()
        return {"id": tid, "zone": target_zone}

    # ------------------------------------------------------------------------------------ zones and roles
    def recommended_setup(self, count=None, zones=None):
        """Defaults for the team count (and the zone count, when the admin has chosen one): five zones from 40 teams up,
        3 Impostors per 12-team zone (9 Crewmates + 3 Impostors), extra Impostor from 16 per zone."""
        n = self.db.scalar("SELECT COUNT(*) FROM teams", default=0) if count is None else count
        zones = zones or (config.ZONES if n >= config.ZONES * 8 else max(1, n // 12))
        zones = max(1, min(zones, config.MAX_ZONES))
        biggest = -(-n // zones) if n else 0
        return {"zones": zones, "impostors": config.IMPOSTORS_PER_ZONE + (1 if biggest >= config.BIG_ZONE else 0)}

    def _setup_values(self, zones, impostors, count):
        rec = self.recommended_setup(count)
        try:
            zones = int(zones) if zones else rec["zones"]
            rec = self.recommended_setup(count, zones)
            impostors = int(impostors) if impostors not in (None, "") else rec["impostors"]
        except (TypeError, ValueError):
            raise GameError("Zones and Impostors must be whole numbers.")
        if not 1 <= zones <= config.MAX_ZONES:
            raise GameError("Choose between 1 and %d zones." % config.MAX_ZONES)
        if impostors < 1:
            raise GameError("A zone needs at least one Impostor.")
        smallest = count // zones
        if smallest < impostors + 2:
            raise GameError("%d teams in %d zones leaves %d per zone: too few for %d Impostors and two Crewmates."
                            % (count, zones, smallest, impostors))
        return zones, impostors

    def _preset_zones(self, teams, zone_count, preserve_zones):
        if not preserve_zones:
            return None
        return {t["id"]: t["zone"] for t in teams if isinstance(t.get("zone"), int) and 1 <= t["zone"] <= zone_count}

    def preview_roles(self, zones=None, impostors=None, preserve_zones=False):
        """What an assignment would look like (zone sizes and role counts), without writing anything."""
        teams = self.db.query("SELECT id, tier, zone FROM teams ORDER BY id")
        if not teams:
            raise GameError("Add teams first.")
        zones, impostors = self._setup_values(zones, impostors, len(teams))
        preset = self._preset_zones(teams, zones, preserve_zones)
        assignment, warnings = role_rules.assign_all(teams, zones, "preview", impostors, preset_zones=preset)
        rows = {}
        for info in assignment.values():
            row = rows.setdefault(info["zone"], {"zone": info["zone"], "teams": 0, "impostor": 0, "crewmate": 0})
            row["teams"] += 1
            row[info["role"]] += 1
        per_zone = [rows[z] for z in sorted(rows)]
        return {"teams": len(teams), "zones": zones, "impostors": impostors, "per_zone": per_zone,
                "impostor_total": sum(r["impostor"] for r in per_zone), "moderators": ["mod%d" % r["zone"] for r in per_zone],
                "warnings": warnings, "recommended": self.recommended_setup(len(teams))}

    def _write_sealed(self):
        """The sealed role list for the head game master and a judge; rewritten whenever the roster changes."""
        seed = self.event()["seed"]
        if not seed:
            return
        sealed = [{"team": r["id"], "name": r["name"], "zone": r["zone"], "role": r["role"], "ally": r["ally"]}
                  for r in self.db.query("SELECT id, name, zone, role, ally FROM teams ORDER BY zone, id")]
        target = self.data_dir / ("roles_sealed_%s.json" % seed)
        fd, temporary = mkstemp(prefix=".roles-", suffix=".tmp", dir=self.data_dir)
        try:
            owner_only(fd, temporary)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"seed": seed, "teams": sealed}, stream, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
            owner_only(None, target)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    def assign_roles(self, seed=None, zones=None, impostors=None, actor="admin", preserve_zones=False):
        ev = self.event()
        if ev["round_no"] > 0:
            raise GameError("Roles are locked once round 1 has started.")
        if ev["reveal_open"]:  # a team may already have read its role: a second draw would leave it playing the wrong one
            raise GameError("The role reveal is open, so teams may already know their roles. They cannot be assigned again.")
        teams = self.db.query("SELECT id, tier, zone FROM teams ORDER BY id")
        if not teams:
            raise GameError("Add teams first.")
        seed = str(seed) if seed else secrets.token_hex(4)
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", seed):
            raise GameError("The role-assignment seed must be 1 to 64 letters, numbers, underscores or hyphens.")
        zones, impostors = self._setup_values(zones, impostors, len(teams))
        preset = self._preset_zones(teams, zones, preserve_zones)
        assignment, warnings = role_rules.assign_all(teams, zones, seed, impostors, preset_zones=preset)
        with self.db.tx():
            for team_id, info in assignment.items():
                self.db.execute("UPDATE teams SET zone = ?, role = ?, ally = ?, status = 'active', ejected_round = NULL WHERE id = ?",
                                (info["zone"], info["role"], info["ally"], team_id))
            self.db.execute("UPDATE event SET seed = ?, roles_sealed = 1 WHERE id = 1", (seed,))
            self.db.audit(actor, "roles_assigned", None, {"seed": seed, "zones": zones, "impostors": impostors,
                                                           "preserve_zones": bool(preserve_zones), "warnings": warnings})
        self._write_sealed()
        self.touch()
        return {"seed": seed, "zones": zones, "impostors": impostors, "warnings": warnings, "teams": len(assignment)}

    # ------------------------------------------------------------------------------------ rounds
    @atomic
    def start_round(self, number, actor="admin"):
        ev = self.event()
        if ev["status"] == "running":
            raise GameError("Round %d is still running." % ev["round_no"])
        if ev["finale_at"]:
            raise GameError("The finale has revealed every role, so no more rounds can start.", 409)
        if number != ev["round_no"] + 1:
            raise GameError("The next round is %d." % (ev["round_no"] + 1))
        if number not in self.pack.rounds():
            raise GameError("The content pack has no round %d." % number)
        if self.db.scalar("SELECT COUNT(*) FROM teams WHERE zone IS NULL", default=0) or not self.db.scalar("SELECT COUNT(*) FROM teams", default=0):
            raise GameError("Assign roles to every team first.")
        chaos = config.CHAOS_CARDS.get(number)
        double = None
        if chaos == "double_time":
            candidates = [d for bug in self.pack.organic(number) for d in bug["detect"]]
            double = random.Random("%s:%d" % (ev["seed"], number)).choice(sorted(candidates))
        with self.db.tx():
            expired = self.db.query(
        "SELECT id FROM teams WHERE status = 'suspended' AND suspended_until_round < ?",
        (number,))
            self.db.execute(
        "UPDATE teams SET status = 'active', suspended_until_round = NULL "
        "WHERE status = 'suspended' AND suspended_until_round < ?",
        (number,))
            for team in expired:
                self.db.audit(actor, "team_suspension_expired", team["id"], {"round": number})
            self.db.execute("UPDATE event SET status = 'running', round_no = ?, round_started_at = ?, paused_at = NULL, paused_total = 0 WHERE id = 1",
                    (number, self.now()))
            self.db.execute("INSERT OR REPLACE INTO rounds (round_no, started_at, chaos, double_test) VALUES (?, ?, ?, ?)",
                    (number, self.now(), chaos, double))
            self.db.audit(actor, "round_start", str(number))
        self.touch()

    @atomic
    def pause(self, actor="admin"):
        ev = self.event()
        if ev["status"] != "running" or ev["paused_at"]:
            raise GameError("Nothing to pause.")
        self.db.execute("UPDATE event SET paused_at = ? WHERE id = 1", (self.now(),))
        self.db.audit(actor, "pause")
        self.touch()

    @atomic
    def resume(self, actor="admin"):
        ev = self.event()
        if not ev["paused_at"]:
            raise GameError("The clock is not paused.")
        self.db.execute("UPDATE event SET paused_total = paused_total + ?, paused_at = NULL WHERE id = 1", (self.now() - ev["paused_at"],))
        self.db.audit(actor, "resume")
        self.touch()

    @atomic
    def set_scale(self, scale, actor="admin"):
        scale = number_in(scale, "The time scale")
        if not 0.1 <= scale <= 120:
            raise GameError("Time scale must be between 0.1 and 120.")
        ev = self.event()
        if ev["status"] == "running":  # keep the current round time when the speed changes
            current = self.rt(ev)
            started = (ev["paused_at"] or self.now()) - (ev["paused_total"] or 0) - current / scale
            self.db.execute("UPDATE event SET time_scale = ?, round_started_at = ? WHERE id = 1", (scale, started))
        else:
            self.db.execute("UPDATE event SET time_scale = ? WHERE id = 1", (scale,))
        self.db.audit(actor, "time_scale", str(scale))
        self.touch()

    def skip_to(self, round_seconds, actor="admin"):
        """Jump the round clock (rehearsals and demos). The tick then performs every transition passed on the way."""
        ev = self.event()
        if ev["status"] != "running":
            raise GameError("No round is running.")
        round_seconds = max(0.0, min(number_in(round_seconds, "The round second"), float(config.ROUND_SECONDS)))
        started = self.now() - (ev["paused_total"] or 0) - round_seconds / (ev["time_scale"] or 1.0)
        if ev["paused_at"]:
            started = ev["paused_at"] - (ev["paused_total"] or 0) - round_seconds / (ev["time_scale"] or 1.0)
        self.db.execute("UPDATE event SET round_started_at = ? WHERE id = 1", (started,))
        self.db.audit(actor, "skip_to", str(round_seconds))
        self.tick()
        self.touch()

    def announce_chaos(self, actor="admin"):
        ev = self.event()
        row = self.round_row()
        if ev["status"] != "running" or not row:
            raise GameError("No round is running.")
        if not row["chaos"]:
            raise GameError("Round %d has no chaos card." % ev["round_no"])
        if row["chaos_at"]:
            raise GameError("The chaos card has already been announced.")
        self.db.execute("UPDATE rounds SET chaos_at = ?, chaos_rt = ? WHERE round_no = ?", (self.now(), self.rt(ev), ev["round_no"]))
        self.db.audit(actor, "chaos_announced", row["chaos"])
        self.touch()
        return row["chaos"]

    def set_notice(self, text, actor="admin"):
        text = str(text or "")
        self.db.execute("UPDATE event SET notice = ? WHERE id = 1", (text.strip() or None,))
        self.db.audit(actor, "notice", text[:120])
        self.touch()

    @atomic
    def start_finale(self, actor="admin", early=False):
        """Reveals every role and cannot be undone, so only after the last round, or on purpose in a break when time runs out."""
        ev = self.event()
        if ev["status"] != "finished" and not (early and ev["status"] == "break"):
            raise GameError("The finale starts after the last round. To end the event early, wait for the break after a round.", 409)
        self.db.execute("UPDATE event SET status = 'finished', finale_at = ?, finale_paused_at = NULL WHERE id = 1", (self.now(),))
        self.db.audit(actor, "finale_started", "early" if ev["status"] == "break" else None)
        self.touch()

    @atomic
    def finale_control(self, action, actor="admin"):
        """The MC paces the story: hold it, carry on, or jump to the next or the previous part."""
        ev = self.event()
        if not ev["finale_at"]:
            raise GameError("The finale has not started.", 409)
        now, held, played = self.now(), ev["finale_paused_at"], self.finale_elapsed(ev)
        marks = self.finale_marks()
        if action == "pause":
            held = held or now
        elif action == "resume":
            held = None
        elif action == "next":
            played = next((mark + 0.01 for mark in marks if mark > played + 0.05), played)  # just past it: screens compare strictly
        elif action == "back":  # early in a part this goes to the one before, later it starts the part again
            played = max([mark + 0.01 for mark in marks if mark < played - 2], default=0.0)
        else:
            raise GameError("Unknown action.", 404)
        self.db.execute("UPDATE event SET finale_at = ?, finale_paused_at = ? WHERE id = 1", ((held or now) - played, held))
        self.db.audit(actor, "finale_" + action)
        self.touch()

    # ------------------------------------------------------------------------------------ tick
    def tick(self):
        """Advance everything that is due. Idempotent: every step is guarded by a flag on the round row."""
        ev = self.event()
        # The vote opening and the board's reveal come from the clock alone, and the portals only refetch on a new version.
        stage = (ev["round_no"], self.phase(ev), self.revealed(ev))
        if stage != self._stage:
            self._stage = stage
            self.touch()
        if ev["status"] != "running" or ev["paused_at"]:
            return False
        number, rt = ev["round_no"], self.rt(ev)
        row = self.round_row(number)
        if not row:
            return False
        changed = False
        with self.db.tx():
            passed = windows_passed(rt)
            while row["windows_released"] < passed:
                window = row["windows_released"] + 1
                self._release_window(number, window)
                self.db.execute("UPDATE rounds SET windows_released = ? WHERE round_no = ?", (window, number))
                row["windows_released"] = window
                changed = True
            for event in self.db.query("SELECT * FROM sabotage_events WHERE round_no = ? AND kind = 'reactor' AND status = 'released' AND settled = 0", (number,)):
                if rt >= event["release_rt"] + config.REACTOR_COUNTDOWN:
                    self.db.execute("UPDATE sabotage_events SET settled = 1 WHERE id = ?", (event["id"],))
                    self.db.audit("system", "meltdown_settled", str(event["id"]))
                    self.recompute_scores(number)
                    changed = True
            if rt >= config.CLUE_DRAFT_AT and not row["clues_drafted"]:
                self._draft_clues(number)
                self.db.execute("UPDATE rounds SET clues_drafted = 1 WHERE round_no = ?", (number,))
                changed = True
            if rt >= config.HARD_STOP and not row["hard_stopped"]:
                self._hard_stop(number)
                self.db.execute("UPDATE rounds SET hard_stopped = 1 WHERE round_no = ?", (number,))
                changed = True
            if rt >= config.VOTING_LOCK and not row["tallied"]:
                self._tally(number)
                self.db.execute("UPDATE rounds SET tallied = 1 WHERE round_no = ?", (number,))
                changed = True
            if rt >= config.ROUND_SECONDS and not row["finalized"]:
                self._finalize(number)
                changed = True
        if changed:
            self.touch()
        return changed

    def sign(self, event_id, sha, zone, round_no):
        message = ("%s|%s|%s|%s" % (event_id, sha, zone, round_no)).encode("utf-8")
        return hmac.new(self.hmac_key.encode("utf-8"), message, hashlib.sha256).hexdigest()

    def _release_window(self, number, window):
        released = []
        for event in self.db.query("SELECT * FROM sabotage_events WHERE round_no = ? AND status = 'queued' AND window = ?", (number, window)):
            signature = self.sign(event["id"], event["sha256"], event["zone"], number)
            self.db.execute("UPDATE sabotage_events SET status = 'released', released_at = ?, signature = ? WHERE id = ?",
                            (self.now(), signature, event["id"]))
            released.append(event["id"])
        if window == len(config.DROP_WINDOWS):  # nobody can approve a wildcard now, so it must not use up the team's one for the game
            for event in self.db.query("SELECT id FROM sabotage_events WHERE round_no = ? AND status = 'pending_approval'", (number,)):
                self.db.execute("UPDATE sabotage_events SET status = 'rejected' WHERE id = ?", (event["id"],))
                self.db.audit("system", "wildcard_expired", str(event["id"]))
        self.db.audit("system", "window_released", str(window), {"round": number, "events": released})

    def _crew_pool(self, zone):
        return [t["id"] for t in self.db.query("SELECT id FROM teams WHERE zone = ? AND status = 'active' AND role = 'crewmate'", (zone,))]

    def heat_totals(self, number):
        """Running heat per team, halved at the start of every round."""
        totals = {}
        for round_no in range(1, number + 1):
            totals = {team: total // 2 for team, total in totals.items()}
            for row in self.db.query("SELECT team_id, SUM(heat) AS heat FROM sabotage_events WHERE round_no = ? AND status = 'released' GROUP BY team_id", (round_no,)):
                totals[row["team_id"]] = totals.get(row["team_id"], 0) + (row["heat"] or 0)
        return totals

    def _clue_events(self, number, zone):
        rows = self.db.query("SELECT * FROM sabotage_events WHERE zone = ? AND status = 'released' AND (round_no = ? OR visible_from_round = ?)",
                             (zone, number, number))
        for row in rows:
            row["visible_from_round"] = row["visible_from_round"] or row["round_no"]
        return rows

    def build_clue(self, number, zone, reroll=0):
        return clue_rules.build_clue(self._clue_events(number, zone), self.heat_totals(number), self._crew_pool(zone),
                                     number, zone, self.event()["seed"] or "seed", reroll)

    def _draft_clues(self, number):
        for zone in [r["zone"] for r in self.db.query("SELECT DISTINCT zone FROM teams WHERE zone IS NOT NULL ORDER BY zone")]:
            if self.db.one("SELECT 1 FROM clues WHERE round_no = ? AND zone = ?", (number, zone)):
                continue
            clue = self.build_clue(number, zone)
            self.db.execute("INSERT INTO clues (round_no, zone, text, level, source_event_id, fields, status, created_at) VALUES (?, ?, ?, ?, ?, ?, 'draft', ?)",
                            (number, zone, clue["text"], clue["level"], clue["source_event_id"], dumps(clue), self.now()))
        self.db.audit("system", "clues_drafted", str(number))

    def _hard_stop(self, number):
        for clue in self.db.query("SELECT * FROM clues WHERE round_no = ? AND status = 'draft'", (number,)):
            self.db.execute("UPDATE clues SET status = 'approved', approved_at = ?, approved_by = 'auto' WHERE id = ?", (self.now(), clue["id"]))
            self.db.audit("system", "clue_auto_approved", str(clue["id"]), {"zone": clue["zone"]})
        self.db.audit("system", "hard_stop", str(number))

    def _tally(self, number):
        gone = {t["id"] for t in self.db.query("SELECT id FROM teams WHERE status != 'active'")}
        for zone in [r["zone"] for r in self.db.query("SELECT DISTINCT zone FROM teams WHERE zone IS NOT NULL ORDER BY zone")]:
            voters = {t["id"] for t in self.db.query("SELECT id FROM teams WHERE zone = ? AND status = 'active'", (zone,))}
            ballots = [(v["voter"], v["target"]) for v in self.db.query("SELECT voter, target FROM votes WHERE round_no = ? AND zone = ?", (number, zone))
                       if v["voter"] in voters and v["target"] not in gone]
            result = voting.tally(ballots)
            status = "pending" if result.ejected else "none"
            self.db.execute("INSERT OR REPLACE INTO ejections (round_no, zone, team_id, status, tally, at) VALUES (?, ?, ?, ?, ?, ?)",
                            (number, zone, result.ejected, status, dumps(result.as_dict()), self.now()))
        self.db.audit("system", "votes_tallied", str(number))

    def apply_ejection(self, number, zone, actor):
        row = self.db.one("SELECT * FROM ejections WHERE round_no = ? AND zone = ?", (number, zone))
        if not row or row["status"] != "pending":
            raise GameError("There is no ejection waiting for confirmation in zone %d." % zone)
        with self.db.tx():
            self.db.execute("UPDATE teams SET status = 'ejected', ejected_round = ? WHERE id = ?", (number, row["team_id"]))
            self.db.execute("UPDATE ejections SET status = 'confirmed', confirmed_by = ?, at = ? WHERE round_no = ? AND zone = ?",
                            (actor, self.now(), number, zone))
            self.db.audit(actor, "ejection_confirmed", row["team_id"], {"round": number, "zone": zone})
        self.recompute_scores(number)
        self.touch()

    def _finalize(self, number):
        for row in self.db.query("SELECT * FROM ejections WHERE round_no = ? AND status = 'pending'", (number,)):
            self.apply_ejection(number, row["zone"], "auto")
        self.db.execute("UPDATE rounds SET ended_at = ?, finalized = 1 WHERE round_no = ?", (self.now(), number))
        self.db.execute("UPDATE event SET status = ? WHERE id = 1", ("finished" if number >= self.pack.last_round() else "break",))
        self.recompute_scores(number)
        self.db.audit("system", "round_finalized", str(number))

    # ------------------------------------------------------------------------------------ scoring
    def _finals(self, round_no):
        """The latest on-time scored submission per team (a judge may accept a late one)."""
        finals = {}
        for row in self.db.query("SELECT * FROM submissions WHERE round_no = ? AND status = 'scored' AND (late = 0 OR accepted = 1) ORDER BY received_at, id", (round_no,)):
            row["result"] = loads(row["result"], {})
            finals[row["team_id"]] = row
        return finals

    def _fixers(self, event, uploads, landed):
        """Crewmates in the order of their first passing upload after the patch reached their code."""
        detect = loads(event["detect"], [])
        order = []
        if not detect:
            return order
        crew = {t["id"] for t in self.db.query("SELECT id FROM teams WHERE role = 'crewmate' AND zone = ?", (event["zone"],))}
        for team_id, received_at, passed in uploads:
            if team_id in order or team_id not in crew or received_at < landed.get(team_id, float("inf")):
                continue
            if all(test in passed for test in detect):
                order.append(team_id)
        return order

    def recompute_scores(self, round_no):
        """Rewrite the round's automatic ledger entries from facts. Manual entries (hints, smears, adjustments) are untouched."""
        info = self.pack.round(round_no)
        row = self.round_row(round_no)
        if not info or not row:
            return
        ev = self.event()
        finals = self._finals(round_no)
        overrides = self.db.query("SELECT * FROM overrides WHERE round_no = ?", (round_no,))
        facts = {}
        gone = set()
        suspended = {
            r["team_id"]
            for r in self.db.query(
                "SELECT DISTINCT team_id FROM disciplinary_incidents "
                "WHERE action = 'suspension' "
                "AND suspension_start_round <= ? "
                "AND suspension_until_round >= ?",
                (round_no, round_no)
            )
        }
        for team in self.db.query("SELECT * FROM teams WHERE zone IS NOT NULL"):
            if team["id"] in suspended:
                gone.add(team["id"])
                continue
            if team["withdrawn_round"] is not None and team["withdrawn_round"] <= round_no:
                gone.add(team["id"])
                continue
            final = finals.get(team["id"])
            passed = visible = lint = None
            if final:
                passed = set(final["result"].get("passed", []))
                visible = bool(final["result"].get("visible_green"))
                lint = bool(final["result"].get("lint_clean"))
                for item in overrides:
                    if item["team_id"] in (None, team["id"]):
                        (passed.add if item["forced"] else passed.discard)(item["test_id"])
            ejected = team["ejected_round"]
            facts[team["id"]] = scoring.TeamFacts(
                id=team["id"], zone=team["zone"], role=team["role"],
                ghost=ejected is not None and ejected < round_no,
                ejected_now=ejected == round_no,
                passed=frozenset(passed) if passed is not None else None,
                visible_green=bool(visible), lint_clean=bool(lint))
        organic = [scoring.OrganicBug(b["id"], b["severity"], tuple(b["detect"])) for b in info["organic"]]
        sabotages, reactors = [], []
        landed = self._landed(round_no)
        uploads = [(r["team_id"], r["received_at"], set(loads(r["result"], {}).get("passed", []))) for r in self.db.query(
            "SELECT team_id, result, received_at FROM submissions WHERE round_no = ? AND status = 'scored' AND (late = 0 OR accepted = 1) ORDER BY received_at, id", (round_no,))]
        rt_now = self.rt(ev) if ev["round_no"] == round_no else config.ROUND_SECONDS
        for event in self.db.query("SELECT * FROM sabotage_events WHERE round_no = ? AND status = 'released' AND kind != 'red_herring'", (round_no,)):
            sabotages.append(scoring.SabotageFacts(
                id=str(event["id"]), team=event["team_id"], zone=event["zone"], kind=event["kind"], tier=event["tier"] or "minor",
                detect=tuple(loads(event["detect"], [])), module=event["module"] or "", window=event["window"] or 0,
                fixers=self._fixers(event, uploads, landed.get(event["id"], {})),
                reached=tuple(t for t, at in landed.get(event["id"], {}).items() if t in finals and finals[t]["received_at"] >= at), points_scale=event["points_scale"] or 1.0,
                immune=tuple(r["team_id"] for r in self.db.query("SELECT team_id FROM deliveries WHERE event_id = ? AND status = 'skipped'", (event["id"],)))))
            if event["kind"] == "reactor":
                limit = event["release_rt"] + config.REACTOR_COUNTDOWN
                passers = [p["team_id"] for p in self.db.query("SELECT team_id FROM reactor WHERE event_id = ? AND passed_rt <= ? ORDER BY passed_rt", (event["id"], limit)) if p["team_id"] not in gone]
                reactors.append(scoring.ReactorFacts(str(event["id"]), event["zone"], passers, bug=event["patch_id"], exempt=tuple(r["team_id"] for r in self.db.query(
                    "SELECT team_id FROM deliveries WHERE event_id = ? AND status IN ('conflict', 'rejected') AND resolved_by IS NULL", (event["id"],))), meltdown_over=bool(event["settled"]) or rt_now >= limit))
        votes = [scoring.VoteFacts(v["voter"], v["target"], v["module"] or "", v["window"] or 0)
                 for v in self.db.query("SELECT * FROM votes WHERE round_no = ?", (round_no,))] if row["tallied"] else []  # never while a ballot can still change
        double = row["double_test"] if row["chaos_at"] else None
        entries = scoring.score_round(round_no, facts, organic, sabotages, reactors, votes, double)
        with self.db.tx():
            self.db.execute("DELETE FROM scores WHERE round_no = ? AND auto = 1", (round_no,))
            stamp = self.now()
            for team_id, category, points, ref in entries:
                self.db.execute("INSERT INTO scores (team_id, round_no, category, points, ref, auto, at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                                (team_id, round_no, category, points, ref, stamp))

    def add_points(self, team_id, category, points, note, by, round_no=None):
        round_no = round_no if round_no is not None else self.event()["round_no"]
        self.db.execute("INSERT INTO scores (team_id, round_no, category, points, ref, auto, note, by, at) VALUES (?, ?, ?, ?, NULL, 0, ?, ?, ?)",
                        (team_id, round_no, category, points, note, by, self.now()))

    def total(self, team_id):
        return round(self.db.scalar("SELECT SUM(points) FROM scores WHERE team_id = ?", (team_id,), default=0.0), 2)

    # ------------------------------------------------------------------------------------ submissions
    def enqueue_scoring(self, submission_id):
        if self.inline_scoring:
            self._run_scoring(submission_id)
        else:
            self.pool.submit(self._run_scoring, submission_id)

    def recover_queue(self):
        for row in self.db.query("SELECT id FROM submissions WHERE status IN ('queued', 'running')"):
            self.db.execute("UPDATE submissions SET status = 'queued' WHERE id = ?", (row["id"],))
            self.enqueue_scoring(row["id"])

    def _run_scoring(self, submission_id):
        row = self.db.one("SELECT * FROM submissions WHERE id = ?", (submission_id,))
        if not row or row["status"] not in ("queued", "running"):
            return
        self.db.execute("UPDATE submissions SET status = 'running' WHERE id = ?", (submission_id,))
        started = time.time()
        try:
            language = row.get("language") or self.pack.language
            data = Path(row["path"]).read_bytes()
            result = self.scorer(row["round_no"], data, language=language) if language != self.pack.language else self.scorer(row["round_no"], data)
            outcome = ("scored", dumps(result), None)
        except Exception as error:  # a scoring crash must never take the server down
            outcome = ("error", None, "%s: %s" % (type(error).__name__, error))
        with self.db.tx():
            # A snapshot restore while the scorer ran can hand this id to another team's upload: the result is not theirs.
            now_there = self.db.one("SELECT path, status FROM submissions WHERE id = ?", (submission_id,))
            if not now_there or now_there["path"] != row["path"] or now_there["status"] not in ("queued", "running"):
                return
            self.db.execute("UPDATE submissions SET status = ?, result = ?, error = ?, scored_at = ?, duration = ?, runner = ? WHERE id = ?",
                            (outcome[0], outcome[1], outcome[2], self.now(), round(time.time() - started, 2), self.runner_name, submission_id))
            self.db.audit("system", "submission_" + outcome[0], row["team_id"], {"id": submission_id, "round": row["round_no"], "error": outcome[2]})
            if outcome[0] == "scored":
                flags = loads(outcome[1], {}).get("flags")
                if flags:
                    self.db.audit("system", "submission_flagged", row["team_id"], {"id": submission_id, "flags": flags[:8]})
                self.recompute_scores(row["round_no"])
        self.ws_resume_compilers()
        self.touch()

    def scoring_pending(self):
        """Whether submissions are waiting for a scoring worker or being scored."""
        return bool(self.db.scalar("SELECT 1 FROM submissions WHERE status IN ('queued', 'running') LIMIT 1"))

    def queue_stats(self):
        rows = self.db.query("SELECT status, COUNT(*) AS n FROM submissions GROUP BY status")
        return {r["status"]: r["n"] for r in rows}

    def backup_to(self, *directories):
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(self.now()))
        try:
            with TemporaryDirectory(prefix=".backup-", dir=self.data_dir) as scratch:
                copy = Path(scratch) / BACKUP_NAME
                write_backup(self, copy)
                failed = []
                for directory in directories:  # one full or unplugged disk must not cost the copy on the other
                    try:
                        publish_backup(copy, directory)
                    except OSError as error:
                        failed.append(str(error))
                if failed:
                    raise OSError("; ".join(failed))
            self.backup_status = {"last": self.now(), "error": None, "stamp": stamp}
        except Exception as error:
            self.backup_status = {"last": self.backup_status.get("last"), "error": str(error)}
        return self.backup_status

    @staticmethod
    def _snapshot_name(name):
        if not isinstance(name, str) or len(name) > 60:
            raise GameError("A snapshot name is up to 60 characters of text.")
        return "".join(ch for ch in name if ch.isascii() and (ch.isalnum() or ch in "-_"))

    def snapshot(self, name):
        safe = self._snapshot_name(name) or "event"
        self._prune_sessions()
        # Written aside and moved into place, so a full disk never leaves half a file under the name. The time goes with it:
        # a restored round resumes from there.
        target = self.data_dir / "snapshots" / (safe + ".sqlite")
        with TemporaryDirectory(prefix=".snapshot-", dir=target.parent) as scratch:
            copy = Path(scratch) / target.name
            with self.db.lock:
                taken = self.now()
                self.db.backup(copy)
            with closing(sqlite3.connect(copy)) as connection, connection:
                connection.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('snapshot_at', ?)", (str(taken),))
            copy.replace(target)
        self.db.audit("admin", "snapshot", safe)
        return safe

    def restore_snapshot(self, name, keep_sessions=False):
        """Put the database back to a saved snapshot (e.g. after the dry round) without restarting."""
        safe = self._snapshot_name(name)
        path = self.data_dir / "snapshots" / (safe + ".sqlite")
        if not path.exists():
            raise GameError("No snapshot called %r." % name, 404)
        source = sqlite3.connect(str(path))
        try:
            _check_snapshot(source, name)
            with self.db.lock:
                self._prune_sessions()
                active = self.db.query("SELECT * FROM sessions")
                staff = self.db.query("SELECT username, role, zone, pw_hash, salt FROM staff")  # a rotated password stays rotated
                pins = self.db.query("SELECT id, name, pin FROM teams")  # so does a changed PIN: the team holds the new card
                source.backup(self.db.conn)
                self.db.ensure_schema()
                # A snapshot of a running round comes back paused at the moment it was taken, like a recovered backup.
                # Running on from the old start time would fire every transition since, the hard stop included.
                taken = self.db.scalar("SELECT value FROM settings WHERE key = 'snapshot_at'")
                self.db.execute("UPDATE event SET paused_at = ? WHERE status = 'running' AND paused_at IS NULL",
                                (float(taken) if taken else path.stat().st_mtime,))
                # A restore may retain live sessions, but must never revive a signed-out token.
                # Manual restores also drop sessions created after the snapshot.
                saved = {token if token.startswith("sha256:") else _session_key(token)
                         for (token,) in self.db.conn.execute("SELECT token FROM sessions")}
                with self.db.tx():
                    for row in pins:
                        self.db.execute("UPDATE teams SET pin = ? WHERE id = ? AND name = ?", (row["pin"], row["id"], row["name"]))
                    for row in staff:
                        self.db.execute("INSERT OR REPLACE INTO staff (username, role, zone, pw_hash, salt) VALUES (?, ?, ?, ?, ?)",
                                        (row["username"], row["role"], row["zone"], row["pw_hash"], row["salt"]))
                    self.db.execute("DELETE FROM sessions")
                    for row in active:
                        if not keep_sessions and row["token"] not in saved:
                            continue
                        if row["kind"] == "team" and not self.db.one("SELECT 1 FROM teams WHERE id = ?", (row["subject"],)):
                            continue  # a new visitor can be assigned this team code after a demo restart
                        self.db.execute("INSERT INTO sessions (token, kind, subject, role, zone, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                                        (row["token"], row["kind"], row["subject"], row["role"], row["zone"], row["created_at"]))
        finally:
            source.close()
        self.db.audit("admin", "snapshot_restored", safe)
        self.recover_queue()  # uploads that were waiting when the snapshot was taken have no worker any more
        self.touch()
