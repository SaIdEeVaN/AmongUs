"""The after-game report: what happened to one team, round by round, once nothing is secret any more.

It stays shut until the finale reaches the results, because it names saboteurs and voters. It is read from the score ledger and the
event tables, so it always agrees with the leaderboard, including a judge's late corrections.
"""
from .db import loads
from .engine import GameError

LABELS = {
    "organic": "Bugs fixed", "cover_fix": "Cover fixes (half points)", "ghost_fix": "Ghost fixes (half points)",
    "sabotage_fix": "Sabotage repaired", "sabotage_fix_first": "Among the first to repair", "visible_green": "All visible tests green",
    "lint_clean": "Clean code", "survive": "Survived the round", "sabotage": "Your sabotage holding", "misdirection": "Zone ejected a Crewmate",
    "vote_impostor": "Voted for an Impostor", "vote_evidence": "Evidence matched", "reactor_fix": "Reactor repaired",
    "reactor_penalty": "Reactor left unrepaired", "hint": "Hint token", "smear": "Smear tip", "strategy": "Strategy award", "adjust": "Judge's adjustment",
}


class ReportMixin:
    def team_report(self, team_id):
        ev = self.event()
        if not self.revealed(ev):
            raise GameError("Your report opens after the finale, when the projector shows the results.", 409)
        team = self.team(team_id)
        names = {t["id"]: t["name"] for t in self.db.query("SELECT id, name FROM teams")}
        roles = {t["id"]: t["role"] for t in self.db.query("SELECT id, role FROM teams")}
        board = self.leaderboard()
        rank = next((i for i, row in enumerate(board, 1) if row["id"] == team_id), None)
        rounds = []
        for row in self.db.query("SELECT round_no FROM rounds WHERE finalized = 1 ORDER BY round_no"):
            rounds.append(self._report_round(team, row["round_no"], names, roles))
        return {
            "team": {"id": team_id, "name": team["name"], "zone": team["zone"], "role": team["role"], "status": team["status"],
                     "ejected_round": team["ejected_round"]},
            "total": next((row["total"] for row in board if row["id"] == team_id), 0), "rank": rank, "teams": len(board), "rounds": rounds,
        }

    def _report_round(self, team, number, names, roles):
        team_id, zone = team["id"], team["zone"]
        ledger = self.db.query("SELECT category, points, ref, note FROM scores WHERE team_id = ? AND round_no = ? ORDER BY id", (team_id, number))
        lines = {}
        for entry in ledger:
            line = lines.setdefault(entry["category"], {"category": entry["category"], "points": 0, "count": 0,
                                                        "label": LABELS.get(entry["category"], entry["category"].replace("_", " ").capitalize())})
            line["points"] = round(line["points"] + entry["points"], 2)
            line["count"] += 1
        titles = {bug["id"]: {"title": bug["title"], "module": bug["module"]} for bug in self.pack.organic(number)}
        fixed = [titles[e["ref"]] for e in ledger if e["category"] in ("organic", "cover_fix", "ghost_fix") and e["ref"] in titles]
        repaired = {e["ref"] for e in ledger if e["category"] == "sabotage_fix"}
        out_before = team["ejected_round"] is not None and team["ejected_round"] < number
        hit_by, sent = [], []
        events = self.db.query("SELECT id, team_id, title, module, kind, zone FROM sabotage_events WHERE round_no = ? AND status = 'released' "
                               "AND kind != 'red_herring' AND zone = ? ORDER BY release_rt, id", (number, zone))
        skipped = {r["event_id"] for r in self.db.query("SELECT event_id FROM deliveries WHERE team_id = ? AND status = 'skipped'", (team_id,))}
        for event in events:
            if event["team_id"] == team_id:
                fixers = self.db.scalar("SELECT COUNT(*) FROM scores WHERE category = 'sabotage_fix' AND ref = ?", (str(event["id"]),), default=0)
                sent.append({"title": event["title"], "module": event["module"], "kind": event["kind"], "repaired_by": fixers})
            elif team["role"] != "impostor" and not out_before and event["id"] not in skipped:
                hit_by.append({"title": event["title"], "module": event["module"], "kind": event["kind"], "by": event["team_id"],
                               "by_name": names.get(event["team_id"]), "repaired": str(event["id"]) in repaired})
        ballot = self.db.one("SELECT target FROM votes WHERE round_no = ? AND voter = ?", (number, team_id))
        voted = None
        if ballot:
            target = ballot["target"]
            voted = {"id": target, "name": names.get(target) if target else "Skip", "was_impostor": roles.get(target) == "impostor"}
        against = [{"id": v["voter"], "name": names.get(v["voter"])} for v in
                   self.db.query("SELECT voter FROM votes WHERE round_no = ? AND target = ? ORDER BY voter", (number, team_id))]
        info = self.pack.round(number)
        return {"round": number, "title": info.get("title", ""), "points": round(sum(e["points"] for e in ledger), 2),
                "lines": sorted(lines.values(), key=lambda line: -line["points"]), "fixed": fixed, "bugs": len(titles), "hit_by": hit_by,
                "sent": sent, "voted": voted, "votes_against": against, "ejected": team["ejected_round"] == number}
