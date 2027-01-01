"""Event security monitoring: fullscreen exits, tab switches, focus loss, and reconnects.

Privacy & fairness rules:
  * Violations are logged strictly for organizer review — never used to disqualify teams automatically.
  * Monitoring automatically stops once the event reaches status 'finished'.
  * Overlapping browser events (blur + visibilitychange + fullscreenchange firing milliseconds apart)
    are collapsed server-side so a single Alt-Tab or Esc press does not inflate violation counts.
  * WebSocket nudges carry only version numbers; full violation logs remain behind admin_only HTTP.
"""
from .engine import GameError

SECURITY_KINDS = {
    "fullscreen_exit": ("Fullscreen Exit", 3),
    "tab_hidden": ("Tab Switched", 2),
    "reconnect_outside_fullscreen": ("Reconnect Outside Fullscreen", 2),
    "window_blur": ("Window Focus Lost", 1),
}

SAME_KIND_DEDUP_SECONDS = 10.0
BURST_COLLAPSE_SECONDS = 4.0
HTTP_RECENT_SECONDS = 25.0


class SecurityMixin:
    def note_team_seen(self, team_id):
        """Lightweight in-memory heartbeat updated on authenticated /api/state reads (no DB write)."""
        if not team_id:
            return
        seen = self.__dict__.setdefault("_team_seen", {})
        seen[team_id] = self.now()

    def _team_connection_status(self, team_id, ws_online, seen_map, stamp):
        if team_id in ws_online:
            return "online"
        last = seen_map.get(team_id)
        if last is not None and stamp - last <= HTTP_RECENT_SECONDS:
            return "polling"
        return "offline"

    def record_security_event(self, team_id, kind, detail=""):
        team = self.team(team_id)
        ev = self.event()
        if ev["status"] == "finished":
            return {"recorded": False, "reason": "event_finished", "monitoring_active": False}
        if not isinstance(kind, str) or kind not in SECURITY_KINDS:
            raise GameError("Unknown security event type.", 400)
        clean_detail = " ".join(str(detail or "").split())[:200]
        stamp = self.now()
        self.note_team_seen(team_id)
        _, priority = SECURITY_KINDS[kind]

        created_id = None
        upgraded = False
        with self.db.tx():
            # Suppress identical event within the dedup window.
            same = self.db.one(
                "SELECT id, created_at FROM security_events "
                "WHERE team_id = ? AND kind = ? AND dismissed_at IS NULL "
                "ORDER BY id DESC LIMIT 1",
                (team_id, kind),
            )
            if same and stamp - same["created_at"] < SAME_KIND_DEDUP_SECONDS:
                return {
                    "recorded": False,
                    "deduplicated": True,
                    "event_id": same["id"],
                    "kind": kind,
                    "monitoring_active": True,
                }

            # Collapse overlapping burst triggers (e.g. blur + tab_hidden + fullscreen_exit).
            burst = self.db.one(
                "SELECT id, kind, detail, created_at FROM security_events "
                "WHERE team_id = ? AND dismissed_at IS NULL "
                "ORDER BY id DESC LIMIT 1",
                (team_id,),
            )
            if burst and stamp - burst["created_at"] < BURST_COLLAPSE_SECONDS:
                prev_priority = SECURITY_KINDS.get(burst["kind"], ("", 0))[1]
                if priority > prev_priority:
                    merged_detail = clean_detail or burst["detail"]
                    if burst["kind"] not in merged_detail:
                        merged_detail = ("%s (+%s)" % (merged_detail, burst["kind"]))[:200]
                    self.db.execute(
                        "UPDATE security_events SET kind = ?, detail = ? WHERE id = ?",
                        (kind, merged_detail, burst["id"]),
                    )
                    created_id = burst["id"]
                    upgraded = True
                else:
                    return {
                        "recorded": False,
                        "deduplicated": True,
                        "event_id": burst["id"],
                        "kind": burst["kind"],
                        "monitoring_active": True,
                    }
            else:
                cur = self.db.execute(
                    "INSERT INTO security_events (team_id, zone, round_no, kind, detail, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (team_id, team["zone"], ev["round_no"], kind, clean_detail, stamp),
                )
                created_id = cur.lastrowid
                self.db.audit(
                    team_id,
                    "security_event",
                    kind,
                    {"zone": team["zone"], "round": ev["round_no"], "event_id": created_id},
                )

        self.touch()
        return {
            "recorded": True,
            "upgraded": upgraded,
            "event_id": created_id,
            "kind": kind,
            "monitoring_active": True,
        }

    def dismiss_security_event(self, event_id, actor):
        stamp = self.now()
        with self.db.tx():
            row = self.db.one("SELECT id, team_id, kind, dismissed_at FROM security_events WHERE id = ?", (event_id,))
            if not row:
                raise GameError("Security event not found.", 404)
            if row["dismissed_at"] is None:
                self.db.execute(
                    "UPDATE security_events SET dismissed_at = ?, dismissed_by = ? WHERE id = ?",
                    (stamp, actor, event_id),
                )
                self.db.audit(actor, "security_dismiss", row["team_id"], {"event_id": event_id, "kind": row["kind"]})
        self.touch()
        return {"ok": True, "id": event_id, "dismissed_at": stamp, "dismissed_by": actor}

    def security_overview(self, limit=250):
        ev = self.event()
        stamp = self.now()
        hub = getattr(self, "hub", None)
        ws_online = hub.online_team_ids() if hub is not None else set()
        seen_map = getattr(self, "_team_seen", {})

        teams = self.db.query("SELECT id, name, zone, status FROM teams ORDER BY zone, id")
        team_map = {t["id"]: t for t in teams}

        agg_rows = self.db.query(
            "SELECT team_id, COUNT(*) AS total_count, "
            "SUM(CASE WHEN dismissed_at IS NULL THEN 1 ELSE 0 END) AS active_count, "
            "MAX(created_at) AS last_event_at "
            "FROM security_events GROUP BY team_id"
        )
        agg_map = {r["team_id"]: r for r in agg_rows}

        raw_events = self.db.query(
            "SELECT id, team_id, zone, round_no, kind, detail, created_at, dismissed_at, dismissed_by "
            "FROM security_events ORDER BY id DESC LIMIT ?",
            (max(1, min(int(limit), 500)),),
        )
        events = []
        for r in raw_events:
            t = team_map.get(r["team_id"])
            agg = agg_map.get(r["team_id"])
            events.append({
                "id": r["id"],
                "team_id": r["team_id"],
                "team_name": t["name"] if t else r["team_id"],
                "zone": r["zone"] if r["zone"] is not None else (t["zone"] if t else None),
                "round_no": r["round_no"],
                "kind": r["kind"],
                "label": SECURITY_KINDS.get(r["kind"], (r["kind"], 0))[0],
                "detail": r["detail"],
                "created_at": r["created_at"],
                "dismissed_at": r["dismissed_at"],
                "dismissed_by": r["dismissed_by"],
                "team_active_total": int(agg["active_count"] or 0) if agg else 0,
                "team_total": int(agg["total_count"] or 0) if agg else 0,
                "connection_status": self._team_connection_status(r["team_id"], ws_online, seen_map, stamp),
            })

        totals_by_team = []
        online_teams = 0
        flagged_teams = 0
        for t in teams:
            conn = self._team_connection_status(t["id"], ws_online, seen_map, stamp)
            if conn in ("online", "polling"):
                online_teams += 1
            agg = agg_map.get(t["id"])
            active_count = int(agg["active_count"] or 0) if agg else 0
            total_count = int(agg["total_count"] or 0) if agg else 0
            if active_count > 0:
                flagged_teams += 1
            if total_count > 0:
                totals_by_team.append({
                    "team_id": t["id"],
                    "team_name": t["name"],
                    "zone": t["zone"],
                    "active_count": active_count,
                    "total_count": total_count,
                    "last_event_at": agg["last_event_at"],
                    "connection_status": conn,
                })
        totals_by_team.sort(key=lambda r: (-r["active_count"], -r["total_count"], r["team_id"]))

        active_events = sum(int(r["active_count"] or 0) for r in agg_rows)
        total_events = sum(int(r["total_count"] or 0) for r in agg_rows)
        return {
            "now": stamp,
            "event_status": ev["status"],
            "round": ev["round_no"],
            "monitoring_active": ev["status"] != "finished",
            "summary": {
                "active_events": active_events,
                "dismissed_events": max(0, total_events - active_events),
                "total_events": total_events,
                "flagged_teams": flagged_teams,
                "online_teams": online_teams,
                "registered_teams": len(teams),
            },
            "totals_by_team": totals_by_team,
            "events": events,
        }
