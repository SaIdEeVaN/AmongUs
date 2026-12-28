(function(){"use strict";var p=`"""Runs a round's visible tests against a team's code inside Pyodide and says what happened, test by test.

The page sends one JSON bundle: the kit (the visible tests, conftest and pytest.ini the release ships) plus the team's editable
files. This writes them to /work, forgets every module the previous run imported (so an edit is never hidden by a stale import),
runs real pytest with the release's own pytest.ini, and returns one row per test.

Nothing here touches the game server. The score comes from the hidden tests in the scorer's sandbox; these results are a hint,
exactly like \`ship test\` on a laptop.
"""
import contextlib
import importlib
import io
import json
import os
import re
import shutil
import sys
import time

ROOT = "/work"
FRAME = re.compile(r"^([\\w./-]+\\.py):(\\d+):", re.MULTILINE)


def _short(text, limit=240):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _collection_error(text):
    """'orbitmart/accounts.py:30 · SyntaxError: ...' from the traceback pytest printed for a module that would not import."""
    where = ""
    for line in text.splitlines():
        body = line[1:].strip() if line.startswith("E") else ""
        if body.startswith('File "'):
            path = body.split('"')[1]
            where = "%s:%s" % (path.replace(ROOT + "/", ""), body.rsplit("line", 1)[-1].strip().split(",")[0])
    if not where:
        frames = [f for f in FRAME.findall(text) if not f[0].startswith(("/lib/", "_pytest", "pluggy"))]
        if frames:
            where = "%s:%s" % frames[-1]
    why = ""
    for line in reversed(text.splitlines()):
        body = line[1:].strip() if line.startswith("E") else ""
        if body and not body.startswith(('File "', "^", "~")):
            why = body
            break
    return where, _short(why)


def _failure(report):
    where, why = _crash(report)
    if not where.startswith(("orbitmart/", "tests/")):  # it blew up inside a library: point at the line of ours that called it
        ours = [f for f in FRAME.findall(str(getattr(report, "longrepr", "") or "")) if f[0].startswith("orbitmart/")]
        if ours:
            where = "%s:%s" % ours[-1]
    if "reading from stdin" in why:
        why = "input() cannot be used here: the tests have no keyboard. Take that line out."
    return where, why


def _crash(report):
    crash = getattr(getattr(report, "longrepr", None), "reprcrash", None)
    if crash is not None and getattr(crash, "message", None):
        path = str(getattr(crash, "path", "")).replace(ROOT + "/", "")
        where = "%s:%s" % (path, getattr(crash, "lineno", "")) if path else ""
        return where, _short(crash.message)
    return _collection_error(str(getattr(report, "longrepr", "") or ""))


def _forget_the_last_run():
    for name, module in list(sys.modules.items()):
        path = getattr(module, "__file__", None) or ""
        if path.startswith(ROOT + "/") or name == "orbitmart" or name.startswith("orbitmart."):
            del sys.modules[name]
    importlib.invalidate_caches()


def run(bundle_json):
    bundle = json.loads(bundle_json)
    shutil.rmtree(ROOT, ignore_errors=True)
    for name, text in bundle["files"].items():
        target = os.path.join(ROOT, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    os.chdir(ROOT)
    _forget_the_last_run()
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    import pytest

    class Collect:
        def __init__(self):
            self.rows = []

        def pytest_runtest_logreport(self, report):
            if report.when == "call" or (report.outcome != "passed" and report.when in ("setup", "teardown")):
                where, why = ("", "") if report.passed else _failure(report)
                self.rows.append({"id": report.nodeid, "outcome": report.outcome if report.when == "call" else "error", "message": why,
                                  "where": where, "ms": int(report.duration * 1000)})

        def pytest_collectreport(self, report):
            if report.failed:
                where, why = _failure(report)
                self.rows.append({"id": report.nodeid, "outcome": "collect-error", "message": why, "where": where, "ms": 0})

    collect, printed, started = Collect(), io.StringIO(), time.time()
    with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
        code = pytest.main(["-p", "no:cacheprovider", "--continue-on-collection-errors", "-q", "--no-header", "-rN", "tests"], plugins=[collect])
    if not collect.rows:  # pytest gave up before the first test, which is what sys.exit() at the top of a module does to it
        for name in bundle["files"]:
            if name.startswith("tests/test_") and name.endswith(".py"):
                collect.rows.append({"id": name, "outcome": "collect-error", "where": "", "ms": 0,
                                     "message": "The tests could not start: your code stopped Python while loading, for example with sys.exit(). Take that line out."})
    tail = [line for line in printed.getvalue().splitlines() if line.strip()][-1:]
    return json.dumps({"exit": int(code), "rows": collect.rows, "seconds": round(time.time() - started, 2), "summary": tail[0] if tail else ""})
`;const a="pyodide-314.0.8",h=["iniconfig-2.3.0","packaging-26.1","pluggy-1.6.0","pygments-2.20.0","pytest-9.0.2"];let o=null,l=null;const r=e=>self.postMessage(e);async function d(){r({type:"status",phase:"download"});const e="/runtime/",{loadPyodide:t}=await import(`${e}${a}/pyodide.mjs`),n=await t({indexURL:`${e}${a}/`});r({type:"status",phase:"unpack"});const c=n.runPython("import sysconfig; sysconfig.get_paths()['purelib']"),f=await Promise.all(h.map(async s=>{const i=await fetch(`${e}wheels/${s}-py3-none-any.whl`);if(!i.ok)throw new Error(`Could not load ${s} (${i.status}).`);return i.arrayBuffer()}));for(const s of f)await n.unpackArchive(s,"wheel",{extractDir:c});n.runPython(p),l=n,r({type:"status",phase:"ready"})}self.onmessage=async({data:e})=>{try{if(o||=d(),await o,e.type==="run"){const t=l.globals.get("run"),n=JSON.parse(t(JSON.stringify(e.bundle)));t.destroy?.(),r({type:"result",id:e.id,result:n})}}catch(t){o=null,r({type:"error",id:e.id,message:String(t?.message||t).split(`
`).filter(Boolean).slice(-2).join(" ")})}}})();
