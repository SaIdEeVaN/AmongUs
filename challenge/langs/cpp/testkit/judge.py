"""Compiles a team's Orbit Mart and runs the tests, the way pytest does for the Python version. Part of the test kit: not yours to edit.

Each module compiles on its own, so a module that does not compile only takes down the modules that include it (as a Python module
that will not import does). The tests compile together, then link with the modules that compiled and the test runner, and every test
runs in its own child process with a time limit. The result is JSON: one row per test, the compiler's errors and a warning count.

    python3 judge.py --root DIR --modules orbitmart/accounts.hpp,orbitmart/accounts.cpp,... --tests tests,hidden --out FILE
                     [--only id,id] [--repeat 3] [--timeout-ms 3000] [--budget-ms 30000] [--kit DIR] [--jobs 3]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LANGS = {
    ".cpp": {"compiler": "g++", "flags": ["-std=c++20"], "runner": "testkit/runner.cpp", "header": ".hpp", "check": "testkit/check.hpp"},
    ".c": {"compiler": "gcc", "flags": ["-std=gnu11", "-Werror=implicit-function-declaration"], "runner": "testkit/runner.c", "header": ".h",
           "check": "testkit/check.h"},
}
INCLUDE = re.compile(r'^\s*#\s*include\s*"orbitmart/(\w+)\.(?:hpp|h)"', re.M)
DIAGNOSTIC = re.compile(r"^(?P<file>[^:\n]+):(?P<line>\d+):(?:(?P<col>\d+):)?\s*(?:fatal )?(?P<kind>error|warning):\s*(?P<message>.*)$", re.M)
COMPILE_SECONDS = 60


def tidy(message):
    """Compiler messages without the template noise students cannot act on."""
    message = re.sub(r"std::__cxx11::basic_string<char(?:, std::char_traits<char>, std::allocator<char> ?)?>", "std::string", message)
    message = message.replace("std::__cxx11::", "std::")
    while True:
        shorter = re.sub(r" \[with [^\[\]]*\]", "", message)
        if shorter == message:
            break
        message = shorter
    return message if len(message) <= 300 else message[:297] + "..."


def env():
    keep = ("PATH", "LANG", "LC_ALL", "TMPDIR")
    clean = {key: value for key, value in os.environ.items() if key in keep}
    clean["LC_ALL"] = "C"
    return clean


class Judge:
    def __init__(self, root, kit, work, lang, jobs):
        self.root, self.kit, self.work, self.lang, self.jobs = root, kit, work, lang, jobs
        self.errors = []
        self.lint = 0
        self.flags = [*lang["flags"], "-O0", "-g0", "-pipe", "-fdiagnostics-color=never", "-fno-diagnostics-show-caret",
                      "-I", str(root)]
        if kit != root:
            self.flags += ["-I", str(kit)]

    def relative(self, path):
        try:
            return str(Path(path).resolve().relative_to(self.root.resolve())).replace("\\", "/")
        except ValueError:
            try:
                return str(Path(path).resolve().relative_to(self.kit.resolve())).replace("\\", "/")
            except ValueError:
                return str(path)

    def compile(self, source, obj, warnings):
        command = [self.lang["compiler"], *self.flags, "-Wall" if warnings else "-w", "-c", str(source), "-o", str(obj)]
        try:
            done = subprocess.run(command, capture_output=True, text=True, env=env(), timeout=COMPILE_SECONDS, cwd=self.work)
        except subprocess.TimeoutExpired:
            return False, [{"file": self.relative(source), "line": 1, "message": "the compiler took too long"}], 0
        errors, count = [], 0
        for match in DIAGNOSTIC.finditer(done.stderr):
            if match.group("kind") == "error":
                errors.append({"file": self.relative(match.group("file")), "line": int(match.group("line")),
                               "message": tidy(match.group("message").strip())})
            else:
                count += 1
        if done.returncode != 0 and not errors:
            tail = done.stderr.strip().splitlines()[-1:] or ["does not compile"]
            errors.append({"file": self.relative(source), "line": 1, "message": tail[0][:300]})
        return done.returncode == 0, errors, count

    def link(self, objects, binary):
        base = [self.lang["compiler"], "-no-pie", *map(str, objects), "-o", str(binary), "-lm"]
        done = subprocess.run(base, capture_output=True, text=True, env=env(), timeout=COMPILE_SECONDS, cwd=self.work)
        if done.returncode == 0:
            return True
        # A function that is declared but never defined, or defined twice: report it, then link anyway so only the tests
        # that call it fail (a call to a missing function crashes that one test).
        for line in done.stderr.splitlines():
            found = re.search(r"(undefined reference to|multiple definition of) [`'](.+?)'", line)
            if found:
                message = tidy("%s %s" % (found.group(1), found.group(2)))
                if not any(error["message"] == message for error in self.errors):
                    self.errors.append({"file": "", "line": 0, "message": message})
        loose = base[:2] + ["-Wl,--unresolved-symbols=ignore-all", "-Wl,--allow-multiple-definition"] + base[2:]
        done = subprocess.run(loose, capture_output=True, text=True, env=env(), timeout=COMPILE_SECONDS, cwd=self.work)
        if done.returncode != 0:
            self.errors.append({"file": "", "line": 0, "message": "the program does not link: " + (done.stderr.strip()[-300:] or "?")})
            return False
        return True


def includes(path):
    try:
        return set(INCLUDE.findall(path.read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return set()


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--kit")
    parser.add_argument("--modules", required=True)
    parser.add_argument("--tests", default="tests")
    parser.add_argument("--only", default="")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--timeout-ms", type=int, default=3000)
    parser.add_argument("--budget-ms", type=int, default=60000)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--out", required=True)
    parser.add_argument("--work", help="where to build (must allow running programs; the sandbox mounts /tmp noexec)")
    args = parser.parse_args(argv)
    started = time.time()
    deadline = started + args.budget_ms / 1000.0
    root = Path(args.root).resolve()
    kit = Path(args.kit).resolve() if args.kit else root
    module_paths = [m for m in args.modules.split(",") if m]
    ext = ".c" if any(m.endswith(".c") for m in module_paths) else ".cpp"
    lang = LANGS[ext]
    if args.work:
        Path(args.work).mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="orbitmart-judge-", dir=args.work or None))
    judge = Judge(root, kit, work, lang, args.jobs)
    only = [item for item in args.only.split(",") if item]
    try:
        # ------------------------------------------------------------------ what there is
        units = [m for m in module_paths if m.endswith(ext)]
        names = {Path(m).stem: m for m in units}
        deps = {}
        for name, unit in names.items():
            header = root / unit[: -len(ext)]
            deps[name] = (includes(root / unit) | includes(Path(str(header) + lang["header"]))) - {name}
        test_files = []
        for target in [t for t in args.tests.split(",") if t]:
            folder = root / target
            if folder.is_file():
                test_files.append(folder)
            elif folder.is_dir():
                test_files += sorted(p for p in folder.iterdir() if re.fullmatch(r"test_\w*" + re.escape(ext), p.name))
        key = lambda path: judge.relative(path)[: -len(ext)]  # noqa: E731
        if only:
            wanted = {item.split("::")[0] for item in only}
            test_files = [p for p in test_files if key(p) in wanted]

        # ------------------------------------------------------------------ compile everything at once
        def unity_source(files, label):
            lines = ['#include "%s"' % lang["check"]]
            lines += ['#include "orbitmart/%s%s"' % (name, lang["header"]) for name in names
                      if (root / ("orbitmart/%s%s" % (name, lang["header"]))).exists()]
            for index, path in enumerate(files):
                rel = judge.relative(path)
                if ext == ".cpp":
                    lines += ["namespace unity_%d {" % index, '#include "%s"' % rel, "}"]
                else:
                    lines += ['#include "%s"' % rel]
            source = work / ("%s%s" % (label, ext))
            source.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return source

        status = {}
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            module_jobs = {}
            for name, unit in names.items():
                if (root / unit).exists():
                    module_jobs[name] = pool.submit(judge.compile, root / unit, work / ("module_%s.o" % name), True)
            runner_job = pool.submit(judge.compile, kit / lang["runner"], work / "runner.o", False)
            all_tests_job = pool.submit(judge.compile, unity_source(test_files, "all_tests"), work / "all_tests.o", False) \
                if test_files and ext == ".cpp" else None
            for name, unit in names.items():
                if name not in module_jobs:
                    judge.errors.append({"file": unit, "line": 1, "message": "the file is missing"})
                    status[name] = False
                    judge.lint += 1
                    continue
                ok, errors, warnings = module_jobs[name].result()
                status[name] = ok
                judge.errors += errors
                judge.lint += warnings + (0 if ok else 1)
            runner_ok, runner_errors, _ = runner_job.result()
            if not runner_ok:
                raise SystemExit("the test runner does not compile: %s" % runner_errors[:2])
            all_tests = all_tests_job.result() if all_tests_job else None

        # a module that compiles but includes one that does not cannot be used either
        broken = {name for name, ok in status.items() if not ok}
        changed = True
        while changed:
            changed = False
            for name in names:
                if name not in broken and deps.get(name, set()) & broken:
                    broken.add(name)
                    changed = True

        def first_module_error(needed):
            for error in judge.errors:
                stem = Path(error["file"]).stem
                if error["file"].startswith("orbitmart/") and stem in needed:
                    return "%s: %s" % (error["file"], error["message"]), "%s:%s" % (error["file"], error["line"])
            return None, ""

        rows = []
        runnable = []
        for path in test_files:
            needed = set()
            todo = list(includes(path))
            while todo:
                name = todo.pop()
                if name in needed:
                    continue
                needed.add(name)
                todo += list(deps.get(name, ()))
            missing = sorted(needed & broken)
            if missing:
                why, where = first_module_error(set(missing))
                rows.append({"id": key(path), "outcome": "collect-error", "ms": 0, "where": where,
                             "message": why or "%s does not compile, so this test cannot run" % ", ".join(
                                 names[m].split("/")[-1] for m in missing)})
            else:
                runnable.append(path)

        test_objects = []
        if runnable:
            together_ok = False
            if ext == ".cpp" and all_tests and all_tests[0] and len(runnable) == len(test_files):
                together_ok = True
                test_objects = [work / "all_tests.o"]
            elif ext == ".cpp" and len(runnable) < len(test_files):
                ok, _errors, _ = judge.compile(unity_source(runnable, "some_tests"), work / "some_tests.o", False)
                if ok:
                    together_ok = True
                    test_objects = [work / "some_tests.o"]
            if not together_ok:
                # one at a time, so a test file that no longer fits the team's code is the only one that cannot run
                with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
                    jobs = [(path, pool.submit(judge.compile, path, work / ("test_%d.o" % index), False))
                            for index, path in enumerate(runnable)]
                    for path, job in jobs:
                        ok, errors, _ = job.result()
                        if ok:
                            test_objects.append(work / ("test_%d.o" % jobs.index((path, job))))
                        else:
                            first = errors[0] if errors else {"file": judge.relative(path), "line": 1, "message": "does not compile"}
                            rows.append({"id": key(path), "outcome": "collect-error", "ms": 0,
                                         "where": "%s:%s" % (first["file"], first["line"]),
                                         "message": "%s: %s" % (first["file"], first["message"])})

        votes = {}
        if test_objects:
            objects = [work / "runner.o", *test_objects, *[work / ("module_%s.o" % name) for name in names if name not in broken]]
            binary = work / "orbitmart_tests"
            if judge.link(objects, binary):
                results = work / "results.jsonl"
                left_ms = int(max(1.0, deadline - time.time()) * 1000)
                command = [str(binary), "--out", str(results), "--repeat", str(max(1, args.repeat)), "--timeout-ms",
                           str(args.timeout_ms), "--budget-ms", str(left_ms), "--broken", ",".join(sorted(broken)) or ","]
                if only:
                    command += ["--only", ",".join(only)]
                try:
                    subprocess.run(command, cwd=work, env=env(), capture_output=True, timeout=left_ms / 1000.0 + 10)
                except subprocess.TimeoutExpired:
                    pass
                seen = set()
                if results.exists():
                    for line in results.read_text(encoding="utf-8", errors="replace").splitlines():
                        try:
                            row = json.loads(line)
                        except ValueError:
                            continue
                        votes[row["id"]] = votes.get(row["id"], 0) + (1 if row["outcome"] == "passed" else 0)
                        if row.pop("round", 0) == 0 and row["id"] not in seen:
                            seen.add(row["id"])
                            rows.append(row)

        out = {"rows": rows, "votes": votes, "runs": max(1, args.repeat), "modules": {names[n]: n not in broken for n in names},
               "compile": judge.errors[:40], "lint": judge.lint, "seconds": round(time.time() - started, 2)}
        Path(args.out).write_text(json.dumps(out), encoding="utf-8")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
