"""Physically isolated rehearsal/demo database for the admin-only Testing section.

Lives strictly at `<data_dir>/sandbox/event.sqlite`, separate from the live `<data_dir>/event.sqlite`.
Demo teams seeded here can never appear in the live roster, zone allocation, voting, scoring or leaderboard.
"""
import shutil
import threading
import time
from pathlib import Path

from .db import Database
from .demo import seed_demo
from .engine import GameError
from .game import Game
from . import sandbox


class SandboxManager:
    def __init__(self, data_dir, pack, now=time.time, hmac_key="sandbox"):
        self.root = Path(data_dir) / "sandbox"
        self.pack = pack
        self.now = now
        self.hmac_key = hmac_key
        self._lock = threading.RLock()
        self._game = None

    def _db_path(self):
        return self.root / "event.sqlite"

    def _open(self):
        if self._game is not None:
            return self._game
        self.root.mkdir(parents=True, exist_ok=True)
        db = Database(self._db_path(), now=self.now)
        scorer = sandbox.make_lite_scorer(self.pack)
        self._game = Game(db, self.pack, self.root, scorer, now=self.now, hmac_key=self.hmac_key,
                          allow_uploads=False, runner_name="lite", inline_scoring=False, demo=True)
        return self._game

    def _close(self):
        if self._game is not None:
            try:
                self._game.pool.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            try:
                self._game.db.conn.close()
            except Exception:
                pass
            self._game = None

    def status(self):
        with self._lock:
            if not self._db_path().exists():
                return {"active": False, "isolated_db": "sandbox/event.sqlite", "teams": 0, "zones": [], "rows": []}
            g = self._open()
            rows = g.db.query("SELECT id, name, zone, tier, role, status, seat FROM teams ORDER BY zone, id")
            zones = {}
            for r in rows:
                if r["zone"] is None:
                    continue
                z = zones.setdefault(r["zone"], {"zone": r["zone"], "teams": 0, "crewmate": 0, "impostor": 0})
                z["teams"] += 1
                if r["role"] in ("crewmate", "impostor"):
                    z[r["role"]] += 1
            return {
                "active": len(rows) > 0,
                "isolated_db": "sandbox/event.sqlite",
                "teams": len(rows),
                "seed": g.event()["seed"],
                "zones": sorted(zones.values(), key=lambda x: x["zone"]),
                "rows": rows,
            }

    def seed(self, teams=24, zones=None, seed="sandbox"):
        with self._lock:
            try:
                count = int(teams)
            except (TypeError, ValueError):
                raise GameError("Sandbox team count must be a whole number.")
            if not 6 <= count <= 60:
                raise GameError("Choose between 6 and 60 sandbox teams.")
            self.reset()
            g = self._open()
            seed_demo(g, teams=count, seed=str(seed or "sandbox"), zones=int(zones) if zones else None, allow_sandbox=True)
            return self.status()

    def reset(self):
        with self._lock:
            self._close()
            if self.root.exists():
                shutil.rmtree(self.root, ignore_errors=True)
            return {"active": False, "isolated_db": "sandbox/event.sqlite", "teams": 0, "zones": [], "rows": []}
