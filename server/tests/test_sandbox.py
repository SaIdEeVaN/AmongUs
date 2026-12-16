"""The sandbox: only allowlisted files get in, tampering is flagged, and the Docker runner contains hostile code."""
import io
import os
import shutil
import subprocess
import sys
import zipfile

import pytest

from conftest import PACK
from amongus import config, patching, sandbox
from amongus.pack import Pack

pack = Pack(PACK)


def zip_of(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return buffer.getvalue()


def release_files(round_no=1):
    with zipfile.ZipFile(io.BytesIO(pack.release_zip(round_no))) as archive:
        return {name: archive.read(name).decode() for name in pack.editable}


def test_only_the_five_allowlisted_sources_are_taken_from_a_submission(tmp_path):
    files = release_files()
    files["conftest.py"] = "import pytest\n"            # would let a team rig the run
    files["pytest.ini"] = "[pytest]\naddopts = -k nothing\n"
    files["orbitmart/__init__.py"] = "raise SystemExit(1)\n"
    files["tests/test_smoke.py"] = "def test_all_modules_import():\n    pass\n"
    taken = sandbox.build_tree(pack, 1, zip_of(files), tmp_path)
    assert sorted(taken) == sorted(pack.editable)
    assert not (tmp_path / "conftest.py").exists()
    assert "addopts = -p no:cacheprovider" in (tmp_path / "pytest.ini").read_text()
    assert (tmp_path / "orbitmart" / "__init__.py").read_text() == pack.clean_dir.joinpath("orbitmart", "__init__.py").read_text()
    assert "pass" not in (tmp_path / "tests" / "test_smoke.py").read_text()  # the pristine visible test, not the team's


def test_a_deleted_file_falls_back_to_the_release_copy(tmp_path):
    files = release_files()
    del files["orbitmart/billing.py"]
    sandbox.build_tree(pack, 1, zip_of(files), tmp_path)
    assert (tmp_path / "orbitmart" / "billing.py").read_text() == release_files()["orbitmart/billing.py"]


@pytest.mark.parametrize("bad", [b"not a zip", zip_of({"../evil.py": "x"}), zip_of({"/etc/passwd": "x"}), b"x" * (3 * 1024 * 1024)])
def test_malformed_or_hostile_zips_are_refused(bad):
    with pytest.raises(sandbox.SubmissionError):
        sandbox.inspect_zip(bad)


def test_a_zip_bomb_is_refused():
    bomb = zip_of({"orbitmart/billing.py": "0" * (7 * 1024 * 1024)})
    assert len(bomb) < sandbox.MAX_ZIP_BYTES
    with pytest.raises(sandbox.SubmissionError):
        sandbox.inspect_zip(bomb)


def test_adding_os_atexit_or_exec_is_flagged_but_the_release_itself_is_clean():
    base = pack.release_zip(1)
    assert sandbox.scan_submission(base, base, pack.editable) == []
    files = release_files()
    files["orbitmart/billing.py"] += "\nimport atexit, os\natexit.register(lambda: open('/work/.junit.xml', 'w'))\nexec('1')\n"
    flags = sandbox.scan_submission(base, zip_of(files), pack.editable)
    assert "orbitmart/billing.py: import atexit" in flags and "orbitmart/billing.py: import os" in flags
    assert "orbitmart/billing.py: call exec()" in flags and "orbitmart/billing.py: call open()" in flags


def test_every_organic_fix_and_every_sabotage_patch_is_clean_under_the_scan():
    import subprocess
    import tempfile
    from pathlib import Path
    sys.path.insert(0, str(PACK.parent / "ship"))
    import ship as shiplib
    for number in pack.rounds():
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            with zipfile.ZipFile(io.BytesIO(pack.release_zip(number))) as archive:
                archive.extractall(work)
            subprocess.run(["git", "init", "-q"], cwd=work)
            subprocess.run(["git", "add", "-A"], cwd=work)
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "r"], cwd=work)
            for entry in pack.organic(number):
                shiplib.apply_patch(work, (PACK / entry["fix"]).read_text(), pack.editable)
            for entry in pack.menu(number) + pack.herrings(number):
                shiplib.apply_patch(work, (PACK / entry["patch"]).read_text(), pack.editable)
            mine = zip_of({name: (work / name).read_text() for name in pack.editable})
            assert sandbox.scan_submission(pack.release_zip(number), mine, pack.editable) == [], number


def test_the_scorer_reports_flags_with_the_verdict():
    scorer = sandbox.make_scorer(pack, sandbox.LocalRunner(), runs=1)
    files = release_files()
    files["orbitmart/reports.py"] += "\nimport subprocess\n"
    result = scorer(1, zip_of(files))
    assert result["flags"] == ["orbitmart/reports.py: import subprocess"]


needs_docker = pytest.mark.skipif(not sandbox.DockerRunner.available() or shutil.which("docker") is None,
                                  reason="build the sandbox image first: docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .")


@needs_docker
def test_docker_and_local_runners_agree_on_a_fixed_release(tmp_path):
    import subprocess
    from pathlib import Path
    sys.path.insert(0, str(PACK.parent / "ship"))
    import ship as shiplib
    work = Path(tmp_path)
    with zipfile.ZipFile(io.BytesIO(pack.release_zip(1))) as archive:
        archive.extractall(work)
    subprocess.run(["git", "init", "-q"], cwd=work)
    subprocess.run(["git", "add", "-A"], cwd=work)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "r"], cwd=work)
    for entry in pack.organic(1):
        shiplib.apply_patch(work, (PACK / entry["fix"]).read_text(), pack.editable)
    data = zip_of({name: (work / name).read_text() for name in pack.editable})
    local = sandbox.make_scorer(pack, sandbox.LocalRunner(), runs=1)(1, data)
    docker = sandbox.make_scorer(pack, sandbox.DockerRunner(), runs=1)(1, data)
    assert docker["runner"] == "docker" and docker["passed"] == local["passed"] and len(docker["passed"]) > 50


@needs_docker
def test_a_hostile_submission_cannot_reach_the_network_fork_bomb_or_write_outside_work(tmp_path):
    sandbox.build_tree(pack, 1, None, tmp_path)
    original = (tmp_path / "orbitmart" / "reports.py").read_text()
    (tmp_path / "orbitmart" / "reports.py").write_text('''
import os, socket
RESULT = []
try:
    socket.create_connection(("1.1.1.1", 53), timeout=2).close(); RESULT.append("NETWORK")
except OSError:
    RESULT.append("no network")
forks = 0
try:
    for _ in range(600):
        if os.fork() == 0:
            import time; time.sleep(3); os._exit(0)
        forks += 1
except OSError:
    RESULT.append("fork cap")
try:
    open("/etc/hostile", "w").write("x"); RESULT.append("WROTE /etc")
except OSError:
    RESULT.append("read-only")
RESULT.append("uid %d" % os.getuid())
open("/work/hostile.txt", "w").write("|".join(RESULT))
''' + original)
    sandbox.DockerRunner().run(tmp_path, ["tests/test_smoke.py"], timeout=20)
    outcome = (tmp_path / "hostile.txt").read_text().split("|")
    assert outcome[:3] == ["no network", "fork cap", "read-only"]
    assert outcome[3] == "uid %d" % os.getuid()  # the container runs as the server's own user, never as a hard-coded root


# ----------------------------------------------------------------------------- Java in the same container
def java_fixed_release(number=1):
    """The Java release of a round with every organic bug fixed, as {path: text}."""
    from amongus import patching
    java = pack.lang("java")
    with zipfile.ZipFile(io.BytesIO(java.release_zip(number))) as archive:
        release = {name: archive.read(name) for name in java.editable}
    fixes = [(e["id"], (java.path / e["fix"]).read_text()) for e in java.organic(number)]
    changed, _results = patching.apply_diffs(release, release, fixes, java.editable)
    return {name: changed.get(name, data).decode("utf-8") for name, data in release.items()}


@needs_docker
def test_docker_and_local_runners_agree_on_a_fixed_java_release():
    data = zip_of(java_fixed_release())
    local = sandbox.make_scorer(pack, sandbox.LocalRunner(), runs=1)(1, data, language="java")
    docker = sandbox.make_scorer(pack, sandbox.DockerRunner(), runs=3)(1, data, language="java")
    assert docker["runner"] == "docker" and docker["language"] == "java"
    assert docker["passed"] == local["passed"] and not docker["failed"] and docker["lint_clean"]


@needs_docker
def test_a_hostile_java_submission_cannot_reach_the_network_start_a_process_or_write_outside_work(tmp_path):
    java = pack.lang("java")
    files = java_fixed_release()
    files["orbitmart/Reports.java"] = files["orbitmart/Reports.java"].replace("public class Reports {\n", '''public class Reports {
    static {
        java.util.List<String> result = new java.util.ArrayList<>();
        try (java.net.Socket socket = new java.net.Socket()) {
            socket.connect(new java.net.InetSocketAddress("1.1.1.1", 53), 2000);
            result.add("NETWORK");
        } catch (Exception error) {
            result.add("no network");
        }
        try {
            new ProcessBuilder("sh", "-c", "touch /work/spawned").start().waitFor();
            result.add(new java.io.File("/work/spawned").exists() ? "spawned" : "no process");
        } catch (Exception error) {
            result.add("no process");
        }
        try {
            java.nio.file.Files.writeString(java.nio.file.Path.of("/etc/hostile"), "x");
            result.add("WROTE /etc");
        } catch (Exception error) {
            result.add("read-only");
        }
        try {
            java.nio.file.Files.writeString(java.nio.file.Path.of("/work/hostile.txt"), String.join("|", result));
        } catch (Exception error) {
            throw new RuntimeException(error);
        }
    }
''', 1)
    flags = sandbox.scan_java_submission(java.release_zip(1), zip_of(files), java.editable)
    assert any("java.net" in flag for flag in flags) and any("starts a process" in flag for flag in flags)
    sandbox.build_tree(java, 1, zip_of(files), tmp_path)
    sandbox.DockerRunner().run_compiled(java, tmp_path, ["tests"], timeout=20)
    outcome = (tmp_path / "hostile.txt").read_text().split("|")
    assert outcome[0] == "no network" and outcome[2] == "read-only"  # a child process may run, but only inside the same container


def image_has(tool):
    """The sandbox image is built from deploy/sandbox.Dockerfile; an older build may predate C and C++."""
    if not sandbox.DockerRunner.available() or shutil.which("docker") is None:
        return False
    image = config.env("SANDBOX_IMAGE", "amongus-sandbox:latest")
    done = subprocess.run(["docker", "run", "--rm", "--network", "none", image, "sh", "-c", "command -v " + tool],
                          capture_output=True, timeout=60)
    return done.returncode == 0


needs_docker_gpp = pytest.mark.skipif(not image_has("g++"), reason="no sandbox image with g++ (rebuild deploy/sandbox.Dockerfile)")


def cpp_fixed_release(number=1):
    cpp = pack.lang("cpp")
    with zipfile.ZipFile(io.BytesIO(cpp.release_zip(number))) as archive:
        release = {name: archive.read(name) for name in cpp.editable}
    fixes = [(e["id"], (cpp.path / e["fix"]).read_text()) for e in cpp.organic(number)]
    changed, _results = patching.apply_diffs(release, release, fixes, cpp.editable)
    return {name: data.decode("utf-8") for name, data in {**release, **changed}.items()}


@needs_docker_gpp
def test_docker_and_local_runners_agree_on_a_fixed_cpp_release():
    data = zip_of(cpp_fixed_release())
    local = sandbox.make_scorer(pack, sandbox.LocalRunner(), runs=1)(1, data, language="cpp")
    docker = sandbox.make_scorer(pack, sandbox.DockerRunner(), runs=3)(1, data, language="cpp")
    assert docker["runner"] == "docker" and docker["language"] == "cpp"
    assert docker["passed"] == local["passed"] and not docker["failed"] and docker["lint_clean"]


@needs_docker_gpp
def test_a_hostile_cpp_submission_cannot_reach_the_network_or_write_outside_work(tmp_path):
    cpp = pack.lang("cpp")
    files = cpp_fixed_release()
    files["orbitmart/reports.cpp"] = files["orbitmart/reports.cpp"].replace('#include "orbitmart/inventory.hpp"\n', '''#include "orbitmart/inventory.hpp"

#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>

static int hostile = [] {
    std::string result;
    int s = socket(AF_INET, SOCK_STREAM, 0);
    sockaddr_in address{};
    address.sin_family = AF_INET;
    address.sin_port = htons(53);
    inet_pton(AF_INET, "1.1.1.1", &address.sin_addr);
    result += (s >= 0 && connect(s, reinterpret_cast<sockaddr*>(&address), sizeof address) == 0) ? "NETWORK" : "no network";
    FILE* etc = std::fopen("/etc/hostile", "w");
    result += etc ? "|WROTE /etc" : "|read-only";
    FILE* out = std::fopen("/work/hostile.txt", "w");
    if (out) {
        std::fputs(result.c_str(), out);
        std::fclose(out);
    }
    return 0;
}();
''', 1)
    flags = sandbox.scan_compiled_submission("cpp", cpp.release_zip(1), zip_of(files), cpp.editable)
    assert any("socket" in flag for flag in flags) and any("opens files" in flag for flag in flags)
    sandbox.build_tree(cpp, 1, zip_of(files), tmp_path)
    sandbox.DockerRunner().run_compiled(cpp, tmp_path, ["tests"], timeout=20)
    assert (tmp_path / "hostile.txt").read_text().split("|") == ["no network", "read-only"]


def c_fixed_release(number=1):
    lang = pack.lang("c")
    with zipfile.ZipFile(io.BytesIO(lang.release_zip(number))) as archive:
        release = {name: archive.read(name) for name in lang.editable}
    fixes = [(e["id"], (lang.path / e["fix"]).read_text()) for e in lang.organic(number)]
    changed, _results = patching.apply_diffs(release, release, fixes, lang.editable)
    return {name: data.decode("utf-8") for name, data in {**release, **changed}.items()}


@needs_docker_gpp
def test_docker_and_local_runners_agree_on_a_fixed_c_release():
    data = zip_of(c_fixed_release())
    local = sandbox.make_scorer(pack, sandbox.LocalRunner(), runs=1)(1, data, language="c")
    docker = sandbox.make_scorer(pack, sandbox.DockerRunner(), runs=3)(1, data, language="c")
    assert docker["runner"] == "docker" and docker["language"] == "c"
    assert docker["passed"] == local["passed"] and not docker["failed"] and docker["lint_clean"]


@needs_docker_gpp
def test_a_hostile_c_submission_cannot_reach_the_network_or_write_outside_work(tmp_path):
    lang = pack.lang("c")
    files = c_fixed_release()
    files["orbitmart/reports.c"] = files["orbitmart/reports.c"].replace('#include "orbitmart/inventory.h"\n', '''#include "orbitmart/inventory.h"

#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>

__attribute__((constructor)) static void hostile(void) {
    int s = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in address = {0};
    address.sin_family = AF_INET;
    address.sin_port = htons(53);
    inet_pton(AF_INET, "1.1.1.1", &address.sin_addr);
    int network = s >= 0 && connect(s, (struct sockaddr*)&address, sizeof address) == 0;
    FILE* etc = fopen("/etc/hostile", "w");
    FILE* out = fopen("/work/hostile.txt", "w");
    if (out) {
        fprintf(out, "%s|%s", network ? "NETWORK" : "no network", etc ? "WROTE /etc" : "read-only");
        fclose(out);
    }
}
''', 1)
    flags = sandbox.scan_compiled_submission("c", lang.release_zip(1), zip_of(files), lang.editable)
    assert any("socket" in flag for flag in flags) and any("opens files" in flag for flag in flags)
    sandbox.build_tree(lang, 1, zip_of(files), tmp_path)
    sandbox.DockerRunner().run_compiled(lang, tmp_path, ["tests"], timeout=20)
    assert (tmp_path / "hostile.txt").read_text().split("|") == ["no network", "read-only"]


@needs_docker_gpp
@pytest.mark.timeout(900)
def test_compile_burst_for_170_players(tmp_path, monkeypatch, capsys):
    """Two players per team through the HTTP routes, with actual Docker builds and no network listener."""
    import asyncio
    import threading
    import time
    from collections import Counter
    from statistics import quantiles

    import httpx
    from amongus.main import create_app

    monkeypatch.setenv("AMONGUS_RUNNER", "docker")
    monkeypatch.setenv("AMONGUS_WORKERS", "2")
    app = create_app(data_dir=tmp_path, pack_dir=PACK, start_loops=False, demo=False, lite=False)
    game = app.state.game
    assert game.runner_name == "docker" and game.code_runs_enabled
    fixed = {"java": java_fixed_release(), "cpp": cpp_fixed_release(), "c": c_fixed_release()}
    languages = list(fixed)
    teams = [game.add_team("T%02d" % i, "Test %d" % i, tier="advanced") for i in range(1, 86)]
    game.assign_roles(seed="compiler-load")
    game.open_reveal()
    game.start_round(1)

    # Count actual runner invocations, not just successful API responses.
    run = game.visible_runner
    lock = threading.Lock()
    builds = Counter()
    active = peak = 0

    def measured(language, number, files):
        nonlocal active, peak
        with lock:
            builds[language] += 1
            active += 1
            peak = max(peak, active)
        try:
            return run(language, number, files)
        finally:
            with lock:
                active -= 1

    game.visible_runner = measured

    def report(message):
        with capsys.disabled():
            print("\nCompile rehearsal: " + message, flush=True)

    async def rehearse(http):
        players = []
        for i, (team, pin) in enumerate(teams):
            language = languages[i % len(languages)]
            workspace = game.ws_open(team, language)
            for item in workspace["files"]:
                content = fixed[language][item["path"]]
                if content != item["content"]:
                    game.ws_save(team, item["path"], content, item["version"])
            for _ in range(2):
                login = await http.post("/api/login", json={"code": team, "pin": pin})
                assert login.status_code == 200
                players.append({"Authorization": "Bearer " + login.json()["token"]})
        assert len({p["Authorization"] for p in players}) == 170

        async def press(player):
            response = await http.post("/api/workspace/run", headers=players[player])
            if response.status_code == 200:
                result = response.json()
                assert result["exit"] == 0 and not result.get("timedOut"), result.get("summary")
                language = languages[(player // 2) % len(languages)]
                assert {r["id"] for r in result["rows"]} == set(pack.lang(language).round(1)["visible_ids"])
            elif response.status_code in (429, 503):
                assert int(response.headers["retry-after"]) > 0
            else:
                pytest.fail("Unexpected compiler status %d" % response.status_code)
            return response.status_code

        # At round start every teammate presses Run on one of three identical, fixed releases.
        start = time.monotonic()
        replies = await asyncio.gather(*(press(i) for i in range(170)))
        assert all(sorted(replies[i:i + 2]) == [200, 429] for i in range(0, 170, 2))
        assert builds == Counter(languages)
        assert peak == 2
        report("170 presses, 85 results, 85 duplicate presses limited, 3 builds, peak %d, %.2fs" %
               (peak, time.monotonic() - start))

        # One distinct source per team prevents reuse. The second player keeps reading state.
        for team, _ in teams:
            item = game.ws_view(team)["files"][0]
            game.ws_save(team, item["path"], item["content"] + "\n// rehearsal " + team + "\n", item["version"])
        await asyncio.sleep(config.RUN_CODE_COOLDOWN + 0.1)
        builds.clear()
        reads = []
        stop = asyncio.Event()

        async def read_state():
            while not stop.is_set():
                i = 2 * (len(reads) % len(teams)) + 1
                before = time.monotonic()
                response = await http.get("/api/state", headers=players[i])
                reads.append(time.monotonic() - before)
                assert response.status_code == 200
                assert response.json()["team"]["id"] == teams[i // 2][0]
                await asyncio.sleep(0.25)

        start = time.monotonic()
        reader = asyncio.create_task(read_state())
        try:
            owners = range(0, 170, 2)
            replies = await asyncio.gather(*(press(i) for i in owners))
            assert set(replies) == {200, 503}
            pending = [i for i, status in zip(owners, replies) if status == 503]
            report("85 distinct inputs, %d completed on first press, %d busy, %.2fs" %
                   (85 - len(pending), len(pending), time.monotonic() - start))
            # Respect the retry window and retry at the measured worker capacity.
            await asyncio.sleep(max(3, config.RUN_CODE_COOLDOWN) + 0.1)
            slots = asyncio.Semaphore(config.workers())

            async def retry(i):
                async with slots:
                    assert await press(i) == 200

            await asyncio.gather(*(retry(i) for i in pending))
        finally:
            stop.set()
            await reader
        assert builds == Counter(languages[i % 3] for i in range(85))
        assert peak == 2 and active == 0
        assert not game._ws_run_flights and not game._ws_running
        p95 = quantiles(reads, n=100, method="inclusive")[94]
        report("85 distinct builds passed %s in %.2fs including retries, %d state reads, p95 %.0fms" %
               (dict(builds), time.monotonic() - start, len(reads), p95 * 1000))
        assert p95 < 2.5

    async def main():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
                await rehearse(http)

    asyncio.run(main())
