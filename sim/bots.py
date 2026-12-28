"""Bot teams and a director that run a whole event against a live server, over the real HTTP API.

    python -m sim.bots --url http://127.0.0.1:8000 --teams 60

Every bot is a real client: it logs in, uses the `ship` module to fetch the release, apply signed patches
with git, run the visible tests and upload, and it fixes bugs by applying the pack's solution diffs. Bots only
know what their role lets them know. The Director plays the MC, the five moderators and the admin.
This is also the playbook's 60-client load script and its mock-round acceptance check.
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ship"))
import ship as shiplib  # noqa: E402

FIX_SKILL = {"beginner": 0.55, "intermediate": 0.8, "advanced": 0.95}
SABOTAGE_FIX = {"beginner": 0.4, "intermediate": 0.65, "advanced": 0.9}


class Stats:
    def __init__(self):
        self.lock = threading.Lock()
        self.counts = {}
        self.errors = []

    def bump(self, key, n=1):
        with self.lock:
            self.counts[key] = self.counts.get(key, 0) + n

    def error(self, who, message):
        with self.lock:
            self.errors.append("%s: %s" % (who, message))


class Bot(threading.Thread):
    def __init__(self, url, team, pin, tier, pack_dir, root, stats, stop, seed=1):
        super().__init__(daemon=True, name="bot-" + team)
        self.team, self.tier, self.pack_dir, self.stats, self.stop_event = team, tier, Path(pack_dir), stats, stop
        self.rng = random.Random("%s:%s" % (seed, team))
        self.ship = shiplib.Ship(Path(root) / "home" / team)
        self.ship.config["root"] = str(Path(root) / "work" / team)  # every bot needs its own folder
        self.ship.login(url, team, pin)
        self.manifest = json.loads((self.pack_dir / "manifest.json").read_text())
        self.round = None

    # --- per-round plan -------------------------------------------------------------------------------
    def new_round(self, number):
        self.round = number
        info = self.manifest["rounds"][str(number)]
        skill = FIX_SKILL[self.tier]
        self.workdir, _n, _fresh = self.ship.start()
        self.fixes = []  # (rt, kind, payload)
        for bug in info["organic"]:
            if self.rng.random() < skill:
                self.fixes.append((self.rng.uniform(60, 1150), "organic", bug["fix"]))
        self.tests_at = sorted(self.rng.uniform(150, 1200) for _ in range(3))
        self.sab_fix = {}
        self.done_fixes, self.done_tests = set(), set()
        self.submitted = False
        self.role_info = None
        self.did_voting = False
        self.detective_done = self.hint_done = self.scan_done = self.whispered = False
        self.sabotage_plan = sorted(self.rng.uniform(5, 800) for _ in range(2))
        self.sabotages_sent = 0
        self.rt_last = 0

    def api(self, method, path, body=None):
        return self.ship.call(method, path, body=body)

    # --- behaviours -----------------------------------------------------------------------------------
    def reveal(self):
        if self.role_info is None:
            status, data = self.api("POST", "/api/role/reveal")
            self.role_info = data if status == 200 else {"role": "unknown"}
        return self.role_info

    def do_patches(self, st):
        if st["team_status"] != "active" or self.role_info.get("role") == "impostor":
            return
        for patch_id, result, _detail in self.ship.watch_once(self.workdir):
            self.stats.bump("patch_" + result)
            if result == "applied" and not patch_id.startswith("H-"):
                if self.rng.random() < SABOTAGE_FIX[self.tier]:
                    self.sab_fix[patch_id] = self.rt_last + self.rng.uniform(40, 420)

    def do_fixes(self, rt):
        for index, (due, _kind, rel) in enumerate(self.fixes):
            if index not in self.done_fixes and rt >= due:
                self.done_fixes.add(index)
                status, _ = shiplib.apply_patch(self.workdir, (self.pack_dir / rel).read_text(), self.ship.server_config["editable"])
                self.stats.bump("organic_" + status)
        for patch_id, due in list(self.sab_fix.items()):
            if rt >= due:
                del self.sab_fix[patch_id]
                entry = next((s for s in self.manifest["rounds"][str(self.round)]["sabotage"] if s["id"] == patch_id), None)
                if entry:
                    status, _ = shiplib.apply_patch(self.workdir, (self.pack_dir / entry["revert"]).read_text(), self.ship.server_config["editable"])
                    self.stats.bump("sabotage_fix_" + status)

    def do_tests(self, rt):
        for index, due in enumerate(self.tests_at):
            if index not in self.done_tests and rt >= due:
                self.done_tests.add(index)
                try:
                    self.ship.run_tests(self.workdir)
                    self.stats.bump("tests_run")
                except shiplib.ShipError:
                    pass

    def do_tools(self, rt):
        role = self.role_info.get("role")
        if role == "detective" and not self.detective_done and rt > 700:
            self.detective_done = True
            self.api("POST", "/api/role/detective", {"module": self.rng.choice(["accounts", "inventory", "shipping", "billing", "reports"])})
        if role in ("crewmate", "detective") and not self.scan_done and rt > 900:
            self.scan_done = True
            self.api("GET", "/api/tools/scan")
        if self.tier == "beginner" and not self.hint_done and rt > 500 and self.rng.random() < 0.02:
            self.hint_done = True
            self.api("POST", "/api/tools/hint")

    def do_sabotage(self, rt):
        if self.role_info.get("role") != "impostor" or self.sabotages_sent >= 2:
            return
        if self.sabotages_sent < len(self.sabotage_plan) and rt >= self.sabotage_plan[self.sabotages_sent]:
            status, menu = self.api("GET", "/api/role/sabotage")
            if status != 200 or not menu.get("open"):
                return
            roll = self.rng.random()
            if roll < 0.2:
                choice = {"patch": self.rng.choice(menu["herrings"])["id"], "herring": True}
            else:
                options = [m for m in menu["menu"] if not m["locked"]]
                pool = [m for m in options if m["tier"] != "critical"] or options
                if self.round >= 3 and self.rng.random() < 0.3:
                    pool = [m for m in options if m["tier"] == "critical"] or pool
                choice = {"patch": self.rng.choice(pool)["id"], "vent": (not menu["vent_used"]) and self.rng.random() < 0.12}
            status, _ = self.api("POST", "/api/role/sabotage", choice)
            self.sabotages_sent += 1
            self.stats.bump("sabotage_" + ("queued" if status == 200 else "refused"))
            if self.sabotages_sent == 1 and self.rng.random() < 0.6:
                self.api("POST", "/api/role/backchannel", {"text": "I'm hitting %s" % choice["patch"]})
        if self.round == 5 and menu_last_stand(self) and rt > 500:
            self.api("POST", "/api/role/sabotage", {"patch": last_stand_patch(self), "last_stand": True})

    def do_vote(self, st):
        event = st["event"]
        if self.did_voting or not st["voting"]["open"] or event["phase"] != "voting":
            return
        self.did_voting = True
        candidates = [c["id"] for c in st["voting"]["candidates"]]
        clue = (st.get("clue") or {}).get("text", "")
        cleared = set(re.findall(r"T\d+", clue)) if "not" in clue or "rule out" in clue or "Clear" in clue else set()
        suspects = [c for c in candidates if c not in cleared] or candidates
        focus = suspects[int(hashlib.md5(("%d:%s" % (self.round, st["team"]["zone"])).encode()).hexdigest(), 16) % len(suspects)]
        role = self.role_info.get("role")
        if role == "impostor":
            pick = None if self.rng.random() < 0.4 else self.rng.choice([c for c in candidates if c != (self.role_info.get("ally") or {}).get("id")] or candidates)
        else:
            pick = focus if self.rng.random() < 0.6 else self.rng.choice(suspects)
        module = re.search(r"(accounts|inventory|shipping|billing|reports)", clue)
        window = 2 if "4 and minute 9" in clue else (3 if "9 and minute 14" in clue else (1 if "minute 0" in clue else None))
        status, _ = self.api("POST", "/api/vote", {"target": pick, "module": module.group(1) if module else None, "window": window})
        self.stats.bump("votes_cast" if status == 200 else "votes_refused")

    def do_whisper(self, st):
        if st["team"]["ghost"] and not self.whispered and st["event"]["phase"] in ("discussion", "voting"):
            self.whispered = True
            status, _ = self.api("POST", "/api/whisper", {"text": "billing felt wrong around the second drop"})
            self.stats.bump("whispers" if status == 200 else "whispers_refused")

    def do_submit(self, st):
        rt = st["rt"]
        if rt >= st["hard_stop"] - 2 and not self.submitted and st.get("uploads", True):
            self.submitted = True
            try:
                self.ship.submit(self.workdir, "final")
                self.stats.bump("final_submitted")
            except shiplib.ShipError as error:
                self.stats.error(self.team, str(error))

    # --- main loop ------------------------------------------------------------------------------------
    def run(self):
        try:
            self.ship.refresh()
        except shiplib.ShipError as error:
            self.stats.error(self.team, "setup: %s" % error)
            return
        while not self.stop_event.is_set():
            try:
                st = self.ship.status()
                if st["status"] != "running":
                    time.sleep(0.6)
                    continue
                if self.round != st["round"]:
                    self.ship.refresh()
                    self.new_round(st["round"])
                self.rt_last = rt = st["rt"]
                self.reveal()
                if not st["paused"]:
                    self.do_patches(st)
                    self.do_fixes(rt)
                    self.do_tests(rt)
                    self.do_tools(rt)
                    self.do_sabotage(rt)
                    full = self.api("GET", "/api/state")[1]
                    self.do_vote(full)
                    self.do_whisper(full)
                    self.do_submit({**st, "rt": rt})
            except shiplib.ShipError as error:
                self.stats.error(self.team, str(error))
            except Exception as error:  # a bot must never die in the middle of the event
                self.stats.error(self.team, "%s: %s" % (type(error).__name__, error))
            time.sleep(0.5 + self.rng.random() * 0.4)


def menu_last_stand(bot):
    status, menu = bot.api("GET", "/api/role/sabotage")
    return status == 200 and menu.get("last_stand", {}).get("available")


def last_stand_patch(bot):
    _, menu = bot.api("GET", "/api/role/sabotage")
    critical = [m for m in menu["menu"] if m["tier"] == "critical"]
    return critical[0]["id"] if critical else menu["menu"][0]["id"]


class Director(threading.Thread):
    """The MC, the moderators and the admin, automated."""

    def __init__(self, url, data_dir, stats, stop):
        super().__init__(daemon=True, name="director")
        self.url, self.stats, self.stop_event = url, stats, stop
        secrets = json.loads((Path(data_dir) / "secrets.json").read_text())["staff"]
        self.clients = {}
        for name, password in secrets.items():
            client = shiplib.Ship(Path(data_dir) / "director" / name)
            client.config = {"server": url}
            status, data = client.call("POST", "/api/staff/login", {"username": name, "password": password})
            if status == 200:
                client.config["token"] = data["token"]
                self.clients[name] = client
        self.chaos_done = set()
        self.finale_done = False

    def c(self, name, method, path, body=None):
        return self.clients[name].call(method, path, body=body)

    def run(self):
        while not self.stop_event.is_set():
            try:
                self.step()
            except Exception as error:
                self.stats.error("director", "%s: %s" % (type(error).__name__, error))
            time.sleep(0.6)

    def step(self):
        status, over = self.c("admin", "GET", "/api/admin/overview")
        if status != 200:
            return
        ev = over["event"]
        queue = over["queue"]
        busy = queue.get("queued", 0) + queue.get("running", 0)
        if ev["status"] in ("setup", "break"):
            if ev["status"] == "setup":
                self.c("mc", "POST", "/api/admin/reveal")
            if not busy:
                time.sleep(2.0)
                self.c("admin", "POST", "/api/admin/round/start", {"round": ev["round"] + 1})
        elif ev["status"] == "running":
            rt = ev["rt"]
            if rt > 8 and ev["round"] not in self.chaos_done:
                self.chaos_done.add(ev["round"])
                self.c("mc", "POST", "/api/admin/chaos")
            for zone in sorted({team["zone"] for team in over["teams"] if team["zone"]}):
                mod = "mod%d" % zone
                status, overview = self.c(mod, "GET", "/api/mod/overview")
                if status != 200:
                    continue
                clue = overview.get("clue")
                if clue and clue["status"] == "draft" and rt >= 1205:
                    if clue["reroll"] == 0 and clue["level"] == 0:
                        self.c(mod, "POST", "/api/mod/clue/%d/reroll" % clue["id"])
                    else:
                        self.c(mod, "POST", "/api/mod/clue/%d/approve" % clue["id"])
                for wildcard in overview.get("wildcards", []):
                    self.c(mod, "POST", "/api/mod/wildcard/%d/approve" % wildcard["id"])
                for whisper in overview.get("whispers", []):
                    if whisper["status"] == "pending":
                        self.c(mod, "POST", "/api/mod/whisper/%d/publish" % whisper["id"])
                if overview.get("ejection") and overview["ejection"]["status"] == "pending":
                    self.c(mod, "POST", "/api/mod/ejection/confirm")
        elif ev["status"] == "finished" and not self.finale_done and not busy:
            self.finale_done = True
            self.c("mc", "POST", "/api/admin/finale")
            self.stats.bump("finale")


def run_event(url, pack_dir, data_dir, teams=None, scale=None, report_every=15, seed=1):
    """Play a whole event. Returns the stats object once the event is finished."""
    data_dir = Path(data_dir)
    stats, stop = Stats(), threading.Event()
    director = Director(url, data_dir, stats, stop)
    admin = director.clients["admin"]
    if scale:
        status, reply = admin.call("POST", "/api/admin/round/scale", {"scale": scale})
        if status != 200:
            raise SystemExit("Could not set the time scale: %s" % reply.get("error"))
    status, over = admin.call("GET", "/api/admin/overview")
    rows = over["teams"][: teams] if teams else over["teams"]
    root = data_dir / "bots"
    bots = [Bot(url, row["id"], row["pin"], row["tier"], pack_dir, root, stats, stop, seed) for row in rows]
    started = time.time()
    director.start()
    for bot in bots:
        bot.start()
    last = 0
    try:
        while True:
            time.sleep(1.0)
            status, over = admin.call("GET", "/api/admin/overview")
            if status == 200 and over["event"]["status"] == "finished" and stats.counts.get("finale"):
                time.sleep(3)
                stats.final = admin.call("GET", "/api/admin/overview")[1]
                break
            if time.time() - last > report_every:
                last = time.time()
                ev = over["event"]
                print("  [%4ds] R%d %-10s rt=%4d  queue=%s  bots=%d  errors=%d" % (time.time() - started, ev["round"], ev["phase"], ev["rt"], over["queue"], len(bots), len(stats.errors)))
    finally:
        stop.set()
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--pack", default=os.environ.get("AMONGUS_PACK") or str(Path(__file__).resolve().parents[1] / "pack"),
                        help="the pack the server runs (default: AMONGUS_PACK, or the sample pack)")
    parser.add_argument("--data", default=os.environ.get("AMONGUS_DATA") or str(Path(__file__).resolve().parents[1] / "data"),
                        help="the server's data folder: staff passwords are read from its secrets.json")
    parser.add_argument("--teams", type=int, default=0)
    parser.add_argument("--scale", type=float, default=None, help="set the server's clock speed first (1 is real time: a whole event takes over 2.5 hours; default: leave it as it is)")
    arguments = parser.parse_args(argv)
    stats = run_event(arguments.url, arguments.pack, arguments.data, arguments.teams or None, arguments.scale)
    print(json.dumps({"counts": stats.counts, "errors": stats.errors[:20]}, indent=2))
    return 1 if stats.errors else 0


if __name__ == "__main__":
    sys.exit(main())
