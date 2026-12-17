"""The languages a team can fix Orbit Mart in, and how a compiled language's tests are run.

Python is the reference: its pack sits at the root of the content pack and its test ids are the CANONICAL ids that bugs, sabotage
detectors, scores and the visible-test list all use. Every other language is a full pack of its own in `langs/<name>/` with the same
rounds, the same bug and patch ids and the same tests by name, and its manifest says which of its test files stands for which
canonical file. A language's results are translated to canonical ids here, so nothing downstream needs to know the language.

C++ and C run through testkit/judge.py in their pack: it compiles each module on its own with g++, so a module that does not
compile takes down only the modules that include it, links the tests that can still run, and runs each test in its own child
process with a time limit.

Java runs through a small judge (testkit/Judge.java in its pack): it compiles the modules one by one in dependency order, so a
module that does not compile only takes down the modules that use it (exactly as a Python module that will not import does), then
runs each test in its own thread with a time limit and writes JSON.
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

LANGUAGES = {
    "python": {"label": "Python", "editor": "python", "compiled": False},
    "java": {"label": "Java", "editor": "java", "compiled": True, "memory_mb": 640},
    "cpp": {"label": "C++", "editor": "cpp", "compiled": True, "memory_mb": 1024},
    "c": {"label": "C", "editor": "c", "compiled": True, "memory_mb": 640},
}
NATIVE = ("cpp", "c")  # built by testkit/judge.py with gcc or g++
DEFAULT = "python"

JAVA_OPTIONS = ["-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Xss2m", "-Xmx256m", "-Djava.awt.headless=true"]
TEST_TIMEOUT_MS = 3000


def label(language):
    return LANGUAGES.get(language, {}).get("label", language)


def memory_mb(language, default=640):
    return LANGUAGES.get(language, {}).get("memory_mb", default)


def is_compiled(language):
    return LANGUAGES.get(language, {}).get("compiled", False)


def clean_env():
    keep = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG", "LC_ALL", "JAVA_HOME")
    env = {key: value for key, value in os.environ.items() if key in keep}
    env["HOME"] = tempfile.gettempdir()
    return env


class ToolMissing(RuntimeError):
    pass


def _tool(name):
    home = os.environ.get("JAVA_HOME")
    if home and (Path(home) / "bin" / name).exists():
        return str(Path(home) / "bin" / name)
    found = shutil.which(name)
    if not found:
        raise ToolMissing("%s is not installed on this machine: install a JDK (17 or newer) to run Java submissions" % name)
    return found


def compiled_kit(kit_dir, cache_root=None):
    """Compile the Java test kit (Check and Judge) once per content; returns the class directory."""
    sources = sorted(Path(kit_dir).glob("testkit/*.java"))
    if not sources:
        raise FileNotFoundError("no testkit/*.java in %s" % kit_dir)
    digest = hashlib.sha256(b"".join(path.read_bytes() for path in sources)).hexdigest()[:16]
    target = Path(cache_root or tempfile.gettempdir()) / ("amongus-javakit-" + digest)
    if (target / "testkit" / "Judge.class").exists():
        return target
    temp = Path(tempfile.mkdtemp(prefix="amongus-javakit-", dir=target.parent))
    done = subprocess.run([_tool("javac"), "--release", "17", "-nowarn", "-d", str(temp), *map(str, sources)],
                          capture_output=True, text=True, env=clean_env(), timeout=120)
    if done.returncode != 0:
        shutil.rmtree(temp, ignore_errors=True)
        raise RuntimeError("the Java test kit does not compile: " + done.stderr[-400:])
    try:
        temp.rename(target)
    except OSError:  # another process won the race; theirs is the same bytes
        shutil.rmtree(temp, ignore_errors=True)
    return target


def judge_args(modules, targets, only=None, repeat=1, out="/work/.results.json", root="/work", budget_ms=None):
    args = ["testkit.Judge", "--root", root, "--modules", ",".join(modules), "--tests", ",".join(targets),
            "--repeat", str(repeat), "--timeout-ms", str(TEST_TIMEOUT_MS), "--out", out]
    if budget_ms:
        args += ["--budget-ms", str(int(budget_ms))]
    if only:
        args += ["--only", ",".join(only)]
    return args


class Translator:
    """Maps a language's test ids to canonical (Python) ids and back. test_files: {'tests/TestSmoke': 'tests/test_smoke.py'}."""

    def __init__(self, test_files):
        self.to_canon = dict(test_files)
        self.from_canon = {canon: native for native, canon in test_files.items()}

    def canonical(self, native_id):
        native_file, _, name = native_id.partition("::")
        canon_file = self.to_canon.get(native_file)
        if canon_file is None:
            return None
        if not name:
            return canon_file
        if "__" in name:
            base, _, param = name.partition("__")
            name = "%s[%s]" % (base, param)
        return canon_file + "::" + name

    def native(self, canon_id):
        canon_file, _, name = canon_id.partition("::")
        native_file = self.from_canon.get(canon_file)
        if native_file is None:
            return None
        if not name:
            return native_file
        if "[" in name and name.endswith("]"):
            base, _, param = name[:-1].partition("[")
            name = "%s__%s" % (base, param)
        return native_file + "::" + name

    def native_targets(self, canon_targets):
        """'tests' and 'hidden' stay folders; a canonical test id becomes the language's own id."""
        return [t if "::" not in t and not t.endswith(".py") else (self.native(t) or t) for t in canon_targets]


def read_results(path, translator, runs=1):
    """The judge's JSON -> ({canonical id: passed}, raw). A test that ran in a majority of runs passes."""
    path = Path(path)
    if not path.exists():
        return {}, None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}, None
    need = max(1, raw.get("runs", runs)) // 2 + 1
    results = {}
    for native, passes in (raw.get("votes") or {}).items():
        canon = translator.canonical(native)
        if canon:
            results[canon] = passes >= need
    return results, raw


def run_java_local(tree, modules, targets, translator, kit_classes, only=None, repeat=1, timeout=60):
    """Run the judge on this machine (development, the pack builder, and the local runner). Not a security boundary."""
    tree = Path(tree)
    out = tree / ".results.json"
    if out.exists():
        out.unlink()
    native_only = [translator.native(t) for t in only] if only else None
    command = [_tool("java"), *JAVA_OPTIONS, "-cp", str(kit_classes),
               *judge_args(modules, targets, [n for n in (native_only or []) if n], repeat, out=str(out), root=str(tree),
                           budget_ms=timeout * 1000)]
    # the judge stops starting tests when its budget is used up and then writes what it has; the hard limit is a backstop
    kwargs = {"cwd": tree, "env": clean_env(), "capture_output": True, "timeout": timeout + 15}
    if os.name == "posix":
        def limits():
            import resource
            os.setsid()
            resource.setrlimit(resource.RLIMIT_CPU, (timeout + 30, timeout + 30))
            resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))
        kwargs["preexec_fn"] = limits
    try:
        subprocess.run(command, **kwargs)
    except subprocess.TimeoutExpired:
        pass
    return read_results(out, translator, repeat)


def native_args(modules, targets, only=None, repeat=1, out="/work/.results.json", root="/work", kit=None, budget_ms=None, jobs=2,
                work=None):
    """Arguments for testkit/judge.py (C and C++)."""
    args = ["--root", root, "--modules", ",".join(modules), "--tests", ",".join(targets), "--repeat", str(repeat),
            "--timeout-ms", str(TEST_TIMEOUT_MS), "--out", out, "--jobs", str(jobs)]
    if kit:
        args += ["--kit", kit]
    if work:
        args += ["--work", work]
    if budget_ms:
        args += ["--budget-ms", str(int(budget_ms))]
    if only:
        args += ["--only", ",".join(only)]
    return args


def run_native_local(tree, modules, targets, translator, kit_dir, only=None, repeat=1, timeout=60, jobs=3):
    """Run testkit/judge.py on this machine for C or C++ (development, the pack builder, the local runner). Not a security boundary."""
    import sys
    tree, kit_dir = Path(tree), Path(kit_dir)
    for tool in ("g++", "gcc"):
        if not shutil.which(tool):
            raise ToolMissing("%s is not installed on this machine: install a C/C++ compiler (g++) to run C++ submissions" % tool)
    out = tree / ".results.json"
    if out.exists():
        out.unlink()
    native_only = [n for n in ((translator.native(t) for t in only) if only else []) if n]
    command = [sys.executable, "-I", str(kit_dir / "testkit" / "judge.py"),
               *native_args(modules, targets, native_only, repeat, out=str(out), root=str(tree), kit=str(kit_dir),
                            budget_ms=timeout * 1000, jobs=jobs)]
    kwargs = {"cwd": tree, "env": clean_env(), "capture_output": True, "timeout": timeout + 30}
    if os.name == "posix":
        def limits():
            import resource
            os.setsid()
            resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024, 64 * 1024 * 1024))
        kwargs["preexec_fn"] = limits
    try:
        subprocess.run(command, **kwargs)
    except subprocess.TimeoutExpired:
        pass
    return read_results(out, translator, repeat)


def run_local(language, tree, modules, targets, translator, kit_dir, only=None, repeat=1, timeout=60):
    """A compiled language's judge on this machine."""
    if language in NATIVE:
        return run_native_local(tree, modules, targets, translator, kit_dir, only=only, repeat=repeat, timeout=timeout)
    return run_java_local(tree, modules, targets, translator, compiled_kit(kit_dir), only=only, repeat=repeat, timeout=timeout)
