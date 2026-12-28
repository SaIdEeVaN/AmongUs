"""Orbit Mart in C++: the pack matches the Python one test for test, and a C++ team plays the same game in the browser workspace
(patches arrive in C++, Run code compiles and runs on the server, the real sandbox scores it with the canonical test ids)."""
import io
import json
import shutil
import zipfile

import pytest

from conftest import PACK
from test_languages import Event

from amongus import config, patching, sandbox  # noqa: E402
from amongus.pack import Pack  # noqa: E402

needs_gpp = pytest.mark.skipif(not (shutil.which("g++") and shutil.which("gcc")), reason="no C++ compiler on this machine")
ACCOUNTS = "orbitmart/accounts.cpp"
INVENTORY = "orbitmart/inventory.cpp"
BILLING = "orbitmart/billing.cpp"


def test_the_cpp_pack_has_the_same_rounds_bugs_patches_and_tests_as_python():
    python, cpp = Pack(PACK), Pack(PACK).lang("cpp")
    assert "cpp" in Pack(PACK).languages()
    assert cpp.rounds() == python.rounds() and cpp.module_map == python.module_map
    assert cpp.editable == [p for m in ("accounts", "inventory", "shipping", "billing", "reports") for p in ("orbitmart/%s.hpp" % m, "orbitmart/%s.cpp" % m)]
    for number in python.rounds():
        a, b = python.round(number), cpp.round(number)
        for key in ("visible_ids", "hidden_suite", "visible_red_at_start", "regression"):
            assert a[key] == b[key], (number, key)
        for kind in ("organic", "sabotage"):
            assert [(e["id"], e["detect"], e["visible"], e["module"]) for e in a[kind]] == \
                   [(e["id"], e["detect"], e["visible"], e["module"]) for e in b[kind]], (number, kind)
        assert set(cpp.allowlist_for(number)) == set(python.allowlist_for(number))
        assert [(e["id"], e["modules"], e["detect"], e["visible"]) for e in cpp.cascades(number)] == \
               [(e["id"], e["modules"], e["detect"], e["visible"]) for e in python.cascades(number)], number
        for entry in b["sabotage"]:
            assert all(f.endswith(".cpp") for f in entry["files"]), entry["id"]  # headers only declare


def test_every_canonical_test_id_has_a_cpp_name_and_back():
    python, cpp = Pack(PACK), Pack(PACK).lang("cpp")
    for number in python.rounds():
        for canon in python.round(number)["hidden_suite"] + python.round(number)["visible_ids"]:
            native = cpp.translator.native(canon)
            assert native and cpp.translator.canonical(native) == canon, canon
    assert cpp.translator.native("hidden/test_imports.py::test_module_imports[accounts]") == "hidden/test_imports::test_module_imports__accounts"


def test_the_cpp_scan_flags_what_a_team_added_and_nothing_the_release_already_had():
    cpp = Pack(PACK).lang("cpp")
    release = cpp.release_zip(1)
    with zipfile.ZipFile(io.BytesIO(release)) as archive:
        files = {name: archive.read(name) for name in cpp.editable}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            if name == ACCOUNTS:
                data = b"#include <unistd.h>\n" + data + b"\nstatic int spy = (fork(), 0);  // fork() in a comment is fine\n"
            archive.writestr(name, data)
    flags = sandbox.scan_compiled_submission("cpp", release, buffer.getvalue(), cpp.editable)
    assert flags == [ACCOUNTS + ": includes <unistd.h>", ACCOUNTS + ": starts a process", ACCOUNTS + ": uses POSIX calls"]
    assert sandbox.scan_compiled_submission("cpp", release, release, cpp.editable) == []


@pytest.fixture
def event(tmp_path, monkeypatch):
    e = Event(tmp_path, monkeypatch)
    yield e
    e.close()


def fixed_files(cpp, round_no, files):
    release = {name: text.encode("utf-8") for name, text in files.items()}
    changed, results = patching.apply_diffs(release, release, [(b["id"], (cpp.path / b["fix"]).read_text()) for b in cpp.organic(round_no)],
                                            cpp.editable)
    assert all(status == "applied" for _key, status, _detail in results), results
    return {name: data.decode("utf-8") for name, data in changed.items()}


@needs_gpp
def test_a_cpp_team_fixes_the_bugs_runs_its_tests_on_the_server_and_is_scored_like_python(event):
    team = event.crew[0]
    workspace = event.open(team, "cpp")
    assert workspace["language"] == "cpp" and workspace["runs_on"] == "server" and workspace["code_runs"]
    files = {f["path"]: f["content"] for f in workspace["files"]}
    cpp = event.pack.lang("cpp")
    assert sorted(files) == sorted(cpp.editable)

    before = event.run(team)
    assert before.status_code == 200, before.text
    red = [row for row in before.json()["rows"] if row["outcome"] != "passed"]
    assert red and any(row["outcome"] == "collect-error" for row in red)  # R1 ships two files that do not compile

    for name, text in fixed_files(cpp, 1, files).items():
        event.save(team, name, text)
    after = event.run(team).json()
    assert after["rows"] and all(row["outcome"] == "passed" for row in after["rows"]), after["rows"]
    assert {row["id"] for row in after["rows"]} == set(cpp.round(1)["visible_ids"])

    sent = event.client.post("/api/workspace/submit", headers=event.who(team))
    assert sent.status_code == 200, sent.text
    row = event.game.db.one("SELECT * FROM submissions WHERE id = ?", (sent.json()["id"],))
    assert row["language"] == "cpp" and row["status"] == "scored", row
    result = json.loads(row["result"])
    assert result["lint_clean"] and result["visible_green"] and result["language"] == "cpp" and result["flags"] == []
    passed = set(result["passed"])
    for bug in cpp.organic(1):
        assert all(test in passed for test in bug["detect"]), bug["id"]


@needs_gpp
def test_cpp_run_code_explains_a_wrong_answer_a_compile_error_a_crash_and_an_endless_loop(event):
    team = event.crew[0]
    files = {f["path"]: f["content"] for f in event.open(team, "cpp")["files"]}
    cpp = event.pack.lang("cpp")
    fixed = {**files, **fixed_files(cpp, 1, files)}
    for name in fixed:
        if fixed[name] != files[name]:
            event.save(team, name, fixed[name])

    # a wrong answer names the test line and what it expected
    event.save(team, BILLING, fixed[BILLING].replace("    return unit_cents * quantity;\n", "    return unit_cents + quantity;\n"))
    rows = {r["id"]: r for r in event.run(team).json()["rows"]}
    wrong = rows["tests/test_billing_basic.py::test_line_total"]
    assert wrong["outcome"] == "failed" and "expected 3600 but was 1203" in wrong["message"]
    assert wrong["where"].startswith("tests/test_billing_basic.cpp:")

    # a compile error in billing takes down billing and reports, never accounts or inventory
    event.save(team, BILLING, fixed[BILLING].replace("    return unit_cents * quantity;\n", "    return unit_cents * quantity\n"))
    reply = event.run(team).json()
    rows = {r["id"]: r for r in reply["rows"]}
    assert any(e["file"] == BILLING and "expected ';'" in e["message"] for e in reply["compile"]), reply["compile"]
    assert rows["tests/test_billing_basic.py"]["outcome"] == "collect-error" and "billing.cpp" in rows["tests/test_billing_basic.py"]["message"]
    assert rows["tests/test_inventory_basic.py::test_add_stock"]["outcome"] == "passed"
    assert rows["tests/test_smoke.py::test_all_modules_import"]["outcome"] == "failed"

    # a crash fails only the tests that reach it
    event.save(team, BILLING, fixed[BILLING])
    event.save(team, INVENTORY, fixed[INVENTORY].replace("int price_of(const std::string& sku) {\n", "int price_of(const std::string& sku) {\n    if (CATALOG.size() > 1) return *static_cast<volatile int*>(nullptr);\n"))
    rows = {r["id"]: r for r in event.run(team).json()["rows"]}
    crashed = [r for r in rows.values() if r["outcome"] != "passed"]
    assert crashed and all("crashed" in r["message"] for r in crashed)

    # an endless loop is stopped and named, and does not hold up the other tests
    event.save(team, INVENTORY, fixed[INVENTORY].replace(
        "int available(const std::string& sku) {\n", "int available(const std::string& sku) {\n    for (volatile int spin = 1; spin; ) {}\n"))
    reply = event.run(team).json()
    assert reply["seconds"] < config.RUN_CODE_TIMEOUT + 5
    assert [r for r in reply["rows"] if "timed out" in r["message"]]
    assert {r["outcome"] for r in reply["rows"] if r["id"].startswith("tests/test_accounts_basic.py")} == {"passed"}

    sent = event.client.post("/api/workspace/submit", headers=event.who(team))
    row = event.game.db.one("SELECT * FROM submissions WHERE id = ?", (sent.json()["id"],))
    result = json.loads(row["result"])
    assert row["status"] == "scored" and row["duration"] < config.SANDBOX_TIMEOUT + 10
    assert "hidden/test_inventory_edge.py::test_low_stock_ignores_comfortable_stock" in result["failed"] and not result["visible_green"]


@needs_gpp
def test_sabotage_lands_in_a_cpp_workspace_as_cpp(event):
    team = event.crew[0]
    event.open(team, "cpp")
    queued = event.client.post("/api/role/sabotage", headers=event.who(event.impostor), json={"patch": "S1-01"})
    assert queued.status_code == 200, queued.text
    event.game.skip_to(241)
    event.game.ws_tick()
    view = event.client.get("/api/workspace", headers=event.who(team)).json()
    billing = next(f for f in view["files"] if f["path"] == BILLING)
    assert billing["origin"] == "patch" and '{{"US", 800}' in billing["content"]
    assert view["patches"][0]["status"] == "applied" and view["patches"][0]["files"] == [BILLING]


@needs_gpp
def test_cpp_run_code_agrees_with_the_scorer_in_every_round():
    main = Pack(PACK)
    cpp = main.lang("cpp")
    run = sandbox.make_visible_runner(main, sandbox.LocalRunner())
    for number in cpp.rounds():
        with zipfile.ZipFile(io.BytesIO(cpp.release_zip(number))) as archive:
            release = {name: archive.read(name).decode("utf-8") for name in cpp.editable}
        info = cpp.round(number)
        rows = run("cpp", number, {k: v.encode() for k, v in release.items()})["rows"]
        failing = set()
        for row in rows:
            if row["outcome"] != "passed":
                failing |= {t for t in info["visible_ids"] if t == row["id"] or t.startswith(row["id"] + "::")}
        assert failing == set(info["visible_red_at_start"]), number
        fixed = fixed_files(cpp, number, release)
        rows = run("cpp", number, {k: v.encode() for k, v in {**release, **fixed}.items()})["rows"]
        assert {r["id"] for r in rows} == set(info["visible_ids"]) and all(r["outcome"] == "passed" for r in rows), number


def test_every_cpp_patch_applies_to_its_release_and_reverts_byte_for_byte():
    cpp = Pack(PACK).lang("cpp")
    for number in cpp.rounds():
        with zipfile.ZipFile(io.BytesIO(cpp.release_zip(number))) as archive:
            release = {name: archive.read(name) for name in cpp.editable}
        for entry in cpp.menu(number) + cpp.herrings(number):
            changed, results = patching.apply_diffs(release, release, [(entry["id"], (cpp.path / entry["patch"]).read_text())], cpp.editable)
            assert results[0][1] == "applied", (number, entry["id"], results)
            patched = {**release, **changed}
            back, results = patching.apply_diffs(release, patched, [("revert", (cpp.path / entry["revert"]).read_text())], cpp.editable)
            assert results[0][1] == "applied" and {**patched, **back} == release, (number, entry["id"])


def test_no_cpp_fix_patch_or_herring_trips_the_scan():
    """The scan flags what a team added; nothing the game itself puts in a team's files may look suspicious."""
    cpp = Pack(PACK).lang("cpp")
    for number in cpp.rounds():
        release_zip = cpp.release_zip(number)
        with zipfile.ZipFile(io.BytesIO(release_zip)) as archive:
            release = {name: archive.read(name) for name in cpp.editable}
        diffs = [(e["id"], (cpp.path / e["patch"]).read_text()) for e in cpp.menu(number) + cpp.herrings(number)]
        diffs += [(b["id"], (cpp.path / b["fix"]).read_text()) for b in cpp.organic(number)]
        for key, diff in diffs:
            changed, _results = patching.apply_diffs(release, release, [(key, diff)], cpp.editable)
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                for name, data in {**release, **changed}.items():
                    archive.writestr(name, data)
            assert sandbox.scan_compiled_submission("cpp", release_zip, buffer.getvalue(), cpp.editable) == [], (number, key)
