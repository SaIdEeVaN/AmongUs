"""In-process bot event for hosted demos and quick local runs: no HTTP, no git, no pytest.

Same behaviours as sim/bots.py (sabotage, patches arriving and being applied or fixed, tests, tools, clue,
vote, ejection, ghosts, reactor, finale), but a team's progress is a small model (which bugs it has fixed,
which patches are live on its laptop) and its upload is a tiny verdict zip. The server's lite scorer reads
that verdict, so NOTHING here executes code and the public demo has no remote-code-execution surface.

The real pipeline is proved by sim/bots.py and the end-to-end tests; this exists so a free 0.1-CPU instance
can show the whole event.
"""
import hashlib
import io
import json
import random
import re
import time
import zipfile

from amongus import config
from amongus.engine import GameError

FIX_SKILL = {"beginner": 0.55, "intermediate": 0.8, "advanced": 0.95}
SABOTAGE_FIX = {"beginner": 0.4, "intermediate": 0.65, "advanced": 0.9}
MODULES = ("accounts", "inventory", "shipping", "billing", "reports")


def verdict_zip(passed, visible=True, lint=True):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("result.json", json.dumps({"passed": passed, "visible": visible, "lint": lint}))
        archive.writestr("orbitmart/accounts.py", "# demo team copy\n")
    return buffer.getvalue()


class LiteTeam:
    def __init__(self, game, row, seed):
        self.g, self.id, self.tier = game, row["id"], row["tier"]
        self.rng = random.Random("%s:%s" % (seed, self.id))
        self.round = None

    # -------------------------------------------------------------------------------- per round
    def new_round(self, number):
        info = self.g.pack.round(number)
        self.round = number
        self.organic = {bug["id"]: bug for bug in info["organic"]}
        skill = FIX_SKILL[self.tier]
        self.fix_plan = sorted((self.rng.uniform(60, 1150), bug["id"]) for bug in info["organic"] if self.rng.random() < skill)
        self.solved, self.live, self.sab_plan = set(), {}, {}
        self.tests_at = sorted(self.rng.uniform(150, 1200) for _ in range(3))
        self.tests_done = 0
        self.submitted = self.voted = self.whispered = self.reactor_tried = False
        self.tools = set()
        self.sabotage_times = sorted(self.rng.uniform(5, 800) for _ in range(2))
        self.sabotages = 0
        self.reactor_due = self.rng.uniform(30, 150)

    def verdict(self):
        broken, visible_red = set(), False
        for bug_id, bug in self.organic.items():
            if bug_id not in self.solved:
                broken |= set(bug["detect"])
                visible_red = visible_red or bug["visible"]
        for entry in self.live.values():
            broken |= set(entry["detect"])
            visible_red = visible_red or entry["visible"]
        return {"passed": [t for t in self.g.pack.suite(self.round) if t not in broken], "visible": not visible_red}

    def modules(self):
        report = {m: {"passed": 3, "failed": 0} for m in MODULES}
        for bug_id, bug in self.organic.items():
            if bug_id not in self.solved and bug["visible"]:
                report[bug["module"]]["failed"] += 1
        for entry in self.live.values():
            if entry["visible"]:
                report[entry["module"]]["failed"] += 1
        return report

    # -------------------------------------------------------------------------------- one step
    def step(self, rt):
        g = self.g
        team = g.team(self.id)
        ev = g.event()
        if ev["status"] != "running" or ev["paused_at"]:
            return
        if self.round != ev["round_no"]:
            self.new_round(ev["round_no"])
        role, active = team["role"], team["status"] == "active"
        try:
            if active and role in ("crewmate", "detective"):
                self.receive_patches()
            for due, bug_id in list(self.fix_plan):
                if rt >= due:
                    self.fix_plan.remove((due, bug_id))
                    self.solved.add(bug_id)
            for patch_id, due in list(self.sab_plan.items()):
                if rt >= due:
                    del self.sab_plan[patch_id]
                    self.live.pop(patch_id, None)
            while self.tests_done < len(self.tests_at) and rt >= self.tests_at[self.tests_done]:
                self.tests_done += 1
                g.ship_test_report(self.id, self.modules())
            self.use_tools(rt, role, active)
            if role == "impostor" and active:
                self.sabotage(rt)
            if active and role in ("crewmate", "detective"):
                self.maybe_reactor(rt)
            if not self.submitted and rt >= config.HARD_STOP - 2:
                self.submitted = True
                verdict = self.verdict()
                g.ship_submit(self.id, verdict_zip(verdict["passed"], verdict["visible"]), "final", trusted=True)
            if config.VOTING_AT <= rt < config.VOTING_LOCK and not self.voted and active:
                self.vote(role)
            if not active and not self.whispered and config.DISCUSSION_AT <= rt < config.VOTING_LOCK and role in ("crewmate", "detective"):
                self.whispered = True
                g.post_whisper(self.id, "billing felt wrong around the second drop")
        except GameError:
            pass  # a refused action is part of the game, never a reason to stop the demo

    def receive_patches(self):
        for patch in self.g.ship_pending(self.id):
            self.g.ship_applied(self.id, patch["id"], "applied")
            kind, entry = self.g.pack.find(self.round, patch["patch"] or "")
            if kind == "sabotage":
                self.live[patch["patch"]] = entry
                if self.rng.random() < SABOTAGE_FIX[self.tier]:
                    self.sab_plan[patch["patch"]] = self.g.rt() + self.rng.uniform(40, 420)

    def use_tools(self, rt, role, active):
        g = self.g
        if not active:
            return
        if role == "detective" and "detective" not in self.tools and rt > 700:
            self.tools.add("detective")
            g.use_detective(self.id, self.rng.choice(MODULES))
        if role in ("crewmate", "detective") and "scan" not in self.tools and rt > 900:
            self.tools.add("scan")
            g.ship_scan(self.id)
        if self.tier == "beginner" and "hint" not in self.tools and rt > 500 and self.rng.random() < 0.02:
            self.tools.add("hint")
            g.use_hint(self.id)

    def sabotage(self, rt):
        g = self.g
        if self.sabotages >= 2 or self.sabotages >= len(self.sabotage_times) or rt < self.sabotage_times[self.sabotages]:
            return
        state = g.sabotage_state(self.id)
        if not state.get("open"):
            return
        self.sabotages += 1
        if self.rng.random() < 0.2:
            g.submit_sabotage(self.id, self.rng.choice(state["herrings"])["id"], herring=True)
            return
        options = [m for m in state["menu"] if not m["locked"]]
        pool = [m for m in options if m["tier"] != "critical"] or options
        if self.round >= 3 and self.rng.random() < 0.3:
            pool = [m for m in options if m["tier"] == "critical"] or pool
        pick = self.rng.choice(pool)
        g.submit_sabotage(self.id, pick["id"], vent=(not state["vent_used"]) and self.rng.random() < 0.12)
        if self.sabotages == 1 and self.rng.random() < 0.6:
            g.send_backchannel(self.id, "I'm hitting %s" % pick["id"])
        if self.round == config.LAST_STAND_ROUND and state["last_stand"]["available"] and rt > 500:
            critical = next((m for m in state["menu"] if m["tier"] == "critical"), None)
            if critical:
                g.submit_sabotage(self.id, critical["id"], last_stand=True)

    def maybe_reactor(self, rt):
        """If a meltdown is live in this zone, most Crewmate teams try to fix it once, a few seconds in."""
        if self.reactor_tried:
            return
        zone = self.g.team(self.id)["zone"]
        alert = next((a for a in self.g._reactor_block() if a["zone"] == zone), None)
        if not alert:
            return
        start = alert["ends_rt"] - config.REACTOR_COUNTDOWN
        if rt < start + self.reactor_due:
            return
        self.reactor_tried = True
        if self.rng.random() < SABOTAGE_FIX[self.tier]:
            events = self.g.db.query("SELECT detect FROM sabotage_events WHERE zone = ? AND round_no = ? AND kind = 'reactor' AND status = 'released'", (zone, self.round))
            detect = sorted({test for e in events for test in json.loads(e["detect"])})
            self.g.ship_reactor_check(self.id, verdict_zip(detect), trusted=True)

    def vote(self, role):
        g = self.g
        self.voted = True
        state = g.team_state(self.id)
        candidates = [c["id"] for c in state["voting"]["candidates"]]
        clue = (state.get("clue") or {}).get("text", "")
        cleared = set(re.findall(r"T\d+", clue)) if any(w in clue for w in ("not", "rule out", "Clear")) else set()
        suspects = [c for c in candidates if c not in cleared] or candidates
        focus = suspects[int(hashlib.md5(("%d:%s" % (self.round, state["team"]["zone"])).encode()).hexdigest(), 16) % len(suspects)]
        if role == "impostor":
            ally = g.team(self.id)["ally"]
            pick = None if self.rng.random() < 0.4 else self.rng.choice([c for c in candidates if c != ally] or candidates)
        else:
            pick = focus if self.rng.random() < 0.6 else self.rng.choice(suspects)
        module = re.search(r"(accounts|inventory|shipping|billing|reports)", clue)
        window = 2 if "4 and minute 9" in clue else (3 if "9 and minute 14" in clue else (1 if "minute 0" in clue else None))
        g.cast_vote(self.id, pick, module.group(1) if module else None, window)


class LiteEvent:
    """Plays whole events forever (or once): the bots plus the MC, the moderators and the admin."""

    def __init__(self, game, loop=True, dwell=75, tick=0.4):
        self.g, self.loop, self.dwell, self.tick = game, loop, dwell, tick
        self.stop = False

    def finale_show(self, team_count):
        """Seconds the projector spends on the reveal wall and the replay before it reaches the results.
        Mirrors the timings in portal/src/Projector.jsx (0.32 s a team plus 2.5 s, then 10 s a zone). `dwell` is how long
        the results then stay up, so a loop never restarts the event before the prizes have been on screen."""
        zones = self.g.db.scalar("SELECT COUNT(DISTINCT zone) FROM teams WHERE zone IS NOT NULL", default=1) or 1
        return team_count * 0.32 + 2.5 + zones * 10

    def build(self):
        seed = "%.3f" % time.time()
        return [LiteTeam(self.g, row, seed) for row in self.g.db.query("SELECT id, tier FROM teams ORDER BY id")]

    def run(self):
        g = self.g
        g.snapshot("demo-start")
        teams = self.build()
        chaos_done, finale_at = set(), None
        while not self.stop:
            try:
                ev = g.event()
                if ev["status"] in ("setup", "break"):
                    if ev["status"] == "setup":
                        g.open_reveal("demo")
                    if not g.queue_stats().get("queued") and not g.queue_stats().get("running"):
                        time.sleep(1.5)
                        g.start_round(ev["round_no"] + 1, "demo")
                elif ev["status"] == "running":
                    rt = g.rt(ev)
                    g.tick()
                    for team in teams:
                        team.step(rt)
                    self.moderate(ev, rt, chaos_done)
                elif ev["status"] == "finished":
                    if finale_at is None:
                        finale_at = time.time()
                        g.start_finale("demo")
                    elif self.loop and time.time() - finale_at > self.dwell + self.finale_show(len(teams)):
                        g.restore_snapshot("demo-start", keep_sessions=True)
                        if g.event()["paused_at"]:  # the snapshot was taken mid-round: it comes back paused
                            g.resume("demo")
                        teams, chaos_done, finale_at = self.build(), set(), None
            except Exception as error:  # the demo must outlive any single surprise
                print("lite demo:", repr(error))
            time.sleep(self.tick)

    def moderate(self, ev, rt, chaos_done):
        g = self.g
        if rt > 8 and ev["round_no"] not in chaos_done:
            chaos_done.add(ev["round_no"])
            try:
                g.announce_chaos("demo")
            except GameError:
                pass
        for clue in g.db.query("SELECT * FROM clues WHERE round_no = ? AND status = 'draft'", (ev["round_no"],)):
            if rt >= config.CLUE_DRAFT_AT + 5:
                quiet_first_time = clue["reroll"] == 0 and clue["level"] == 0  # a moderator rerolls a dull quiet-round clue once
                g.review_clue(clue["id"], not quiet_first_time, "demo", None)
        for whisper in g.db.query("SELECT id FROM whispers WHERE kind = 'whisper' AND status = 'pending'"):
            g.review_whisper(whisper["id"], True, "demo")
        for row in g.db.query("SELECT zone FROM ejections WHERE round_no = ? AND status = 'pending'", (ev["round_no"],)):
            g.confirm_ejection(row["zone"], "demo")
