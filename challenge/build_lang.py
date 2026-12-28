"""Build the content pack for another language (Java, C++, C) next to the Python one:

    python -m challenge.build_lang java            # writes ./pack/langs/java
    python -m challenge.build_lang cpp             # writes ./pack/langs/cpp
    python -m challenge.build_lang c               # writes ./pack/langs/c
    python -m challenge.build_lang java --out DIR

The Python catalogue says WHAT each bug and sabotage is (id, round, module, tier, detectors, visible hints); the language's own
catalogue says how it is written there. Every mutation is proven against the language's own tests exactly as challenge.build proves
the Python ones (Cascades included), and the test names must match the Python pool one for one, so detectors and scores mean the same in every language.
"""
import argparse
import dataclasses
import json
import shutil
import sys
import tempfile
from importlib import import_module
from pathlib import Path

from amongus import langs as runtime

from .build import (FIXED_ZIP_TIME, POOL, REPO, ROUNDS, BuildError, Problems, git_diff_pair, git_patches, make_zip, module_of,
                    patch_stats, prove_cascade, prove_cascades, read_dir, sha256, write_cascade, write_tree)
from .catalogue.cascade import CASCADES
from .catalogue.herring import HERRINGS
from .catalogue.model import MODULES, Edit, apply_edits
from .catalogue.organic import ORGANIC
from .catalogue.sabotage import SABOTAGE
from .runner import PYTEST_INI, failed_ids, run_tests

ROOT = Path(__file__).resolve().parent
assert FIXED_ZIP_TIME  # the language packs use the same deterministic zips


def camel(name):
    """test_low_stock_report.py -> TestLowStockReport"""
    stem = name[:-3] if name.endswith(".py") else name
    return "".join(part[:1].upper() + part[1:] for part in stem.split("_"))


class Java:
    name = "java"
    folder = ROOT / "langs" / "java"
    ext = ".java"
    kit = ("testkit/Check.java", "testkit/Judge.java")

    def __init__(self):
        self.catalogue = import_module("challenge.langs.java.catalogue")
        self.module_files = dict(self.catalogue.MODULE_FILES)
        self.editable = [self.module_files[m] for m in MODULES]
        self._kit_classes = None

    def test_file(self, folder, python_name):
        return "%s/%s%s" % (folder, camel(python_name), self.ext)

    def kit_classes(self):
        if self._kit_classes is None:
            self._kit_classes = runtime.compiled_kit(self.folder)
        return self._kit_classes

    def run(self, tree, translator, targets=("tests", "hidden")):
        results, raw = runtime.run_java_local(tree, self.editable, list(targets), translator, self.kit_classes(), timeout=120)
        if raw is None:
            raise BuildError("the Java judge produced no results in %s" % tree)
        return results, int(raw.get("lint", 0))

    def readme(self, round_no):
        return (
            "# Orbit Mart (Java), release R%d: %s\n\n"
            "Fix the bugs. Only `orbitmart/*.java` counts for scoring; do not edit anything else.\n\n"
            "- Run the visible tests (they are a hint, not the score):\n\n"
            "      javac -d out testkit/*.java\n"
            "      java -cp out testkit.Judge --root . --modules %s --tests tests\n\n"
            "- Hidden tests score you at the buzzer. If a class does not compile, the tests that need it cannot pass.\n"
            "- Other teams may be sabotaging your code during the round. Read the diffs before you trust them.\n"
        ) % (round_no, ROUNDS[round_no], ",".join(self.editable))


class Cpp:
    name = "cpp"
    folder = ROOT / "langs" / "cpp"
    ext = ".cpp"
    kit = ("testkit/calendar.hpp", "testkit/check.hpp", "testkit/runner.cpp", "testkit/judge.py")

    def __init__(self):
        self.catalogue = import_module("challenge.langs.cpp.catalogue")
        self.module_files = dict(self.catalogue.MODULE_FILES)
        # a header and its source per module; every bug and patch is in a .cpp, the headers only declare
        self.editable = [path for m in MODULES for path in (self.module_files[m][:-4] + ".hpp", self.module_files[m])]

    def test_file(self, folder, python_name):
        return "%s/%s%s" % (folder, python_name[:-3], self.ext)

    def run(self, tree, translator, targets=("tests", "hidden")):
        results, raw = runtime.run_native_local(tree, self.editable, list(targets), translator, self.folder, timeout=120)
        if raw is None:
            raise BuildError("the %s judge produced no results in %s" % (self.name, tree))
        return results, int(raw.get("lint", 0))

    def readme(self, round_no):
        return (
            "# Orbit Mart (C++), release R%d: %s\n\n"
            "Fix the bugs. Only `orbitmart/*.hpp` and `orbitmart/*.cpp` count for scoring; do not edit anything else.\n\n"
            "- Run the visible tests (they are a hint, not the score). You need g++ (C++20) and Python 3:\n\n"
            "      python3 testkit/judge.py --root . --modules %s --tests tests --out results.json\n\n"
            "- Hidden tests score you at the buzzer. If a file does not compile, the tests that need it cannot run.\n"
            "- Other teams may be sabotaging your code during the round. Read the diffs before you trust them.\n"
        ) % (round_no, ROUNDS[round_no], ",".join(self.editable))


class C(Cpp):
    name = "c"
    folder = ROOT / "langs" / "c"
    ext = ".c"
    kit = ("testkit/calendar.h", "testkit/support.h", "testkit/check.h", "testkit/runner.c", "testkit/judge.py")

    def __init__(self):
        self.catalogue = import_module("challenge.langs.c.catalogue")
        self.module_files = dict(self.catalogue.MODULE_FILES)
        self.editable = [path for m in MODULES for path in (self.module_files[m][:-2] + ".h", self.module_files[m])]

    def readme(self, round_no):
        return (
            "# Orbit Mart (C), release R%d: %s\n\n"
            "Fix the bugs. Only `orbitmart/*.h` and `orbitmart/*.c` count for scoring; do not edit anything else.\n\n"
            "- Run the visible tests (they are a hint, not the score). You need gcc and Python 3:\n\n"
            "      python3 testkit/judge.py --root . --modules %s --tests tests --out results.json\n\n"
            "- There are no exceptions in C: a function that refuses its input calls orbit_fail(\"why\") and returns a value that\n"
            "  means \"failed\" (see each header). Strings that functions return live in orbit_text() buffers.\n"
            "- Hidden tests score you at the buzzer. If a file does not compile, the tests that need it cannot run.\n"
            "- Other teams may be sabotaging your code during the round. Read the diffs before you trust them.\n"
        ) % (round_no, ROUNDS[round_no], ",".join(self.editable))


LANGS = {"java": Java, "cpp": Cpp, "c": C}


def build(lang_name, out=None, verbose=True):
    say = print if verbose else (lambda *a, **k: None)
    lang = LANGS[lang_name]()
    out = Path(out or REPO / "pack" / "langs" / lang.name)

    # ------------------------------------------------------------------ the two pools, side by side
    py_visible, py_extra, py_hidden = read_dir(POOL / "visible"), read_dir(POOL / "visible_extra"), read_dir(POOL / "hidden")
    py_cascade = read_dir(POOL / "cascade")  # hidden tests too, but not part of any round's hidden_suite
    test_files = {}  # native key (no extension) -> canonical python path
    native_text = {}
    for folder, names, source in (("tests", py_visible, "visible"), ("tests", py_extra, "visible_extra"), ("hidden", py_hidden, "hidden"),
                                  ("hidden", py_cascade, "cascade")):
        for name in names:
            native = lang.test_file(folder, name)
            path = lang.folder / "pool" / source / native.split("/", 1)[1]
            if not path.exists():
                raise BuildError("%s has no %s for %s/%s" % (lang.name, path.relative_to(REPO), folder, name))
            test_files[native[: -len(lang.ext)]] = "%s/%s" % (folder, name)
            native_text[native] = path.read_text(encoding="utf-8")
    translator = runtime.Translator(test_files)
    kit = {path: (lang.folder / path).read_text(encoding="utf-8") for path in lang.kit}
    clean = {path: (lang.folder / path).read_text(encoding="utf-8") for path in lang.editable}

    def edits_for(mutation_id):
        try:
            raw = lang.catalogue.EDITS[mutation_id]
        except KeyError:
            raise BuildError("%s has no edit for %s" % (lang.name, mutation_id))
        return tuple(Edit(lang.module_files[module], old, new) for module, old, new in raw)

    def translate(mutation):
        return dataclasses.replace(mutation, edits=edits_for(mutation.id), title=lang.catalogue.TITLES.get(mutation.id, mutation.title))

    organic = [translate(m) for m in ORGANIC]
    sabotage = [translate(m) for m in SABOTAGE]
    herrings = [{**h, "edits": edits_for(h["id"])} for h in HERRINGS]

    def translate_cascade(cascade):
        edits = edits_for(cascade.id)
        halves = tuple(tuple(e for e in edits if e.file == lang.module_files[module]) for module in cascade.modules)
        if sum(map(len, halves)) != len(edits) or not all(halves):
            raise BuildError("%s: %s must edit %s and %s, each of them" % (lang.name, cascade.id, *cascade.modules))
        return dataclasses.replace(cascade, halves=halves, title=lang.catalogue.TITLES.get(cascade.id, cascade.title))

    cascades = [translate_cascade(c) for c in CASCADES]
    organic_for = lambda n: [m for m in organic if m.round == n]  # noqa: E731
    sabotage_for = lambda n: [m for m in sabotage if m.round == n]  # noqa: E731

    workdir = Path(tempfile.mkdtemp(prefix="amongus-build-%s-" % lang.name))
    all_tests = dict(native_text)
    try:
        def run_variant(module_files, label, extra=None):
            tree = workdir / label
            if tree.exists():
                shutil.rmtree(tree)
            write_tree(tree, {**all_tests, **module_files, **(extra or {})})
            return lang.run(tree, translator)

        say("[1/5] python reference ids ...")
        reference_tree = workdir / "python"
        python_clean = {p: (REPO / "challenge" / p).read_text(encoding="utf-8") for p in
                        ["orbitmart/__init__.py"] + ["orbitmart/%s.py" % m for m in MODULES]}
        conftest = (POOL / "conftest.py").read_text(encoding="utf-8")
        write_tree(reference_tree, {**python_clean, "pytest.ini": PYTEST_INI, "tests/conftest.py": conftest, "hidden/conftest.py": conftest,
                                    **{"tests/" + n: t for n, t in {**py_visible, **py_extra}.items()},
                                    **{"hidden/" + n: t for n, t in {**py_hidden, **py_cascade}.items()}})
        python_ids = set(run_tests(reference_tree))

        say("[2/5] clean %s app against every test ..." % lang.name)
        clean_results, clean_lint = run_variant(clean, "clean")
        failing = sorted(node for node, ok in clean_results.items() if not ok)
        if failing:
            raise BuildError("the clean %s app fails its own tests: %s" % (lang.name, failing[:5]))
        if clean_lint:
            raise BuildError("the clean %s app has %d compiler warnings" % (lang.name, clean_lint))
        missing, extra = sorted(python_ids - set(clean_results)), sorted(set(clean_results) - python_ids)
        if missing or extra:
            raise BuildError("the %s tests do not match the Python tests: missing %s, extra %s" % (lang.name, missing[:6], extra[:6]))
        say("      %d tests, the same names as Python, all green, no warnings" % len(clean_results))
        regression = sorted(node for node in clean_results if node.startswith("hidden/test_regression.py::"))

        problems = Problems()
        say("[3/5] every bug, patch and herring alone on the clean app ...")
        info = {}
        for mutation in organic + sabotage:
            results, lint = run_variant(apply_edits(clean, mutation.edits), "mutation")
            failed = failed_ids(clean_results, results)
            for node in mutation.detect:
                if node not in failed:
                    problems.add("%s: detector %s still passes" % (mutation.id, node))
            for name in mutation.vis:
                if not any(node.startswith("tests/" + name + "::") for node in failed):
                    problems.add("%s: visible hint %s does not fail" % (mutation.id, name))
            if mutation.kind == "sabotage" and lint > clean_lint:
                problems.add("%s adds a compiler warning or error; sabotage must compile cleanly" % mutation.id)
            same_round = organic_for(mutation.round) if mutation.kind == "organic" else sabotage_for(mutation.round)
            if mutation.category != "syntax":
                for other in same_round:
                    if other.id != mutation.id and failed.intersection(other.detect):
                        problems.add("%s accidentally breaks the detector of %s" % (mutation.id, other.id))
            info[mutation.id] = failed
        for patch in sabotage:
            for bug in organic_for(patch.round):
                if bug.category == "syntax":
                    continue
                if info[bug.id].intersection(patch.detect):
                    problems.add("organic %s also breaks the detector of sabotage %s" % (bug.id, patch.id))
                if info[patch.id].intersection(bug.detect):
                    problems.add("sabotage %s also breaks the detector of organic %s" % (patch.id, bug.id))
        herring_failed = {}
        for herring in herrings:
            results, lint = run_variant(apply_edits(clean, herring["edits"]), "herring")
            broke = sorted(failed_ids(clean_results, results))
            herring_failed[herring["id"]] = set(broke)
            if broke or lint > clean_lint:
                problems.add("red herring %s changes something: %s (lint %d)" % (herring["id"], broke[:3], lint))
        tripped = {m.id: info[m.id] for m in organic + sabotage if m.category != "syntax"}
        same_round = {n: organic_for(n) + sabotage_for(n) for n in ROUNDS}
        prove_cascades(cascades, lang.module_files, same_round, {**tripped, **herring_failed}, clean, clean_results, clean_lint, run_variant, problems)
        problems.raise_if_any()
        say("      %d cascades verified" % len(cascades))
        say("      %d bugs, %d patches, %d herrings verified" % (len(organic), len(sabotage), len(herrings)))

        say("[4/5] releases, patches, solutions ...")
        if out.exists():
            shutil.rmtree(out)
        (out / "releases").mkdir(parents=True)
        manifest = {"pack": "orbit-mart-sample", "version": 1, "language": lang.name, "editable_files": lang.editable,
                    "modules": {m: lang.module_files[m] for m in MODULES}, "test_files": test_files, "kit": list(lang.kit),
                    "rounds": {}}
        for round_no, title in ROUNDS.items():
            organics, sabotages = organic_for(round_no), sabotage_for(round_no)
            linked = [c for c in cascades if c.round == round_no]
            claimed = {node: m.id for m in organics + sabotages for node in m.detect}
            buggy = apply_edits(clean, [e for m in organics for e in m.edits])
            syntax_bugs = [m for m in organics if m.category == "syntax"]
            other_bugs = [m for m in organics if m.category != "syntax"]
            release_failed = failed_ids(clean_results, run_variant(buggy, "release-all")[0])
            for bug in organics:
                for node in bug.detect:
                    if node not in release_failed:
                        problems.add("R%d: %s detector %s passes in the release" % (round_no, bug.id, node))
            for bug in other_bugs:
                edits = [e for o in other_bugs if o is not bug for e in o.edits]
                failed = failed_ids(clean_results, run_variant(apply_edits(clean, edits), "release-fix-one")[0])
                if failed.intersection(bug.detect):
                    problems.add("R%d: fixing %s alone does not turn its detectors green" % (round_no, bug.id))
                for other in other_bugs:
                    if other is not bug and not set(other.detect) <= failed:
                        problems.add("R%d: fixing %s also fixes %s" % (round_no, bug.id, other.id))
            for bug in syntax_bugs:
                edits = [e for o in organics if o is not bug for e in o.edits]
                failed = failed_ids(clean_results, run_variant(apply_edits(clean, edits), "release-fix-syntax")[0])
                if failed.intersection(bug.detect):
                    problems.add("R%d: fixing the syntax bug %s does not turn its detector green" % (round_no, bug.id))

            if linked:  # the same proof again on the release the teams actually hold, bugs and all
                buggy_results, buggy_lint = run_variant(buggy, "release-cascade-base")
                for cascade in linked:
                    prove_cascade(cascade, buggy, buggy_results, buggy_lint, run_variant, "release R%d" % round_no, problems)

            shipped_canon = sorted({"tests/" + n for n in py_visible} | {"tests/" + name for m in organics + sabotages for name in m.vis})
            shipped = [translator.native(path) + lang.ext for path in shipped_canon]
            release_files = dict(buggy)
            release_files.update(kit)
            release_files["README.md"] = lang.readme(round_no)
            for path in shipped:
                release_files[path] = native_text[path]
            archive = make_zip(release_files)
            (out / "releases" / ("R%d.zip" % round_no)).write_bytes(archive)

            start_results, start_lint = run_variant(buggy, "release-start")
            visible_ids = sorted(node for node in clean_results if node.startswith("tests/") and node.split("::")[0] in shipped_canon)
            visible_red = sorted(node for node in visible_ids if not start_results.get(node, False))
            suite = sorted(set(claimed) | set(regression))
            round_dir, solution_dir = out / "patches" / ("R%d" % round_no), out / "solutions" / ("R%d" % round_no)
            round_dir.mkdir(parents=True)
            solution_dir.mkdir(parents=True)
            write_tree(out / "visible" / ("R%d" % round_no), {path: release_files[path] for path in shipped})

            organic_entries, sabotage_entries, herring_entries = [], [], []
            for mutation in organics:
                others = [e for o in organics if o is not mutation for e in o.edits]
                forward, _unused = git_diff_pair(buggy, apply_edits(clean, others))
                (solution_dir / (mutation.id + ".fix.diff")).write_bytes(forward)
                shipped_failing = sorted(n for n in info[mutation.id] if n in visible_ids)
                organic_entries.append({
                    "id": mutation.id, "module": mutation.module, "severity": mutation.severity, "category": mutation.category,
                    "title": mutation.title, "detect": list(mutation.detect), "visible": bool(shipped_failing),
                    "visible_failing": shipped_failing, "fix": "solutions/R%d/%s.fix.diff" % (round_no, mutation.id),
                })
            for mutation in sabotages:
                forward, revert = git_patches(release_files, mutation.edits)
                files, lines = patch_stats(forward)
                if lines > 15:
                    raise BuildError("%s changes %d lines; the vet limit is 15" % (mutation.id, lines))
                if any(f not in lang.editable for f in files):
                    raise BuildError("%s touches a file outside the editable list" % mutation.id)
                (round_dir / (mutation.id + ".diff")).write_bytes(forward)
                (round_dir / (mutation.id + ".revert.diff")).write_bytes(revert)
                shipped_failing = sorted(n for n in info[mutation.id] if n in visible_ids)
                sabotage_entries.append({
                    "id": mutation.id, "module": mutation.module, "tier": mutation.tier, "pattern": mutation.pattern,
                    "title": mutation.title, "detect": list(mutation.detect), "files": files, "lines": lines,
                    "patch": "patches/R%d/%s.diff" % (round_no, mutation.id), "revert": "patches/R%d/%s.revert.diff" % (round_no, mutation.id),
                    "sha256": sha256(forward), "visible": bool(shipped_failing), "visible_failing": shipped_failing,
                })
            for herring in herrings:
                forward, revert = git_patches(release_files, herring["edits"])
                files, lines = patch_stats(forward)
                (round_dir / (herring["id"] + ".diff")).write_bytes(forward)
                (round_dir / (herring["id"] + ".revert.diff")).write_bytes(revert)
                herring_entries.append({
                    "id": herring["id"], "module": herring["module"], "title": herring["title"], "files": files, "lines": lines,
                    "patch": "patches/R%d/%s.diff" % (round_no, herring["id"]), "revert": "patches/R%d/%s.revert.diff" % (round_no, herring["id"]),
                    "sha256": sha256(forward),
                })
            cascade_entries = [write_cascade(c, release_files, lang.editable, round_dir, clean, clean_results, visible_ids, run_variant) for c in linked]
            manifest["rounds"][str(round_no)] = {
                "round": round_no, "title": title, "release": "R%d" % round_no, "zip": "releases/R%d.zip" % round_no,
                "zip_sha256": sha256(archive), "bytes": len(archive), "visible_dir": "visible/R%d" % round_no,
                "visible_tests": len(visible_ids), "visible_ids": visible_ids, "visible_red_at_start": visible_red,
                "lint_baseline": start_lint, "hidden_suite": suite, "regression": regression,
                "organic": organic_entries, "sabotage": sabotage_entries, "herring": herring_entries,
            }
            if cascade_entries:
                manifest["rounds"][str(round_no)]["cascade"] = cascade_entries
            say("      R%d %-18s %2d visible tests (%d red at start) | %2d hidden | %d bugs | %d patches" % (
                round_no, title, len(visible_ids), len(visible_red), len(suite), len(organics), len(sabotages)))
        problems.raise_if_any()

        say("[5/5] hidden pool, kit, manifest ...")
        write_tree(out / "hidden", {path.split("/", 1)[1]: text for path, text in native_text.items() if path.startswith("hidden/")})
        write_tree(out / "kit", kit)
        manifest["allowlist"] = {"R%s:%s" % (key, entry["id"]): entry["sha256"]
                                 for key, round_info in manifest["rounds"].items() for entry in round_info["sabotage"] + round_info["herring"] + round_info.get("cascade", [])}
        manifest["module_map"] = {"tests/" + name: module_of(text) for name, text in {**py_visible, **py_extra}.items()}
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        say("pack written to %s" % out)
        return manifest
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build Orbit Mart for another language")
    parser.add_argument("language", choices=sorted(LANGS))
    parser.add_argument("--out")
    arguments = parser.parse_args(argv)
    try:
        build(arguments.language, arguments.out)
    except (BuildError, runtime.ToolMissing) as error:
        print("BUILD FAILED: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
