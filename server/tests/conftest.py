"""Shared fixtures: a whole event in a temp directory, a fake clock and a scorer that reads its verdict from the zip."""
import io
import json
import os
import sys
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server"))

from amongus.main import create_app  # noqa: E402
from amongus.pack import Pack  # noqa: E402

PACK = ROOT / "pack"


def pytest_sessionfinish(session):
    """AMONGUS_NO_SKIPS=1 (the Docker job in CI): a skipped test means the sandbox was not really tested, so the run fails."""
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if os.environ.get("AMONGUS_NO_SKIPS") == "1" and session.exitstatus == 0 and reporter and reporter.stats.get("skipped"):
        session.exitstatus = 1


class Clock:
    def __init__(self):
        self.t = 1_700_000_000.0

    def __call__(self):
        return self.t


def fake_scorer(pack):
    """The submission zip carries result.json: {"passed": [hidden ids], "visible": bool, "lint": bool}."""
    def scorer(round_no, zip_bytes, only=None, language=None):
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
            verdict = json.loads(archive.read("result.json")) if "result.json" in archive.namelist() else {}
        info = pack.round(round_no)
        known = list(info["hidden_suite"]) + list(info["visible_ids"])
        passed = set(verdict.get("passed", []))
        if verdict.get("visible", True):
            passed |= set(info["visible_ids"])
        if only is not None:
            known = list(only)
        return {"passed": sorted(p for p in passed if p in known), "failed": sorted(k for k in known if k not in passed), "runs": 1,
                "runner": "fake", "visible_green": all(v in passed for v in info["visible_ids"]), "lint": 0 if verdict.get("lint", True) else 2,
                "lint_clean": bool(verdict.get("lint", True))}
    return scorer


ZIP_STAMP = (2020, 1, 1, 0, 0, 0)


def make_zip(**verdict):
    """A submission zip. Equal content is equal bytes: the server recognises a resubmission by the hash of the bytes, and zipfile
    would stamp every entry with the wall clock at two-second resolution, so two builds a moment apart differed whenever a
    boundary fell between them (a CI run failed on exactly that)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in (("result.json", json.dumps(verdict)), ("orbitmart/accounts.py", "# team copy\n")):
            entry = zipfile.ZipInfo(name, date_time=ZIP_STAMP)
            entry.external_attr = 0o600 << 16  # what writestr gives a plain name
            archive.writestr(entry, text)
    return buffer.getvalue()


class World:
    """One event: 12 teams in one zone, roles assigned, role reveal open."""

    def __init__(self, tmp_path, teams=12, assign=True, seed="test-seed"):
        self.clock = Clock()
        self.pack = Pack(PACK)
        self.app = create_app(data_dir=tmp_path, pack_dir=PACK, demo=False, now=self.clock, scorer=fake_scorer(self.pack),
                              inline_scoring=True, start_loops=False)
        self.client = TestClient(self.app)
        self.game = self.app.state.game
        self.secrets = self.app.state.secrets["staff"]
        tiers = ["beginner", "intermediate", "advanced"]
        for n in range(1, teams + 1):
            self.game.add_team("T%02d" % n, "Team %d" % n, ["A", "B"], "x@example.com", tiers[n % 3], pin="%04d" % (1000 + n))
        if assign:
            self.game.assign_roles(seed=seed, zones=1)
            self.game.open_reveal()
        self._tokens = {}

    # --- auth
    def staff(self, name):
        if name not in self._tokens:
            reply = self.client.post("/api/staff/login", json={"username": name, "password": self.secrets[name]})
            assert reply.status_code == 200, reply.text
            self._tokens[name] = {"Authorization": "Bearer " + reply.json()["token"]}
        return self._tokens[name]

    def team(self, team_id):
        if team_id not in self._tokens:
            reply = self.client.post("/api/login", json={"code": team_id, "pin": "%04d" % (1000 + int(team_id[1:]))})
            assert reply.status_code == 200, reply.text
            self._tokens[team_id] = {"Authorization": "Bearer " + reply.json()["token"]}
        return self._tokens[team_id]

    # --- lookups
    def role_of(self, team_id):
        return self.game.team(team_id)["role"]

    def with_role(self, role, status="active"):
        return [t["id"] for t in self.game.db.query("SELECT id FROM teams WHERE role = ? AND status = ? ORDER BY id", (role, status))]

    # --- time
    def start(self, number=1):
        self.game.start_round(number)

    def at(self, round_seconds):
        """Jump the round clock and run every transition passed on the way."""
        self.game.skip_to(round_seconds)

    def get(self, who, path, **kw):
        return self.client.get(path, headers=who, **kw)

    def post(self, who, path, body=None, **kw):
        return self.client.post(path, headers=who, json=body if body is not None else {}, **kw)


@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    yield w
    w.game.pool.shutdown(wait=False, cancel_futures=True)


@pytest.fixture
def bare(tmp_path):
    w = World(tmp_path, assign=False)
    yield w
    w.game.pool.shutdown(wait=False, cancel_futures=True)
