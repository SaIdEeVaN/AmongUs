"""Scoring sandbox. Hidden tests live only here.

Defences, in order:
  1. only the five allowlisted source files are copied out of a submission; a team-supplied
     conftest.py, pytest.ini or sitecustomize can never reach the test run;
  2. pristine hidden and visible tests and our own pytest.ini are overlaid;
  3. production runs inside Docker with no network, 256 MB, 1 CPU, 128 pids; the local runner
     (development and the public demo) applies rlimits but is NOT a security boundary;
  4. every submission runs three times and the median result counts, so a flaky test cannot decide a round.
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from . import config, langs

PYTEST_INI = "[pytest]\npythonpath = .\naddopts = -p no:cacheprovider --import-mode=importlib -q\n"
MAX_ZIP_BYTES = 2 * 1024 * 1024
MAX_UNPACKED_BYTES = 6 * 1024 * 1024
MAX_MEMBERS = 400


class SubmissionError(Exception):
    pass


def inspect_zip(data):
    """Reject anything that is not a modest, well-formed zip; returns the ZipFile."""
    if len(data) > MAX_ZIP_BYTES:
        raise SubmissionError("zip is larger than %d KB" % (MAX_ZIP_BYTES // 1024))
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except Exception:  # a damaged directory also raises NotImplementedError, UnicodeDecodeError and others
        raise SubmissionError("not a zip file")
    infos = archive.infolist()
    if len(infos) > MAX_MEMBERS:
        raise SubmissionError("too many files in the zip")
    if sum(info.file_size for info in infos) > MAX_UNPACKED_BYTES:
        raise SubmissionError("zip unpacks to more than %d MB" % (MAX_UNPACKED_BYTES // (1024 * 1024)))
    for info in infos:
        name = info.filename
        if name.startswith("/") or ".." in name.replace("\\", "/").split("/") or ":" in name.split("/")[0]:
            raise SubmissionError("unsafe path in zip: %r" % name)
    try:  # sizes are bounded above; a member that cannot be read (bad checksum, encrypted) is found now, not in the scorer
        damaged = archive.testzip()
    except Exception:
        damaged = True
    if damaged:
        raise SubmissionError("the zip is damaged")
    return archive


def read_member(archive, name):
    names = {info.filename.replace("\\", "/"): info for info in archive.infolist()}
    info = names.get(name)
    if info is None or info.is_dir():
        return None
    return archive.read(info)


def build_tree(pack, round_no, submission_zip, destination):
    """Assemble the tree the hidden tests run against. Returns the list of files taken from the team.

    `pack` is the pack of the submission's language: Python gets its __init__.py and pytest.ini, a compiled language its test kit."""
    destination = Path(destination)
    release = zipfile.ZipFile(io.BytesIO(pack.release_zip(round_no)))
    team = inspect_zip(submission_zip) if submission_zip else None
    (destination / "orbitmart").mkdir(parents=True, exist_ok=True)
    if pack.language == "python":
        shutil.copy(pack.clean_dir / "orbitmart" / "__init__.py", destination / "orbitmart" / "__init__.py")
    else:
        shutil.copytree(pack.kit_dir, destination, dirs_exist_ok=True)
    taken = []
    for name in pack.editable:
        data = read_member(team, name) if team else None
        if data is None:
            data = release.read(name)  # a deleted file falls back to the release's own copy
        else:
            taken.append(name)
        (destination / name).write_bytes(data)
    shutil.copytree(pack.visible_dir(round_no), destination, dirs_exist_ok=True)
    shutil.copytree(pack.hidden_dir, destination / "hidden", dirs_exist_ok=True)
    if pack.language == "python":
        (destination / "pytest.ini").write_text(PYTEST_INI, encoding="utf-8")
    return taken


def build_visible_tree(pack, round_no, files, destination):
    """The tree for Run code: the team's saved files, the round's visible tests and the kit. No hidden test is ever here."""
    destination = Path(destination)
    release = zipfile.ZipFile(io.BytesIO(pack.release_zip(round_no)))
    (destination / "orbitmart").mkdir(parents=True, exist_ok=True)
    if pack.language != "python":
        shutil.copytree(pack.kit_dir, destination, dirs_exist_ok=True)
    for name in pack.editable:
        data = files.get(name)
        (destination / name).write_bytes(data if data is not None else release.read(name))
    shutil.copytree(pack.visible_dir(round_no), destination, dirs_exist_ok=True)


SUSPECT_MODULES = {
    "os", "sys", "subprocess", "socket", "ctypes", "atexit", "importlib", "builtins", "inspect", "gc", "signal", "resource",
    "threading", "multiprocessing", "shutil", "pathlib", "tempfile", "glob", "pytest", "_pytest", "unittest", "pickle", "marshal",
    "urllib", "http", "requests", "sqlite3", "faulthandler", "traceback", "site", "runpy", "code", "pty", "fcntl",
}
SUSPECT_CALLS = {"open", "exec", "eval", "compile", "__import__", "getattr", "setattr", "delattr", "globals", "locals", "vars", "breakpoint", "input", "exit", "quit"}
SUSPECT_DUNDERS = {"__subclasses__", "__globals__", "__builtins__", "__bases__", "__mro__", "__code__", "__closure__", "__getattribute__", "__loader__", "__dict__", "__import__"}


def _signals(source):
    import ast
    tree = ast.parse(source)
    imports, calls, dunders = set(), set(), set()
    own = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            imports.add(node.module.split(".")[0])
        elif isinstance(node, ast.Name) and node.id in SUSPECT_DUNDERS:
            dunders.add(node.id)
        elif isinstance(node, ast.Name) and node.id not in own:  # any mention, not only a call: `run = eval` hides the call
            calls.add(node.id)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            calls.add(node.func.id)
        elif isinstance(node, ast.Attribute) and node.attr in SUSPECT_DUNDERS:
            dunders.add(node.attr)
    return {"import " + m for m in imports & SUSPECT_MODULES} | {"call " + c + "()" for c in calls & SUSPECT_CALLS} | {"uses " + d for d in dunders}


def scan_submission(release_zip, team_zip, editable):
    """What did the team ADD that the release did not already do? Orbit Mart needs none of these, so any hit goes
    to the judges. This does not stop a determined cheater (code that shares the test process can tamper with
    its own results); it makes tampering visible so a human can rule before prizes are paid."""
    release = inspect_zip(release_zip)
    team = inspect_zip(team_zip)
    flags = []
    for name in editable:
        mine, base = read_member(team, name), read_member(release, name)
        if mine is None:
            continue
        try:
            added = _signals(mine.decode("utf-8")) - (_signals(base.decode("utf-8")) if base else set())
        except (SyntaxError, UnicodeDecodeError, ValueError):
            continue  # code that does not even parse cannot run
        flags += ["%s: %s" % (name, item) for item in sorted(added)]
    return flags


JAVA_SUSPECT = {
    "java.io": "uses java.io", "java.nio": "uses java.nio", "java.net": "uses java.net", "java.lang.reflect": "uses reflection",
    "java.lang.invoke": "uses method handles", "Runtime": "uses Runtime", "ProcessBuilder": "starts a process", "System.exit": "calls System.exit",
    "Thread": "uses threads", "Executor": "uses threads", "ClassLoader": "uses a class loader", "setAccessible": "uses setAccessible",
    "getDeclared": "uses reflection", "Unsafe": "uses Unsafe", "native": "declares a native method", "System.set": "replaces System streams",
    "System.getenv": "reads the environment", "System.getProperty": "reads system properties", "testkit": "touches the test kit",
    "Class.forName": "loads classes by name", "StackWalker": "walks the stack", "getStackTrace": "reads the stack", "Judge": "touches the judge",
}


def _java_signals(source):
    import re
    without_comments = re.sub(r"/\*.*?\*/|//[^\n]*", " ", source, flags=re.S)
    without_strings = re.sub(r'"(?:\\.|[^"\\])*"', '""', without_comments)
    found = set()
    for token, label in JAVA_SUSPECT.items():
        if re.search(r"(?<![\w.])" + re.escape(token) + r"(?![\w])", without_strings):
            found.add(label)
    package = re.search(r"^\s*package\s+([\w.]+)\s*;", without_strings, flags=re.M)
    if package and package.group(1) != "orbitmart":
        found.add("declares package " + package.group(1))
    return found


NATIVE_SUSPECT = {
    "fstream": "uses file streams", "ofstream": "uses file streams", "ifstream": "uses file streams", "fopen": "opens files", "FILE": "uses C files", "open": "opens files", "write": "writes to a file",
    "read": "reads a file descriptor", "fork": "starts a process", "exec": "starts a program", "execv": "starts a program",
    "execve": "starts a program", "system": "runs a shell command", "popen": "runs a shell command", "unistd": "uses POSIX calls",
    "syscall": "makes system calls", "asm": "uses inline assembly", "__asm__": "uses inline assembly", "__attribute__": "uses attributes",
    "exit": "calls exit", "_exit": "calls _exit", "quick_exit": "calls quick_exit", "abort": "calls abort", "atexit": "registers exit code",
    "signal": "handles signals", "sigaction": "handles signals", "getenv": "reads the environment", "dlsym": "looks up symbols",
    "dlopen": "loads libraries", "setjmp": "uses setjmp", "longjmp": "uses longjmp", "thread": "uses threads", "pthread": "uses threads",
    "testkit": "touches the test kit", "check": "touches the test kit", "Registrar": "touches the test kit", "registry": "touches the test kit",
    "freopen": "replaces standard streams", "dup2": "replaces file descriptors", "mmap": "maps memory", "mprotect": "changes memory protection",
}


def _native_signals(source):
    import re
    without_comments = re.sub(r"/\*.*?\*/|//[^\n]*", " ", source, flags=re.S)
    without_strings = re.sub(r'"(?:\\.|[^"\\])*"', '""', without_comments)
    found = set()
    for token, label in NATIVE_SUSPECT.items():
        if re.search(r"(?<![\w])" + re.escape(token) + r"(?![\w])", without_strings):
            found.add(label)
    for header in re.findall(r"#\s*include\s*[<\"]([^>\"]+)[>\"]", without_comments):
        if not header.startswith("orbitmart/") and header not in NATIVE_HEADERS:
            found.add("includes <%s>" % header)
    return found


# what Orbit Mart's own files include; anything else a team adds is worth a look
NATIVE_HEADERS = {"algorithm", "cctype", "cmath", "cstdio", "cstdlib", "map", "optional", "stdexcept", "string", "utility", "vector",
                  "testkit/calendar.hpp", "set", "numeric", "sstream", "iostream", "functional", "tuple", "array", "unordered_map",
                  "unordered_set", "climits", "cstring", "iomanip", "limits", "list", "deque", "queue", "stack", "cstdint",
                  "ctype.h", "math.h", "stdio.h", "stdlib.h", "string.h", "stdbool.h", "stddef.h", "limits.h", "stdint.h",
                  "testkit/calendar.h"}


def scan_compiled_submission(language, release_zip, team_zip, editable):
    """scan_submission for a compiled language: APIs Orbit Mart never needs, that a team ADDED. A hit goes to the judges; it does
    not stop a run."""
    signals = _native_signals if language in langs.NATIVE else _java_signals
    release = inspect_zip(release_zip)
    team = inspect_zip(team_zip)
    flags = []
    for name in editable:
        mine, base = read_member(team, name), read_member(release, name)
        if mine is None:
            continue
        try:
            added = signals(mine.decode("utf-8")) - (signals(base.decode("utf-8")) if base else set())
        except UnicodeDecodeError:
            continue
        flags += ["%s: %s" % (name, item) for item in sorted(added)]
    return flags


def scan_java_submission(release_zip, team_zip, editable):
    """scan_submission for Java: APIs Orbit Mart never needs, that a team ADDED. A hit goes to the judges; it does not stop a run."""
    release = inspect_zip(release_zip)
    team = inspect_zip(team_zip)
    flags = []
    for name in editable:
        mine, base = read_member(team, name), read_member(release, name)
        if mine is None:
            continue
        try:
            added = _java_signals(mine.decode("utf-8")) - (_java_signals(base.decode("utf-8")) if base else set())
        except UnicodeDecodeError:
            continue
        flags += ["%s: %s" % (name, item) for item in sorted(added)]
    return flags


def parse_junit(path):
    results = {}
    path = Path(path)
    if not path.exists():
        return results
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return results
    for case in root.iter("testcase"):
        classname = case.get("classname") or ""
        name = case.get("name") or ""
        node = classname.replace(".", "/") + ".py::" + name if classname else name
        failed = case.find("failure") is not None or case.find("error") is not None
        results[node] = not failed and case.find("skipped") is None
    return results


def _clean_env():
    keep = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG", "LC_ALL")
    env = {key: value for key, value in os.environ.items() if key in keep}
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0", "HOME": tempfile.gettempdir()})
    return env


def _limits(timeout):  # POSIX only; skipped on Windows
    try:
        import resource
    except ImportError:
        return None

    def apply():
        os.setsid()
        resource.setrlimit(resource.RLIMIT_CPU, (timeout + 5, timeout + 5))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024, 1536 * 1024 * 1024))
    return apply


def _pytest_limits(timeout):
    """One endless loop costs its own test two seconds, not the whole run: pytest stops it and goes on, and stops itself in time to write
    the results it has. The caller's hard limit is the fallback for code that pytest cannot interrupt."""
    return ["-o", "timeout=%d" % min(config.PYTEST_TEST_TIMEOUT, max(1, timeout // 2)), "-o", "session_timeout=%d" % max(1, timeout - 5)]


def pytest_targets(ids):
    """Test files plus a -k filter, never bare ids: pytest refuses the whole run when one id cannot be collected, so a syntax error in one
    module would hide the results of the other four."""
    names = sorted({test.split("::")[-1].split("[")[0] for test in ids})
    return [*sorted({test.split("::")[0] for test in ids}), "-k", " or ".join(names)]


def run_suite(runner, tree, ids):
    """One pytest run of the round's visible and hidden tests. When the run dies without a result (a loop at import time, a killed
    process), every test file runs alone, so only the files that touch the broken module fail."""
    results = runner.run(tree, pytest_targets(ids), timeout=config.PYTEST_TIMEOUT)
    if not results:
        for name in sorted({test.split("::")[0] for test in ids}):
            _drop_report(tree)
            results.update(runner.run(tree, pytest_targets([t for t in ids if t.startswith(name + "::")]), timeout=config.PYTEST_FILE_TIMEOUT))
    return results


def _drop_report(tree):
    (Path(tree) / ".junit.xml").unlink(missing_ok=True)


class LocalRunner:
    """Development and demo runner. Not isolated from the network or the machine."""

    name = "local"

    def run(self, tree, targets, timeout=None):
        timeout = timeout or config.SANDBOX_TIMEOUT
        junit = Path(tree) / ".junit.xml"
        command = [sys.executable, "-m", "pytest", "--continue-on-collection-errors", "--junitxml", str(junit), *targets]
        if _has_timeout_plugin():
            command += _pytest_limits(timeout)
        kwargs = {"cwd": tree, "env": _clean_env(), "capture_output": True, "timeout": timeout}
        if os.name == "posix":
            kwargs["preexec_fn"] = _limits(timeout)
        try:
            subprocess.run(command, **kwargs)
        except subprocess.TimeoutExpired:
            pass  # whatever finished is in the junit file; the rest counts as failed
        return parse_junit(junit)

    def run_compiled(self, pack, tree, targets, only=None, repeat=1, timeout=None):
        """A compiled language's judge on this machine. Returns ({canonical id: passed}, raw judge output)."""
        timeout = timeout or config.SANDBOX_TIMEOUT
        return langs.run_local(pack.language, tree, pack.editable, targets, pack.translator, pack.kit_dir, only=only, repeat=repeat,
                               timeout=timeout)

    def lint(self, tree):
        try:
            done = subprocess.run([sys.executable, "-m", "pyflakes", "orbitmart"], cwd=tree, env=_clean_env(),
                                  capture_output=True, text=True, timeout=30)
        except (subprocess.TimeoutExpired, OSError):
            return None
        if "No module named pyflakes" in done.stderr:
            return None
        return len([line for line in (done.stdout + done.stderr).splitlines() if line.strip()])


class SandboxUnavailable(RuntimeError):
    """Docker could not start the sandbox. That is the organizer's problem to fix, never a team's score of zero."""


class DockerRunner:
    """Production runner: no network, 256 MB, 1 CPU, 128 pids, read-only code mount."""

    name = "docker"

    def __init__(self, image=None):
        self.image = image or config.env("SANDBOX_IMAGE", "amongus-sandbox:latest")

    def _docker(self, tree, inner, timeout, memory_mb=None, cpus=1):
        name = "amongus-" + uuid.uuid4().hex[:12]
        tree = str(Path(tree).resolve())

        def restore_windows_access():
            if os.name != "nt":
                return

            identity = subprocess.run(
                ["whoami", "/user", "/fo", "csv", "/nh"],
                capture_output=True, text=True, check=True,
            )
            fields = identity.stdout.strip().strip('"').split('","')
            sid = fields[-1].strip('"')
            if not sid.startswith("S-1-"):
                raise RuntimeError("Could not determine Windows user SID.")

            subprocess.run(
                ["icacls", tree, "/grant:r", f"*{sid}:(OI)(CI)F", "/T", "/C"],
                capture_output=True, text=True, check=True,
            )

        command = [
            "docker", "run", "--rm", "--name", name, "--network", "none",
            "--memory", "%dm" % (memory_mb or config.SANDBOX_MEMORY_MB),
            "--cpus", str(cpus), "--pids-limit", "128",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--read-only", "--tmpfs", "/tmp:rw,exec,size=64m",
            "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1",
            "-e", "PYTHONHASHSEED=0",
        ]

        if hasattr(os, "getuid"):
            command += ["--user", "%d:%d" % (os.getuid(), os.getgid())]
        else:
            command += ["--user", "10001:10001"]

        command += ["-v", tree + ":/work", "-w", "/work", self.image, *inner]

        done = None
        timed_out = False
        startup_error = None
        kill_error = None

        try:
            done = subprocess.run(
                command, capture_output=True, text=True, timeout=timeout + 10
            )
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                subprocess.run(
    ["docker", "kill", name],
    capture_output=True, text=True, check=True, timeout=10,)
            except (OSError, subprocess.SubprocessError) as error:
                kill_error = error
        except OSError as error:
            startup_error = error

        restore_error = None
        try:
            restore_windows_access()
        except Exception as error:
            restore_error = error

        if startup_error is not None:
            message = "Docker could not be started: %s" % startup_error
            if restore_error is not None:
                message += "; workspace permission recovery also failed: %s" % restore_error
            raise SandboxUnavailable(message) from startup_error

        if done is not None and done.returncode == 125:
            message = "the sandbox did not start: %s" % (
                done.stderr.strip()[:300] or "docker run failed"
            )
            if restore_error is not None:
                message += "; workspace permission recovery also failed: %s" % restore_error
            raise SandboxUnavailable(message)

        if kill_error is not None:
            message = "Docker timed out and could not be stopped: %s" % kill_error
            if restore_error is not None:
                message += "; workspace permission recovery also failed: %s" % restore_error
            raise SandboxUnavailable(message) from kill_error

        if restore_error is not None:
            raise SandboxUnavailable(
                "Could not restore workspace permissions: %s" % restore_error
            ) from restore_error

        if timed_out:
            return None

        return done

    def run(self, tree, targets, timeout=None):
        timeout = timeout or config.SANDBOX_TIMEOUT
        script = (
            'python -m pytest --continue-on-collection-errors '
            '--junitxml=/tmp/junit.xml "$@"; '
            'status=$?; '
            'printf "\\n__AMONGUS_HOSTILE__\\n"; '
            'cat /tmp/hostile.txt 2>/dev/null || true; '
            'printf "\\n__AMONGUS_JUNIT__\\n"; '
            'cat /tmp/junit.xml 2>/dev/null || true; '
            'exit "$status"'
        )
        inner = ["sh", "-c", script, "sandbox",
                 *_pytest_limits(timeout), *targets]
        done = self._docker(str(tree), inner, timeout)
        if done is None:
            return {}

        output = done.stdout
        if "__AMONGUS_HOSTILE__" in output:
            hostile = output.split("__AMONGUS_HOSTILE__", 1)[1].split(
                "__AMONGUS_JUNIT__", 1
            )[0].strip()
            if hostile:
                (Path(tree) / "hostile.txt").write_text(hostile, encoding="utf-8")

        if "__AMONGUS_JUNIT__" not in output:
            return {}
        report = output.rsplit("__AMONGUS_JUNIT__", 1)[1].strip()
        if not report:
            return {}
        report_path = Path(tree) / ".junit.xml"
        report_path.write_text(report, encoding="utf-8")
        return parse_junit(report_path)

    def run_compiled(self, pack, tree, targets, only=None, repeat=1, timeout=None):
        """Run compiled-language judges in Docker and transfer results through stdout."""
        timeout = timeout or config.SANDBOX_TIMEOUT
        native_only = [n for n in (pack.translator.native(t) for t in only or []) if n] or None

        if pack.language in langs.NATIVE:
            judge = [
                "python", "-I", "/work/testkit/judge.py",
                *langs.native_args(
                    pack.editable, targets, native_only, repeat,
                    budget_ms=timeout * 1000,
                    jobs=config.SANDBOX_CPUS_COMPILED,
                    work="/tmp/build",
                    out="/tmp/results.json",
                ),
            ]
        else:
            judge = [
                "java", *langs.JAVA_OPTIONS,
                "-cp", "/opt/amongus/javakit",
                *langs.judge_args(
                    pack.editable, targets, native_only, repeat,
                    budget_ms=timeout * 1000,
                    out="/tmp/results.json",
                ),
            ]

        script = (
            '"$@"; status=$?; '
            'printf "\\n__AMONGUS_RESULTS__\\n"; '
            'cat /tmp/results.json 2>/dev/null || true; '
            'printf "\\n__AMONGUS_HOSTILE__\\n"; '
            'cat /tmp/hostile.txt 2>/dev/null || true; '
            'exit "$status"'
        )
        done = self._docker(
            str(tree),
            ["sh", "-c", script, "sandbox", *judge],
            timeout + 15,
            memory_mb=max(
                config.SANDBOX_MEMORY_MB_COMPILED,
                langs.memory_mb(pack.language),
            ),
            cpus=config.SANDBOX_CPUS_COMPILED,
        )
        if done is None:
            return {}, {}

        output = done.stdout
        if "__AMONGUS_HOSTILE__" in output:
            hostile = output.split("__AMONGUS_HOSTILE__", 1)[1].strip()
            if hostile:
                (Path(tree) / "hostile.txt").write_text(hostile, encoding="utf-8")

        if "__AMONGUS_RESULTS__" not in output:
            return {}, {}

        report = output.split("__AMONGUS_RESULTS__", 1)[1].split(
            "__AMONGUS_HOSTILE__", 1
        )[0].strip()
        if not report:
            return {}, {}

        out = Path(tree) / ".results.json"
        out.write_text(report, encoding="utf-8")
        return langs.read_results(out, pack.translator, repeat)

    def lint(self, tree):
        done = self._docker(str(tree), ["python", "-m", "pyflakes", "orbitmart"], 30)
        if done is None:
            return None
        return len([line for line in (done.stdout + done.stderr).splitlines() if line.strip()])

    @staticmethod
    def available(image=None):
        image = image or config.env("SANDBOX_IMAGE", "amongus-sandbox:latest")
        try:
            done = subprocess.run(["docker", "image", "inspect", image], capture_output=True, timeout=15)
            return done.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False


_TIMEOUT_PLUGIN = []


def _has_timeout_plugin():
    if not _TIMEOUT_PLUGIN:
        try:
            import importlib.util
            _TIMEOUT_PLUGIN.append(importlib.util.find_spec("pytest_timeout") is not None)
        except ImportError:
            _TIMEOUT_PLUGIN.append(False)
    return _TIMEOUT_PLUGIN[0]


def require_runner():
    """Called before a server opens its doors. AMONGUS_RUNNER=docker without the image would otherwise look healthy until scoring."""
    if config.env("RUNNER", "auto").lower() == "docker" and not DockerRunner.available():
        raise SandboxUnavailable(
            "AMONGUS_RUNNER=docker, but Docker has no image %s (or Docker is not running). Build it with "
            "'docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .', or load a saved copy with 'docker load -i amongus-sandbox.tar'."
            % config.env("SANDBOX_IMAGE", "amongus-sandbox:latest"))


def select_runner(mode=None):
    mode = (mode or config.env("RUNNER", "auto")).lower()
    if mode == "docker":
        return DockerRunner()
    if mode == "local":
        return LocalRunner()
    return DockerRunner() if DockerRunner.available() else LocalRunner()


def median_results(runs, known):
    """Majority vote per test across runs; a test that never ran counts as failed."""
    outcome = {}
    need = len(runs) // 2 + 1
    for test in known:
        outcome[test] = sum(1 for run in runs if run.get(test, False)) >= need
    return outcome


def make_scorer(pack, runner, runs=None):
    """Returns scorer(round_no, zip_bytes, only=None, language="python") -> result dict. Test ids in the result are canonical
    (Python) ids whatever the language, so scoring rules never need to know it."""
    runs = runs or int(config.env("RUNS", config.RUNS_PER_SUBMISSION))

    def compiled(lang_pack, round_no, zip_bytes, only):
        info = lang_pack.round(round_no)
        hidden = lang_pack.suite(round_no)
        with tempfile.TemporaryDirectory(prefix="amongus-score-") as temp:
            tree = Path(temp)
            build_tree(lang_pack, round_no, zip_bytes, tree)
            repeat = 1 if only is not None else runs
            median, raw = runner.run_compiled(lang_pack, tree, ["tests", "hidden"], only=only, repeat=repeat)
        known = list(only) if only is not None else list(hidden) + list(info["visible_ids"])
        outcome = {test: bool(median.get(test, False)) for test in known}
        lint = int(raw.get("lint", 0)) if raw and only is None else None
        flags = scan_compiled_submission(lang_pack.language, lang_pack.release_zip(round_no), zip_bytes, lang_pack.editable) \
            if zip_bytes else []
        visible = [test for test in known if test.startswith("tests/")]
        return {
            "passed": sorted(t for t, ok in outcome.items() if ok), "failed": sorted(t for t, ok in outcome.items() if not ok),
            "runs": repeat, "runner": runner.name, "language": lang_pack.language,
            "visible_green": bool(visible) and all(outcome[t] for t in visible),
            "lint": lint, "lint_clean": lint == 0, "flags": flags,
            "compile": (raw or {}).get("compile", [])[:12], "judge_seconds": (raw or {}).get("seconds"),
        }

    def scorer(round_no, zip_bytes, only=None, language=None):
        if language and language != pack.language:
            return compiled(pack.lang(language), round_no, zip_bytes, only)
        info = pack.round(round_no)
        hidden = pack.suite(round_no)
        with tempfile.TemporaryDirectory(prefix="amongus-score-") as temp:
            tree = Path(temp)
            build_tree(pack, round_no, zip_bytes, tree)
            known = list(only) if only is not None else list(hidden) + list(info["visible_ids"])
            collected, repeat = [], 1 if only is not None else runs
            while len(collected) < repeat:
                started = time.monotonic()
                _drop_report(tree)
                collected.append(runner.run(tree, pytest_targets(known)) if only is not None else run_suite(runner, tree, known))
                if time.monotonic() - started > config.SANDBOX_TIMEOUT:  # endless loops do not fail by luck, and other teams are waiting
                    repeat = len(collected)
            median = median_results(collected, known)
            lint = runner.lint(tree) if only is None else None
        flags = scan_submission(pack.release_zip(round_no), zip_bytes, pack.editable) if zip_bytes else []
        passed = sorted(test for test, ok in median.items() if ok)
        failed = sorted(test for test, ok in median.items() if not ok)
        visible = [test for test in known if test.startswith("tests/")]
        return {
            "passed": passed, "failed": failed, "runs": repeat, "runner": runner.name,
            "visible_green": bool(visible) and all(median[test] for test in visible),
            "lint": lint, "lint_clean": lint == 0, "flags": flags,
        }

    return scorer


def make_visible_runner(pack, runner):
    """Returns run(language, round_no, files) -> the same shape the in-browser runner gives ({exit, rows, seconds, summary}), for a
    language a browser cannot run by itself. Only the round's visible tests are in the tree; rows carry canonical ids."""

    def run(language, round_no, files):
        lang_pack = pack.lang(language)
        started = time.time()
        with tempfile.TemporaryDirectory(prefix="amongus-run-") as temp:
            tree = Path(temp)
            build_visible_tree(lang_pack, round_no, files, tree)
            _results, raw = runner.run_compiled(lang_pack, tree, ["tests"], repeat=1, timeout=config.RUN_CODE_TIMEOUT)
        if raw is None:
            return {"exit": 3, "rows": [], "seconds": round(time.time() - started, 2), "summary": "The tests did not finish in time.",
                    "timedOut": True}
        rows = []
        for row in raw.get("rows", []):
            canon = lang_pack.translator.canonical(row["id"])
            if canon:
                rows.append({**row, "id": canon})
        passed = sum(1 for row in rows if row.get("outcome") == "passed")
        failed = len(rows) - passed
        summary = "%d passed, %d failed in %.1f s" % (passed, failed, time.time() - started)
        return {"exit": 0 if failed == 0 else 1, "rows": rows, "seconds": round(time.time() - started, 2), "summary": summary,
                "compile": raw.get("compile", [])[:12]}

    return run


def dynamic_vet(pack, round_no, diff_text, runner, max_detectors=10):
    """Prove a wildcard applies to the clean release, still compiles and has an effect the tests can see.

    Detectors are the suite tests that pass on the release and fail with the patch; they decide the
    survival share, so a patch nobody can detect is refused (it would be free points).
    """
    info = pack.round(round_no)
    suite = list(info["hidden_suite"]) + list(info["visible_ids"])  # no cascade detector: those belong to the Cascades
    env = {key: value for key, value in os.environ.items() if key in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME")}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull})

    def git(args, cwd, stdin=None):
        return subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args], cwd=cwd, env=env,
                              input=stdin, capture_output=True)

    with tempfile.TemporaryDirectory(prefix="amongus-vet-") as temp:
        tree = Path(temp)
        build_tree(pack, round_no, None, tree)
        try:
            git(["init", "-q"], tree)
        except OSError:
            return {"ok": False, "reasons": ["git is not installed on the server"], "detectors": []}
        git(["add", "-A"], tree)
        git(["-c", "user.name=vet", "-c", "user.email=vet@example.invalid", "commit", "-q", "-m", "release"], tree)
        check = git(["apply", "--check", "-"], tree, stdin=diff_text.encode("utf-8"))
        if check.returncode != 0:
            return {"ok": False, "reasons": ["the patch does not apply to the clean release: " + check.stderr.decode("utf-8", "replace").strip()[:160]], "detectors": []}
        before = run_suite(runner, tree, suite)
        release = {name: (tree / name).read_bytes() for name in pack.editable}
        git(["apply", "-"], tree, stdin=diff_text.encode("utf-8"))
        for name in pack.editable:
            if (tree / name).read_bytes() == release[name]:
                continue  # round 1's release has a syntax error of its own, which is not the patch's doing
            try:
                compile((tree / name).read_text(encoding="utf-8"), name, "exec")
            except SyntaxError as error:
                return {"ok": False, "reasons": ["the patch breaks %s: %s" % (name, error.msg)], "detectors": []}
        _drop_report(tree)
        after = run_suite(runner, tree, suite)
    detectors = sorted(test for test, ok in before.items() if ok and not after.get(test, False))
    if not detectors:
        return {"ok": False, "reasons": ["no test can see the change, so it cannot be scored"], "detectors": []}
    if len(detectors) > max_detectors:
        return {"ok": False, "reasons": ["the change breaks %d tests; wildcards must be small and subtle" % len(detectors)], "detectors": detectors}
    return {"ok": True, "reasons": [], "detectors": detectors}


def make_lite_scorer(pack):
    """Hosted-demo scorer: it believes the verdict inside the zip and runs NO code.

    That is only safe because lite mode switches client uploads off and only the in-process demo bots can
    submit, so never combine it with open uploads.
    """
    import json

    def scorer(round_no, zip_bytes, only=None, language=None):
        archive = inspect_zip(zip_bytes)
        raw = read_member(archive, "result.json")
        verdict = json.loads(raw) if raw else {}
        info = pack.round(round_no)
        known = list(only) if only is not None else pack.suite(round_no) + list(info["visible_ids"])
        passed = set(verdict.get("passed", []))
        if verdict.get("visible", True):
            passed |= set(info["visible_ids"])
        return {"passed": sorted(p for p in passed if p in known), "failed": sorted(k for k in known if k not in passed), "runs": 1,
                "runner": "lite", "visible_green": all(v in passed for v in info["visible_ids"]), "lint": 0 if verdict.get("lint", True) else 2,
                "lint_clean": bool(verdict.get("lint", True))}

    return scorer
