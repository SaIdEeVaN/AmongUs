"""Public registration, the zone lobby, the scheduled start and the demo quick sign-in.

Nothing here hands a role, an ally, a PIN, an e-mail address or a phone number to anyone but the admin. The lobby is
what a team may know before the game: who is in its zone, whether their laptops are ready, when the MC starts.
"""
import hmac
import io
import re

from . import config
from .db import dumps, loads
from .engine import TIERS, GameError, number_in
from .sheet import SheetWriter

# Cosmetic names for the zone numbers (the numbers stay the identity: moderator modN, seat Z3-07, the printed cards).
ZONE_NAMES = ("Cafeteria", "Navigation", "Reactor", "Electrical", "Medbay", "Weapons", "Shields", "Storage")
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,120}\.[^@\s]{2,24}$")
DEMO_REGISTRATIONS = 20  # visitors' teams a public demo takes before its next event; the loop restart clears them
PER_CLIENT_DEMO, PER_CLIENT_EVENT = 6, 30  # registrations an hour from one connection


def zone_name(zone):
    return ZONE_NAMES[(int(zone) - 1) % len(ZONE_NAMES)] if zone else None


def _clean(text, limit):
    return " ".join(str(text or "").split())[:limit]


def _first_names(members_json):
    names = []
    for member in loads(members_json, []) or []:
        word = _clean(member, 40).split(" ")[0][:14]
        if word:
            names.append(word)
    return names[:2]


def _ready(row):
    doctor = loads(row["doctor"], None)
    return bool(doctor and doctor.get("ok"))


class LobbyMixin:
    # ------------------------------------------------------------------------------------ settings
    def setting(self, key, default=None):
        return self.db.scalar("SELECT value FROM settings WHERE key = ?", (key,), default=default)

    def set_setting(self, key, value):
        if value is None:
            self.db.execute("DELETE FROM settings WHERE key = ?", (key,))
        else:
            self.db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))

    def registration_open(self):
        """A public demo takes registrations unless the admin closes it; a real event takes them only once the admin opens it,
        and stops taking them by itself when round 1 starts (the roster is then fixed)."""
        if not self.demo and self.event()["round_no"] > 0:
            return False
        # The published event start is the source of truth for the T-7 registration cutoff.
        # An organizer cannot accidentally reopen public registration after the deadline.
        start_at = self.start_time()
        if not self.demo and start_at is not None and self.now() >= start_at - 7 * 86400:
            return False
        value = self.setting("registration_open")
        return self.demo if value is None else value == "1"

    def set_registration(self, is_open, actor="admin"):
        self.set_setting("registration_open", "1" if is_open else "0")
        self.db.audit(actor, "registration_opened" if is_open else "registration_closed")
        self.touch()
        return self.registration_open()

    def start_time(self):
        value = self.setting("start_at")
        return float(value) if value else None

    def set_start_time(self, at, actor="admin"):
        """The scheduled start the lobby counts down to. A hint for the teams: it never moves the clock."""
        if at in (None, "", 0):
            self.set_setting("start_at", None)
        else:
            at = number_in(at, "The start time")
            if at < self.now() - 3600 or at > self.now() + 14 * 86400:
                raise GameError("Pick a start time within the next two weeks.")
            self.set_setting("start_at", at)
        self.db.audit(actor, "start_time_set", None, {"at": at or None})
        self.touch()
        return self.start_time()

    def public_status(self):
        return {"registration": self.registration_open(), "start_at": self.start_time(), "registration_code": bool(config.env("REGISTRATION_CODE"))}

    # ------------------------------------------------------------------------------------ registration
    def _next_team_id(self):
        highest = max((int(r["id"][1:]) for r in self.db.query("SELECT id FROM teams") if r["id"][1:].isdigit()), default=0)
        return "T%02d" % (highest + 1)

    def _register_throttle(self, client):
        signups = self.__dict__.setdefault("_signups", {})
        stamp = self.now()
        recent = [t for t in signups.get(client, []) if stamp - t < 3600]
        if len(recent) >= (PER_CLIENT_DEMO if self.demo else PER_CLIENT_EVENT):
            raise GameError("Too many registrations from this connection. Ask a volunteer at the help desk.", 429)
        signups[client] = recent

    def register_team(self, body, client="web"):
        """The public registration page: team name, two members, contact, skill tier. Creates the team through add_team (so the
        code, PIN and a late placement are made under the lock) and signs it in. The preferred zone is only recorded: zones
        are balanced by tier when the roles are assigned, so it is never honoured automatically."""
        if not self.registration_open():
            raise GameError("Registration is closed.", 403)
        needed = (config.env("REGISTRATION_CODE") or "").strip().lower()
        if needed:  # an invite: the organizers hand this code to the people who may register
            self._register_throttle(client)
            self.__dict__["_signups"][client].append(self.now())  # a wrong guess counts as an attempt, so the code cannot be brute-forced
            if not hmac.compare_digest(str(body.get("code") or "").strip().lower().encode("utf-8"), needed.encode("utf-8")):
                raise GameError("That event code is not right. Ask the organizers for it.", 403)
        name = _clean(body.get("name"), 40)
        if len(name) < 2:
            raise GameError("Give your team a name (2 to 40 characters).")
        for field in ("members", "emails"):
            if not isinstance(body.get(field) or [], list):
                raise GameError("Send %s as a list." % field)
        members = [_clean(m, 40) for m in (body.get("members") or [])][:2]
        if len(members) != 2 or not all(members):
            raise GameError("Both team members need a name.")
        emails = [_clean(e, 120).lower() for e in (body.get("emails") or []) if _clean(e, 120)]
        for email in emails:
            if not EMAIL.match(email):
                raise GameError("%s does not look like an e-mail address." % email)
        phone = re.sub(r"[^\d+]", "", str(body.get("phone") or ""))
        if phone and not re.fullmatch(r"\+?\d{7,15}", phone):
            raise GameError("Check the phone number.")
        if not emails and not phone:
            raise GameError("Give an e-mail address or a phone number so the organisers can reach you.")
        raw_tier = body.get("tier")
        if raw_tier is not None and not isinstance(raw_tier, str):
            raise GameError("Pick a skill tier: beginner, intermediate or advanced.")
        tier = (raw_tier or "").strip().lower() or "intermediate"
        if tier not in TIERS:
            raise GameError("Pick a skill tier: beginner, intermediate or advanced.")
        raw_colleges = body.get("colleges")
        if raw_colleges is not None and not isinstance(raw_colleges, list):
            raise GameError("Send colleges as a list.")
        colleges = [_clean(c, 100) for c in (raw_colleges or [])][:2]
        college_1 = colleges[0] if len(colleges) > 0 else _clean(body.get("college"), 100)
        college_2 = colleges[1] if len(colleges) > 1 else college_1
        college_combined = _clean(body.get("college"), 200) or (
            college_1 if college_1.lower() == college_2.lower() else " / ".join(c for c in (college_1, college_2) if c)
        )
        if not body.get("consent"):
            raise GameError("Accept the fair-play protocol to register.")
        try:
            zone_pref = int(body.get("zone_pref")) if body.get("zone_pref") not in (None, "") else None
        except (TypeError, ValueError):
            zone_pref = None
        if zone_pref is not None and not 1 <= zone_pref <= config.MAX_ZONES:
            zone_pref = None
        self._register_throttle(client)
        with self.db.tx():
            if self.db.one("SELECT 1 FROM teams WHERE lower(name) = ?", (name.lower(),)):
                raise GameError("That team name is taken. Add something to make it yours.", 409)
            if self.demo and self.db.scalar("SELECT COUNT(*) FROM registrations WHERE source = 'web'", default=0) >= DEMO_REGISTRATIONS:
                raise GameError("The demo already has plenty of visitor teams. It clears when the next event starts.", 429)
            team_id, pin = self.add_team(self._next_team_id(), name, members, phone or emails[0], tier, allow_started=self.demo)
            self.db.execute("INSERT OR REPLACE INTO registrations (team_id, college, college_1, college_2, phone, emails, zone_pref, consent, source, created_at) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?, 1, 'web', ?)",
                            (team_id, college_combined, college_1, college_2, phone, dumps(emails), zone_pref, self.now()))
            self.db.audit("public", "team_registered", team_id, {"tier": tier})
        self.__dict__["_signups"][client].append(self.now())
        token, team = self._open_team_session(self.team(team_id))
        return {"token": token, "team": team, "pin": pin, "zone": team["zone"], "zone_name": zone_name(team["zone"])}

    def registrations_csv(self):
        out = io.StringIO()
        writer = SheetWriter(out)
        writer.writerow(["team", "name", "member_1", "member_2", "email_1", "email_2", "phone", "college", "college_1", "college_2", "tier", "zone_preference", "registered_at"])
        for r in self.db.query("SELECT t.id, t.name, t.members, t.tier, g.* FROM registrations g JOIN teams t ON t.id = g.team_id ORDER BY t.id"):
            members, emails = loads(r["members"], []), loads(r["emails"], [])
            writer.writerow([r["id"], r["name"], *(members + ["", ""])[:2], *(emails + ["", ""])[:2], r["phone"], r["college"], r["college_1"], r["college_2"], r["tier"], r["zone_pref"], r["created_at"]])
        return out.getvalue()

    # ------------------------------------------------------------------------------------ lobby
    def lobby(self, team_id):
        me = self.team(team_id)
        ev = self.event()
        rows = self.db.query("SELECT id, name, members, zone, doctor, status FROM teams ORDER BY id")
        zones = {}
        for r in rows:
            if r["zone"] is None:
                continue
            z = zones.setdefault(r["zone"], {"zone": r["zone"], "name": zone_name(r["zone"]), "teams": 0, "ready": 0})
            z["teams"] += 1
            z["ready"] += 1 if _ready(r) else 0
        roster = [{"id": r["id"], "name": r["name"], "members": _first_names(r["members"]), "ready": _ready(r),
                   "out": r["status"] != "active", "you": r["id"] == team_id} for r in rows if me["zone"] and r["zone"] == me["zone"]]
        moderator = self.db.scalar("SELECT username FROM staff WHERE role = 'moderator' AND zone = ?", (me["zone"],)) if me["zone"] else None
        mine = self.db.one("SELECT college FROM registrations WHERE team_id = ?", (team_id,)) or {}
        return {"now": self.now(), "you": team_id, "zone": me["zone"], "zone_name": zone_name(me["zone"]), "moderator": moderator,
                "roster": roster, "zones": sorted(zones.values(), key=lambda z: z["zone"]), "registered": len(rows),
                "status": ev["status"], "round": ev["round_no"], "reveal_open": bool(ev["reveal_open"]), "start_at": self.start_time(),
                "squad": {"name": me["name"], "members": _first_names(me["members"]), "college": mine.get("college", "")}}

    # ------------------------------------------------------------------------------------ demo
    def demo_login(self, role):
        """One tap into a sample team on a public demo, so a visitor can see the Crewmate or the Impostor screens."""
        if not self.demo:
            raise GameError("Not available.", 404)
        role = role if role in ("crewmate", "impostor") else "crewmate"
        row = self.db.one("SELECT * FROM teams WHERE role = ? AND status = 'active' AND zone IS NOT NULL ORDER BY (id = 'T05') DESC, id LIMIT 1", (role,))
        if not row:
            raise GameError("No %s team has been assigned yet." % role, 404)
        return self._open_team_session(row)
