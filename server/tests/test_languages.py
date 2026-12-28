"""Orbit Mart in Java: the pack matches the Python one test for test, and a Java team plays the same game in the browser workspace
(its patches arrive in Java, Run code runs on the server, the real sandbox scores it with the same canonical test ids)."""
import io
import json
import shutil
import zipfile

import pytest
from fastapi.testclient import TestClient

from conftest import PACK

from amongus import config, patching, sandbox  # noqa: E402
from amongus.main import create_app  # noqa: E402
from amongus.pack import Pack  # noqa: E402
from amongus.rules import scoring  # noqa: E402

needs_jdk = pytest.mark.skipif(not (shutil.which("javac") and shutil.which("java")), reason="no JDK on this machine")
ACCOUNTS = "orbitmart/Accounts.java"
INVENTORY = "orbitmart/Inventory.java"
BILLING = "orbitmart/Billing.java"


# ----------------------------------------------------------------------------- the pack
def test_the_java_pack_has_the_same_rounds_bugs_patches_and_tests_as_python():
    python, java = Pack(PACK), Pack(PACK).lang("java")
    assert Pack(PACK).languages()[:2] == ["python", "java"]
    assert java.rounds() == python.rounds() and java.module_map == python.module_map
    for number in python.rounds():
        a, b = python.round(number), java.round(number)
        for key in ("visible_ids", "hidden_suite", "visible_red_at_start", "regression"):
            assert a[key] == b[key], (number, key)
        for kind in ("organic", "sabotage"):
            assert [(e["id"], e["detect"], e["visible"], e["module"]) for e in a[kind]] == \
                   [(e["id"], e["detect"], e["visible"], e["module"]) for e in b[kind]], (number, kind)
        assert [e["id"] for e in a["herring"]] == [e["id"] for e in b["herring"]]
        assert set(java.allowlist_for(number)) == set(python.allowlist_for(number))
        assert [(e["id"], e["modules"], e["detect"], e["visible"]) for e in java.cascades(number)] == \
               [(e["id"], e["modules"], e["detect"], e["visible"]) for e in python.cascades(number)], number


def test_every_canonical_test_id_has_a_java_name_and_back():
    python, java = Pack(PACK), Pack(PACK).lang("java")
    ids = {t for n in python.rounds() for t in python.round(n)["hidden_suite"] + python.round(n)["visible_ids"]}
    for canon in ids:
        native = java.translator.native(canon)
        assert native and java.translator.canonical(native) == canon, canon
    assert java.translator.native("hidden/test_imports.py::test_module_imports[accounts]") == "hidden/TestImports::test_module_imports__accounts"


def test_a_python_wildcard_cannot_hurt_or_reward_a_crewmate_it_never_reached():
    teams = {t: scoring.TeamFacts(id=t, zone=1, role="crewmate", ghost=False, ejected_now=False, passed=frozenset({"x"}),
                                  visible_green=True, lint_clean=True) for t in ("A", "B")}
    teams["I"] = scoring.TeamFacts(id="I", zone=1, role="impostor", ghost=False, ejected_now=False, passed=None)
    wildcard = scoring.SabotageFacts(id="9", team="I", zone=1, kind="wildcard", tier="major", detect=("x",), immune=("B",))
    entries = scoring.score_round(1, teams, [], [wildcard])
    fixes = [e for e in entries if e[1] == "sabotage_fix"]
    assert [e[0] for e in fixes] == ["A"]  # B coded in Java, never received it, and earns nothing for "fixing" it


def test_the_java_scan_flags_what_a_team_added_and_nothing_the_release_already_had():
    java = Pack(PACK).lang("java")
    release = java.release_zip(1)
    original = zipfile.ZipFile(io.BytesIO(release)).read(ACCOUNTS).decode("utf-8")
    hacked = original.replace("    public static void reset() {\n", "    public static void reset() {\n        System.exit(0);\n", 1)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(ACCOUNTS, hacked)
    assert sandbox.scan_java_submission(release, buffer.getvalue(), java.editable) == [ACCOUNTS + ": calls System.exit"]


# ----------------------------------------------------------------------------- a Java team in a real event
class Event:
    def __init__(self, tmp_path, monkeypatch, **app_args):
        app_args.setdefault("demo", False)
        monkeypatch.setenv("AMONGUS_RUNS", "1")
        monkeypatch.setenv("AMONGUS_RUNNER", "local")
        self.app = create_app(data_dir=tmp_path / "data", pack_dir=PACK, demo=app_args.pop("demo", None), inline_scoring=True, start_loops=False)
        self.game, self.pack, self.client = self.app.state.game, Pack(PACK), TestClient(self.app)
        for n in range(1, 13):
            self.game.add_team("T%02d" % n, "Team %d" % n, tier=["beginner", "intermediate", "advanced"][n % 3], pin="%04d" % (3000 + n))
        self.game.assign_roles(seed="java", zones=1)
        self.game.open_reveal()
        self.game.start_round(1)
        self.crew = [r["id"] for r in self.game.db.query("SELECT id FROM teams WHERE role = 'crewmate' ORDER BY id")]
        self.impostor = self.game.db.one("SELECT id FROM teams WHERE role = 'impostor' ORDER BY id")["id"]
        self._who = {}

    def who(self, team):
        if team not in self._who:
            token = self.client.post("/api/login", json={"code": team, "pin": "%04d" % (3000 + int(team[1:]))}).json()["token"]
            self._who[team] = {"Authorization": "Bearer " + token}
        return self._who[team]

    def open(self, team, language="java"):
        reply = self.client.post("/api/workspace/open", headers=self.who(team), json={"language": language})
        assert reply.status_code == 200, reply.text
        return reply.json()

    def save(self, team, path, content):
        current = {f["path"]: f for f in self.client.get("/api/workspace", headers=self.who(team)).json()["files"]}[path]
        reply = self.client.put("/api/workspace/file", headers=self.who(team), json={"path": path, "content": content, "base_version": current["version"]})
        assert reply.status_code == 200, reply.text

    def run(self, team):
        self.game.db.execute("UPDATE workspaces SET last_run_at = NULL")  # the tests below run back to back
        return self.client.post("/api/workspace/run", headers=self.who(team))

    def close(self):
        self.game.pool.shutdown(wait=False, cancel_futures=True)


@pytest.fixture
def event(tmp_path, monkeypatch):
    e = Event(tmp_path, monkeypatch)
    yield e
    e.close()


@needs_jdk
def test_a_java_team_fixes_the_bugs_runs_its_tests_on_the_server_and_is_scored_like_python(event):
    team = event.crew[0]
    workspace = event.open(team)
    assert workspace["language"] == "java" and workspace["runs_on"] == "server" and workspace["code_runs"]
    files = {f["path"]: f for f in workspace["files"]}
    assert sorted(files) == sorted(event.pack.lang("java").editable)

    before = event.run(team)
    assert before.status_code == 200, before.text
    red = [row for row in before.json()["rows"] if row["outcome"] != "passed"]
    assert red and all(row["id"].startswith("tests/") and row["id"].split("::")[0].endswith(".py") for row in before.json()["rows"])
    assert any(row["outcome"] == "collect-error" for row in red)  # R1 ships two classes that do not compile

    java = event.pack.lang("java")
    release = {name: f["content"].encode("utf-8") for name, f in files.items()}
    fixes = [(bug["id"], (java.path / bug["fix"]).read_text(encoding="utf-8")) for bug in java.organic(1)]
    changed, results = patching.apply_diffs(release, release, fixes, java.editable)
    assert all(status == "applied" for _key, status, _detail in results), results
    for name, data in changed.items():
        event.save(team, name, data.decode("utf-8"))
    after = event.run(team).json()
    assert after["rows"] and all(row["outcome"] == "passed" for row in after["rows"]), after["rows"]
    assert {row["id"] for row in after["rows"]} == set(java.round(1)["visible_ids"])

    sent = event.client.post("/api/workspace/submit", headers=event.who(team))
    assert sent.status_code == 200, sent.text
    row = event.game.db.one("SELECT * FROM submissions WHERE id = ?", (sent.json()["id"],))
    assert row["language"] == "java" and row["status"] == "scored", row
    result = json.loads(row["result"])
    assert result["lint_clean"] and result["visible_green"] and result["language"] == "java"
    passed = set(result["passed"])
    for bug in java.organic(1):
        assert all(test in passed for test in bug["detect"]), bug["id"]
    organic = event.game.db.scalar("SELECT COALESCE(SUM(points), 0) FROM scores WHERE team_id = ? AND category = 'organic'", (team,), default=0)
    assert organic > 0


@needs_jdk
def test_java_run_code_explains_a_wrong_answer_a_compile_error_and_an_endless_loop(event):
    team = event.crew[0]
    files = {f["path"]: f["content"] for f in event.open(team)["files"]}
    fixed = {}
    java = event.pack.lang("java")
    release = {name: text.encode("utf-8") for name, text in files.items()}
    changed, _results = patching.apply_diffs(release, release, [(b["id"], (java.path / b["fix"]).read_text()) for b in java.organic(1)], java.editable)
    fixed = {name: data.decode("utf-8") for name, data in changed.items()}
    for name, text in fixed.items():
        event.save(team, name, text)

    # a wrong answer: the failing test names the line and says what it expected
    event.save(team, BILLING, fixed.get(BILLING, files[BILLING]).replace("return unitCents * quantity;", "return unitCents + quantity;"))
    rows = {r["id"]: r for r in event.run(team).json()["rows"]}
    wrong = rows["tests/test_billing_basic.py::test_line_total"]
    assert wrong["outcome"] == "failed" and "expected 3600 but was 1203" in wrong["message"]
    assert rows["tests/test_accounts_basic.py::test_register_and_login"]["outcome"] == "passed"

    # a compile error in Billing takes down Billing and Reports, never Accounts or Inventory
    event.save(team, BILLING, fixed.get(BILLING, files[BILLING]).replace("        return unitCents * quantity;\n", "        return unitCents * quantity\n"))
    reply = event.run(team).json()
    rows = {r["id"]: r for r in reply["rows"]}
    assert any(e["file"] == BILLING and "';' expected" in e["message"] for e in reply["compile"])
    assert rows["tests/test_billing_basic.py"]["outcome"] == "collect-error" and "Billing.java" in rows["tests/test_billing_basic.py"]["message"]
    assert rows["tests/test_inventory_basic.py::test_add_stock"]["outcome"] == "passed"
    assert rows["tests/test_smoke.py::test_all_modules_import"]["outcome"] == "failed"

    # an endless loop is stopped, named, and does not hold up the other tests
    event.save(team, BILLING, fixed.get(BILLING, files[BILLING]))
    event.save(team, INVENTORY, fixed.get(INVENTORY, files[INVENTORY]).replace(
        "    public static int available(String sku) {\n", "    public static int available(String sku) {\n        while (sku != null) { sku.hashCode(); }\n"))
    reply = event.run(team).json()
    assert reply["seconds"] < config.RUN_CODE_TIMEOUT + 5
    looping = [r for r in reply["rows"] if "timed out" in r["message"]]
    assert looping and looping[0]["where"].startswith("orbitmart/Inventory.java:")
    assert {r["outcome"] for r in reply["rows"] if r["id"].startswith("tests/test_accounts_basic.py")} == {"passed"}

    # the scorer takes the same endless loop without crashing or overrunning: what got stuck (or never got its turn) fails
    sent = event.client.post("/api/workspace/submit", headers=event.who(team))
    assert sent.status_code == 200
    row = event.game.db.one("SELECT * FROM submissions WHERE id = ?", (sent.json()["id"],))
    result = json.loads(row["result"])
    assert row["status"] == "scored" and row["duration"] < config.SANDBOX_TIMEOUT + 10
    assert "hidden/test_inventory_edge.py::test_low_stock_ignores_comfortable_stock" in result["failed"] and not result["visible_green"]


@needs_jdk
def test_sabotage_lands_in_a_java_workspace_as_java(event):
    team = event.crew[0]
    event.open(team)
    queued = event.client.post("/api/role/sabotage", headers=event.who(event.impostor), json={"patch": "S1-01"})
    assert queued.status_code == 200, queued.text
    event.game.skip_to(241)
    event.game.ws_tick()
    view = event.client.get("/api/workspace", headers=event.who(team)).json()
    billing = next(f for f in view["files"] if f["path"] == BILLING)
    assert billing["origin"] == "patch" and 'new BigDecimal("0.08")' in billing["content"]
    assert view["patches"][0]["status"] == "applied" and view["patches"][0]["files"] == [BILLING]


def test_a_team_may_change_its_language_until_its_first_save_and_keeps_it_next_round(event):
    team = event.crew[0]
    assert event.open(team, "python")["language"] == "python"
    java = event.open(team, "java")
    assert java["language"] == "java" and java["can_switch"]
    event.save(team, ACCOUNTS, "// mine\n" + next(f["content"] for f in java["files"] if f["path"] == ACCOUNTS))
    refused = event.client.post("/api/workspace/open", headers=event.who(team), json={"language": "python"})
    assert refused.status_code == 409 and "next round" in refused.json()["error"]
    assert event.open(team, None)["language"] == "java"  # opening again without a language keeps it
    unknown = event.client.post("/api/workspace/open", headers=event.who(event.crew[1]), json={"language": "cobol"})
    assert unknown.status_code == 404


def test_a_server_that_runs_no_code_never_runs_java(tmp_path, monkeypatch):
    monkeypatch.setenv("AMONGUS_PUBLIC", "1")
    monkeypatch.setenv("AMONGUS_DEMO", "1")
    e = Event(tmp_path, monkeypatch)
    try:
        team = e.crew[0]
        assert e.open(team)["code_runs"] is False
        refused = e.run(team)
        assert refused.status_code == 403 and "does not run code" in refused.json()["error"]
    finally:
        e.close()


@needs_jdk
def test_java_run_code_agrees_with_the_scorer_in_every_round():
    """The Java twin of portal/e2e/runner.mjs: Run code on a release fails exactly the visible tests the manifest says are red at the
    start, and with every organic fix applied every visible test passes."""
    main = Pack(PACK)
    java = main.lang("java")
    run = sandbox.make_visible_runner(main, sandbox.LocalRunner())
    for number in java.rounds():
        with zipfile.ZipFile(io.BytesIO(java.release_zip(number))) as archive:
            release = {name: archive.read(name) for name in java.editable}
        info = java.round(number)
        rows = run("java", number, release)["rows"]
        failing = set()
        for row in rows:
            if row["outcome"] == "passed":
                continue
            failing |= {t for t in info["visible_ids"] if t == row["id"] or t.startswith(row["id"] + "::")}
        assert failing == set(info["visible_red_at_start"]), number
        fixes = [(b["id"], (java.path / b["fix"]).read_text()) for b in java.organic(number)]
        changed, _results = patching.apply_diffs(release, release, fixes, java.editable)
        rows = run("java", number, {**release, **changed})["rows"]
        assert {r["id"] for r in rows} == set(info["visible_ids"]) and all(r["outcome"] == "passed" for r in rows), number


def test_every_java_patch_applies_to_its_release_and_reverts_byte_for_byte():
    java = Pack(PACK).lang("java")
    for number in java.rounds():
        with zipfile.ZipFile(io.BytesIO(java.release_zip(number))) as archive:
            release = {name: archive.read(name) for name in java.editable}
        for entry in java.menu(number) + java.herrings(number):
            forward = (java.path / entry["patch"]).read_text()
            changed, results = patching.apply_diffs(release, release, [(entry["id"], forward)], java.editable)
            assert results[0][1] == "applied" and changed, (number, entry["id"], results)
            patched = {**release, **changed}
            back, results = patching.apply_diffs(release, patched, [("revert", (java.path / entry["revert"]).read_text())], java.editable)
            assert results[0][1] == "applied" and {**patched, **back} == release, (number, entry["id"])
