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


@pytest.mark.parametrize(
    "bad",
    [
        b"not a zip",
        zip_of({"../evil.py": "x"}),
        zip_of({"/etc/passwd": "x"}),
        b"x" * (3 * 1024 * 1024),
    ],
    ids=["not_zip", "traversal", "absolute_path", "oversized_input"],
)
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
    assert outcome[3] == "uid %d" % (10001 if os.name == "nt" else os.getuid())  # the container runs as the server's own user, never as a hard-coded root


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
needs_local_cpp = pytest.mark.skipif(not shutil.which("g++") or not shutil.which("gcc"), reason="local GCC/G++ unavailable")


def cpp_fixed_release(number=1):
    cpp = pack.lang("cpp")
    with zipfile.ZipFile(io.BytesIO(cpp.release_zip(number))) as archive:
        release = {name: archive.read(name) for name in cpp.editable}
    fixes = [(e["id"], (cpp.path / e["fix"]).read_text()) for e in cpp.organic(number)]
    changed, _results = patching.apply_diffs(release, release, fixes, cpp.editable)
    return {name: data.decode("utf-8") for name, data in {**release, **changed}.items()}


@needs_docker_gpp
@needs_local_cpp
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
@needs_local_cpp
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
    monkeypatch.setenv("AMONGUS_WORKERS", "1")
    monkeypatch.setenv("AMONGUS_COMPILE_WORKERS", "2")
    monkeypatch.setenv("AMONGUS_RUNS", "1")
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

        async def start_run(player):
            team = teams[player // 2][0]
            view = game.ws_view(team)
            snapshot = {key: view[key] for key in ("round", "language", "rev")}
            response = await http.post("/api/workspace/run?queue=true", json=snapshot, headers=players[player])
            assert response.status_code in (200, 202), response.text
            return response.json()

        async def finish_run(player, job):
            ticket = job["ticket"]
            saw_queue = job["status"] == "queued"
            while job["status"] != "ready":
                assert job["status"] in ("queued", "running")
                await asyncio.sleep((job["poll_ms"] + player % 21 * 10) / 1000)
                response = await http.get("/api/workspace/run/" + ticket, headers=players[player])
                assert response.status_code in (200, 202), response.text
                job = response.json()
                assert ticket == job["ticket"]
            assert job["status"] == "ready"
            result = job["result"]
            assert result["exit"] == 0 and not result.get("timedOut"), result.get("summary")
            language = languages[(player // 2) % len(languages)]
            assert {r["id"] for r in result["rows"]} == set(pack.lang(language).round(1)["visible_ids"])
            return ticket, saw_queue

        async def press(player):
            return await finish_run(player, await start_run(player))

        # Two teammates share each run and three identical releases need only three builds.
        start = time.monotonic()
        replies = await asyncio.gather(*(press(i) for i in range(170)))
        assert all(replies[i][0] == replies[i + 1][0] for i in range(0, 170, 2))
        assert builds == Counter(languages)
        assert peak == 2
        report("170 presses, 170 results, 3 builds, peak %d, %.2fs" % (peak, time.monotonic() - start))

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
            replies = await asyncio.gather(*(press(i) for i in range(0, 170, 2)))
            assert len({ticket for ticket, _ in replies}) == 85
            queued = sum(saw_queue for _, saw_queue in replies)
            assert queued > 0
        finally:
            stop.set()
            await reader
        assert builds == Counter(languages[i % 3] for i in range(85))
        assert peak == 2 and active == 0
        assert not game._ws_run_flights and not game._ws_running
        p95 = quantiles(reads, n=100, method="inclusive")[94]
        report("85 distinct builds passed %s in %.2fs without resubmission, %d queued, %d state reads, p95 %.0fms" %
               (dict(builds), time.monotonic() - start, queued, len(reads), p95 * 1000))
        assert p95 < 2.5

        await rehearse_scoring_priority(http, players, start_run, finish_run)

    async def rehearse_scoring_priority(http, players, start_run, finish_run):
        # Use four of the C teams from the 170-player wave. Comments keep the three
        # visible builds distinct from one another and from the existing cache.
        c_players = [i * 2 for i in range(len(teams)) if languages[i % len(languages)] == "c"]
        first, second, waiting, submitting = c_players[:4]
        markers = {player: "// scoring rehearsal %s" % player for player in (first, second, waiting)}
        for player, marker in markers.items():
            team = teams[player // 2][0]
            item = game.ws_view(team)["files"][0]
            game.ws_save(team, item["path"], item["content"] + "\n" + marker + "\n", item["version"])

        start_together = threading.Event()
        scorer_ready = threading.Event()
        score_computed = threading.Event()
        publish_score = threading.Event()
        timings = {}
        real_scoring = game.scorer

        def measured_visible(language, number, files):
            player = next(player for player, marker in markers.items()
                          if any(marker.encode() in source for source in files.values()))
            if player != waiting:
                assert start_together.wait(15), "Scoring did not reach the combined rehearsal"
            started = time.monotonic()
            result = run(language, number, files)
            timings[player] = (started, time.monotonic())
            return result

        def measured_scoring(*args, **kwargs):
            scorer_ready.set()
            assert start_together.wait(15), "Visible builds did not reach the combined rehearsal"
            started = time.monotonic()
            result = real_scoring(*args, **kwargs)
            timings["score"] = (started, time.monotonic())
            score_computed.set()
            # Keep scoring marked active until we inspect the queue with both
            # visible slots idle. This prevents hardware speed changing the order.
            assert publish_score.wait(45), "Timed out waiting to check scoring priority"
            return result

        game.visible_runner = measured_visible
        game.scorer = measured_scoring
        try:
            async with asyncio.timeout(75):
                active_jobs = await asyncio.gather(start_run(first), start_run(second))
                assert all(job["status"] == "running" for job in active_jobs)
                queued = await start_run(waiting)
                assert queued["status"] == "queued"

                response = await http.post("/api/workspace/submit", headers=players[submitting])
                assert response.status_code == 200 and not response.json()["late"], response.text
                assert await asyncio.to_thread(scorer_ready.wait, 10)
                submission = "/api/ship/submission/%d" % response.json()["id"]
                start_together.set()

                await asyncio.gather(finish_run(first, active_jobs[0]), finish_run(second, active_jobs[1]))
                assert await asyncio.to_thread(score_computed.wait, 35)
                status = await http.get(submission, headers=players[submitting])
                assert status.status_code == 200 and status.json()["status"] == "running", status.text
                ticket_path = "/api/workspace/run/" + queued["ticket"]
                response = await http.get(ticket_path, headers=players[waiting])
                assert response.status_code == 202 and response.json()["status"] == "queued", response.text
                assert waiting not in timings
                assert game.ws_queue_stats()["waiting_for_scoring"]
                resumed = time.monotonic()
                publish_score.set()

                await finish_run(waiting, queued)
                status = await http.get(submission, headers=players[submitting])
                assert status.status_code == 200 and status.json()["status"] == "scored", status.text
                verdict = status.json()["summary"]
                assert verdict["visible_green"] and verdict["hidden_passed"] == len(pack.lang("c").round(1)["hidden_suite"])
                assert timings[waiting][0] >= resumed
                score_started, score_done = timings["score"]
                assert any(max(score_started, timings[player][0]) < min(score_done, timings[player][1])
                           for player in (first, second))
                report("C grading overlapped visible builds, scored in %.2fs, queued build resumed in %.2fs" %
                       (score_done - score_started, timings[waiting][0] - resumed))
        finally:
            start_together.set()
            publish_score.set()

    async def main():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
                await rehearse(http)

    asyncio.run(main())
def test_docker_runner_restores_windows_access_after_success(monkeypatch, tmp_path):
    calls = []

    monkeypatch.setattr(sandbox.os, "name", "nt")
    real_run = subprocess.run

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[0] == "whoami":
            return subprocess.CompletedProcess(command, 0, '"User","S-1-5-21-123"', "")
        if command[0] == "icacls":
            return subprocess.CompletedProcess(command, 0, "", "")
        if command[0] == "docker":
            return subprocess.CompletedProcess(command, 0, "", "")
        return real_run(command, **kwargs)

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)

    result = sandbox.DockerRunner()._docker(tmp_path, ["true"], timeout=5)

    assert result.returncode == 0
    assert any(command[0] == "icacls" for command in calls)


def test_docker_runner_reports_acl_restore_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(sandbox.os, "name", "nt")

    def fake_run(command, **kwargs):
        if command[0] == "whoami":
            return subprocess.CompletedProcess(command, 0, '"User","S-1-5-21-123"', "")
        if command[0] == "icacls":
            raise subprocess.CalledProcessError(1, command, stderr="access denied")
        if command[0] == "docker":
            return subprocess.CompletedProcess(command, 0, "", "")
        raise AssertionError(command)

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)

    with pytest.raises(sandbox.SandboxUnavailable, match="restore workspace permissions"):
        sandbox.DockerRunner()._docker(tmp_path, ["true"], timeout=5)


def test_docker_runner_preserves_startup_error_when_acl_restore_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(sandbox.os, "name", "nt")

    def fake_run(command, **kwargs):
        if command[0] == "whoami":
            return subprocess.CompletedProcess(command, 0, '"User","S-1-5-21-123"', "")
        if command[0] == "icacls":
            raise subprocess.CalledProcessError(1, command, stderr="access denied")
        if command[0] == "docker":
            raise OSError("docker unavailable")
        raise AssertionError(command)

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)

    with pytest.raises(sandbox.SandboxUnavailable, match="Docker could not be started"):
        sandbox.DockerRunner()._docker(tmp_path, ["true"], timeout=5)
def test_docker_runner_reports_timeout_when_kill_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(sandbox.os, "name", "nt")

    def fake_run(command, **kwargs):
        if command[0] == "whoami":
            return subprocess.CompletedProcess(
                command, 0, '"User","S-1-5-21-123"', ""
            )
        if command[0] == "docker" and command[1] == "run":
            raise subprocess.TimeoutExpired(command, 5)
        if command[0] == "docker" and command[1] == "kill":
            raise OSError("docker kill failed")
        if command[0] == "icacls":
            return subprocess.CompletedProcess(command, 0, "", "")
        raise AssertionError(command)

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)

    with pytest.raises(sandbox.SandboxUnavailable, match="could not be stopped"):
        sandbox.DockerRunner()._docker(tmp_path, ["true"], timeout=5)


def test_docker_runner_preserves_exit_125_when_acl_restore_fails(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(sandbox.os, "name", "nt")

    def fake_run(command, **kwargs):
        if command[0] == "whoami":
            return subprocess.CompletedProcess(
                command, 0, '"User","S-1-5-21-123"', ""
            )
        if command[0] == "docker":
            return subprocess.CompletedProcess(
                command, 125, "", "container startup failed"
            )
        if command[0] == "icacls":
            raise subprocess.CalledProcessError(
                1, command, stderr="access denied"
            )
        raise AssertionError(command)

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)

    with pytest.raises(
        sandbox.SandboxUnavailable,
        match="sandbox did not start.*permission recovery also failed",
    ):
        sandbox.DockerRunner()._docker(tmp_path, ["true"], timeout=5)