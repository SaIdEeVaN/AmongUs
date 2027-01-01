(function(){"use strict";var p=`"""Runs a round's visible tests against a team's code inside Pyodide and says what happened, test by test.\r
\r
The page sends one JSON bundle: the kit (the visible tests, conftest and pytest.ini the release ships) plus the team's editable\r
files. This writes them to /work, forgets every module the previous run imported (so an edit is never hidden by a stale import),\r
runs real pytest with the release's own pytest.ini, and returns one row per test.\r
\r
Nothing here touches the game server. The score comes from the hidden tests in the scorer's sandbox; these results are a hint,\r
exactly like \`ship test\` on a laptop.\r
"""\r
import contextlib\r
import importlib\r
import io\r
import json\r
import os\r
import re\r
import shutil\r
import sys\r
import time\r
\r
ROOT = "/work"\r
FRAME = re.compile(r"^([\\w./-]+\\.py):(\\d+):", re.MULTILINE)\r
\r
\r
def _short(text, limit=240):\r
    text = " ".join(str(text or "").split())\r
    return text if len(text) <= limit else text[: limit - 1] + "…"\r
\r
\r
def _collection_error(text):\r
    """'orbitmart/accounts.py:30 · SyntaxError: ...' from the traceback pytest printed for a module that would not import."""\r
    where = ""\r
    for line in text.splitlines():\r
        body = line[1:].strip() if line.startswith("E") else ""\r
        if body.startswith('File "'):\r
            path = body.split('"')[1]\r
            where = "%s:%s" % (path.replace(ROOT + "/", ""), body.rsplit("line", 1)[-1].strip().split(",")[0])\r
    if not where:\r
        frames = [f for f in FRAME.findall(text) if not f[0].startswith(("/lib/", "_pytest", "pluggy"))]\r
        if frames:\r
            where = "%s:%s" % frames[-1]\r
    why = ""\r
    for line in reversed(text.splitlines()):\r
        body = line[1:].strip() if line.startswith("E") else ""\r
        if body and not body.startswith(('File "', "^", "~")):\r
            why = body\r
            break\r
    return where, _short(why)\r
\r
\r
def _failure(report):\r
    where, why = _crash(report)\r
    if not where.startswith(("orbitmart/", "tests/")):  # it blew up inside a library: point at the line of ours that called it\r
        ours = [f for f in FRAME.findall(str(getattr(report, "longrepr", "") or "")) if f[0].startswith("orbitmart/")]\r
        if ours:\r
            where = "%s:%s" % ours[-1]\r
    if "reading from stdin" in why:\r
        why = "input() cannot be used here: the tests have no keyboard. Take that line out."\r
    return where, why\r
\r
\r
def _crash(report):\r
    crash = getattr(getattr(report, "longrepr", None), "reprcrash", None)\r
    if crash is not None and getattr(crash, "message", None):\r
        path = str(getattr(crash, "path", "")).replace(ROOT + "/", "")\r
        where = "%s:%s" % (path, getattr(crash, "lineno", "")) if path else ""\r
        return where, _short(crash.message)\r
    return _collection_error(str(getattr(report, "longrepr", "") or ""))\r
\r
\r
def _forget_the_last_run():\r
    for name, module in list(sys.modules.items()):\r
        path = getattr(module, "__file__", None) or ""\r
        if path.startswith(ROOT + "/") or name == "orbitmart" or name.startswith("orbitmart."):\r
            del sys.modules[name]\r
    importlib.invalidate_caches()\r
\r
\r
def run(bundle_json):\r
    bundle = json.loads(bundle_json)\r
    shutil.rmtree(ROOT, ignore_errors=True)\r
    for name, text in bundle["files"].items():\r
        target = os.path.join(ROOT, name)\r
        os.makedirs(os.path.dirname(target), exist_ok=True)\r
        with open(target, "w", encoding="utf-8", newline="") as handle:\r
            handle.write(text)\r
    os.chdir(ROOT)\r
    _forget_the_last_run()\r
    if ROOT not in sys.path:\r
        sys.path.insert(0, ROOT)\r
    import pytest\r
\r
    class Collect:\r
        def __init__(self):\r
            self.rows = []\r
\r
        def pytest_runtest_logreport(self, report):\r
            if report.when == "call" or (report.outcome != "passed" and report.when in ("setup", "teardown")):\r
                where, why = ("", "") if report.passed else _failure(report)\r
                self.rows.append({"id": report.nodeid, "outcome": report.outcome if report.when == "call" else "error", "message": why,\r
                                  "where": where, "ms": int(report.duration * 1000)})\r
\r
        def pytest_collectreport(self, report):\r
            if report.failed:\r
                where, why = _failure(report)\r
                self.rows.append({"id": report.nodeid, "outcome": "collect-error", "message": why, "where": where, "ms": 0})\r
\r
    collect, printed, started = Collect(), io.StringIO(), time.time()\r
    with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):\r
        code = pytest.main(["-p", "no:cacheprovider", "--continue-on-collection-errors", "-q", "--no-header", "-rN", "tests"], plugins=[collect])\r
    if not collect.rows:  # pytest gave up before the first test, which is what sys.exit() at the top of a module does to it\r
        for name in bundle["files"]:\r
            if name.startswith("tests/test_") and name.endswith(".py"):\r
                collect.rows.append({"id": name, "outcome": "collect-error", "where": "", "ms": 0,\r
                                     "message": "The tests could not start: your code stopped Python while loading, for example with sys.exit(). Take that line out."})\r
    tail = [line for line in printed.getvalue().splitlines() if line.strip()][-1:]\r
    return json.dumps({"exit": int(code), "rows": collect.rows, "seconds": round(time.time() - started, 2), "summary": tail[0] if tail else ""})\r
`;const a="pyodide-314.0.8",h=["iniconfig-2.3.0","packaging-26.1","pluggy-1.6.0","pygments-2.20.0","pytest-9.0.2"];let o=null,l=null;const n=e=>self.postMessage(e);async function d(){n({type:"status",phase:"download"});const e="/runtime/",{loadPyodide:r}=await import(`${e}${a}/pyodide.mjs`),t=await r({indexURL:`${e}${a}/`});n({type:"status",phase:"unpack"});const c=t.runPython("import sysconfig; sysconfig.get_paths()['purelib']"),f=await Promise.all(h.map(async s=>{const i=await fetch(`${e}wheels/${s}-py3-none-any.whl`);if(!i.ok)throw new Error(`Could not load ${s} (${i.status}).`);return i.arrayBuffer()}));for(const s of f)await t.unpackArchive(s,"wheel",{extractDir:c});t.runPython(p),l=t,n({type:"status",phase:"ready"})}self.onmessage=async({data:e})=>{try{if(o||=d(),await o,e.type==="run"){const r=l.globals.get("run"),t=JSON.parse(r(JSON.stringify(e.bundle)));r.destroy?.(),n({type:"result",id:e.id,result:t})}}catch(r){o=null,n({type:"error",id:e.id,message:String(r?.message||r).split(`
`).filter(Boolean).slice(-2).join(" ")})}}})();
