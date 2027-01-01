"""Build the sample content pack: releases, patches, reverts, solutions, hidden tests, manifest.

    python -m challenge.build            # writes ./pack
    python -m challenge.build --out DIR

Everything is derived from the clean Orbit Mart app plus the mutation catalogue, and every
mutation is proven against the test pools while it is built.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from .catalogue.cascade import CASCADES
from .catalogue.clues import CLUE_TEMPLATES
from .catalogue.model import MODULE_FILES, apply_edits
from .catalogue.herring import HERRINGS
from .catalogue.organic import ORGANIC
from .catalogue.sabotage import SABOTAGE
from .runner import PYTEST_INI, failed_ids, lint_warnings, run_tests

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
POOL = ROOT / "pool"
DEFAULT_OUT = REPO / "pack"

ROUNDS = {
    1: "System Boot",
    2: "Hidden Sabotage",
    3: "Suspicion Rising",
    4: "Critical Breakdown",
    5: "Final Showdown",
}
EDITABLE = [MODULE_FILES[name] for name in ("accounts", "inventory", "shipping", "billing", "reports")]
FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)


class BuildError(Exception):
    pass


class Problems:
    """Collects every catalogue problem so one build run shows them all."""

    def __init__(self):
        self.items = []

    def add(self, message):
        self.items.append(message)

    def raise_if_any(self):
        if self.items:
            raise BuildError("%d catalogue problem(s):\n  - %s" % (len(self.items), "\n  - ".join(self.items)))


# ----------------------------------------------------------------------------- file helpers
def read_dir(path, pattern="*.py"):
    return {item.name: item.read_text(encoding="utf-8") for item in sorted(Path(path).glob(pattern))}


def write_tree(root, files):
    for relative, text in files.items():
        target = Path(root) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)


def make_zip(files):
    """Deterministic zip: sorted names, fixed timestamps, LF text."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for path in sorted(files):
            info = zipfile.ZipInfo(path, date_time=FIXED_ZIP_TIME)
            info.create_system = 3
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[path].encode("utf-8"))
    return buffer.getvalue()
def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_env():
    env = {key: value for key, value in os.environ.items() if key in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME")}
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    return env


def git(args, cwd):
    result = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", *args],
        cwd=cwd, env=git_env(), capture_output=True,
    )
    if result.returncode != 0:
        raise BuildError("git %s failed: %s" % (" ".join(args), result.stderr.decode("utf-8", "replace")))
    return result.stdout


def git_diff_pair(base_files, target_files):
    """(forward, revert) as `git diff --full-index` between two trees.

    Built inside a throwaway repo that holds the exact release bytes, so the `index <blob>..<blob>`
    lines match the blobs `ship start` commits on every team laptop. That is what lets
    `git apply --3way` merge into a copy the team has already edited.
    """
    changed = {path: text for path, text in target_files.items() if text != base_files.get(path)}
    if not changed:
        raise BuildError("the two trees are identical")
    with tempfile.TemporaryDirectory(prefix="amongus-patch-") as temp:
        repo = Path(temp)
        write_tree(repo, base_files)
        git(["init", "-q"], repo)
        git(["add", "-A"], repo)
        git(["-c", "user.name=build", "-c", "user.email=build@example.invalid", "commit", "-q", "-m", "base"], repo)
        write_tree(repo, changed)
        git(["add", "-A"], repo)
        git(["-c", "user.name=build", "-c", "user.email=build@example.invalid", "commit", "-q", "-m", "changed"], repo)
        # both directions as ordinary a/ b/ diffs between the two commits (git diff -R would swap the prefixes)
        forward = git(["diff", "--full-index", "--no-color", "--no-ext-diff", "HEAD~1", "HEAD"], repo)
        revert = git(["diff", "--full-index", "--no-color", "--no-ext-diff", "HEAD", "HEAD~1"], repo)
    return forward, revert


def git_patches(base_files, edits):
    return git_diff_pair(base_files, apply_edits(base_files, edits))


def patch_stats(patch_bytes):
    text = patch_bytes.decode("utf-8")
    files = [line[6:] for line in text.splitlines() if line.startswith("+++ b/")]
    changed = [line for line in text.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")]
    return files, len(changed)


# ----------------------------------------------------------------------------- assembling
def release_readme(round_no):
    return (
        "# Orbit Mart, release R%d: %s\n\n"
        "Fix the bugs. Only `orbitmart/*.py` counts for scoring; do not edit anything else.\n\n"
        "- `ship test`   run the visible tests (they are a hint, not the score)\n"
        "- `ship submit` send your folder early; `ship watch` also submits for you at the buzzer\n"
        "- Hidden tests score you at the buzzer. If a module will not import, nothing in it can pass.\n"
        "- Other teams may be sabotaging your code during the round. Read the diffs before you trust them.\n"
    ) % (round_no, ROUNDS[round_no])


def organic_for(round_no):
    return [m for m in ORGANIC if m.round == round_no]


def sabotage_for(round_no):
    return [m for m in SABOTAGE if m.round == round_no]


def cascade_for(round_no):
    return [c for c in CASCADES if c.round == round_no]


def prove_cascade(cascade, base, base_results, base_lint, run_variant, where, problems):
    """Each half alone changes no test result and adds no lint finding; both together turn the detector red."""
    for module, half in zip(cascade.modules, cascade.halves):
        results, lint = run_variant(apply_edits(base, half), "cascade")
        changed = sorted(node for node in set(base_results) | set(results) if base_results.get(node) != results.get(node))
        if changed:
            problems.add("%s: the %s half alone changes test results on %s: %s" % (cascade.id, module, where, changed[:3]))
        if lint > base_lint:
            problems.add("%s: the %s half alone adds a lint finding or warning on %s" % (cascade.id, module, where))
    results, lint = run_variant(apply_edits(base, cascade.edits), "cascade")
    for node in cascade.detect:
        if not base_results.get(node):
            problems.add("%s: detector %s does not pass on %s" % (cascade.id, node, where))
        if results.get(node):
            problems.add("%s: detector %s still passes with both halves on %s" % (cascade.id, node, where))
    if lint > base_lint:
        problems.add("%s adds a lint finding or warning on %s" % (cascade.id, where))
    return results


def prove_cascades(cascades, module_files, same_round, tripped, clean, clean_results, clean_lint, run_variant, problems):
    """Every cascade on the clean app, against everything else in the catalogue. `tripped` is what each other mutation turns red."""
    for cascade in cascades:
        if len(set(cascade.modules)) != 2 or len(cascade.halves) != 2:
            raise BuildError("%s needs two halves in two different modules" % cascade.id)
        for module, half in zip(cascade.modules, cascade.halves):
            if {edit.file for edit in half} != {module_files[module]}:
                raise BuildError("%s: the %s half must edit %s and nothing else" % (cascade.id, module, module_files[module]))
        combined = prove_cascade(cascade, clean, clean_results, clean_lint, run_variant, "the clean app", problems)
        broke = failed_ids(clean_results, combined)
        for other in same_round[cascade.round]:
            if broke.intersection(other.detect):
                problems.add("%s also breaks the detector of %s" % (cascade.id, other.id))
        # no other mutation, in any round, may trip the detector (a module that cannot import masks everything, by design)
        for other_id, failed in sorted(tripped.items()):
            if failed.intersection(cascade.detect):
                problems.add("%s trips the detector of cascade %s" % (other_id, cascade.id))


def write_cascade(cascade, release_files, editable, round_dir, clean, clean_results, visible_ids, run_variant):
    """Write the one diff of both halves (and its revert) into the round's patches, and return its manifest entry."""
    forward, revert = git_patches(release_files, cascade.edits)
    files, lines = patch_stats(forward)
    if lines > 15:
        raise BuildError("%s changes %d lines; the vet limit is 15" % (cascade.id, lines))
    if len(files) != 2 or any(f not in editable for f in files):
        raise BuildError("%s must be one diff of two editable files, got %s" % (cascade.id, files))
    (round_dir / (cascade.id + ".diff")).write_bytes(forward)
    (round_dir / (cascade.id + ".revert.diff")).write_bytes(revert)
    failed = failed_ids(clean_results, run_variant(apply_edits(clean, cascade.edits), "cascade")[0])
    shipped_failing = sorted(n for n in failed if n in visible_ids)
    return {
        "id": cascade.id, "modules": list(cascade.modules), "module": " + ".join(cascade.modules), "tier": "major",
        "pattern": "cascade", "title": "Cascade in %s: %s" % (" + ".join(cascade.modules), cascade.title),
        "detect": list(cascade.detect), "files": files, "lines": lines,
        "patch": "patches/R%d/%s.diff" % (cascade.round, cascade.id),
        "revert": "patches/R%d/%s.revert.diff" % (cascade.round, cascade.id),
        "sha256": sha256(forward), "visible": bool(shipped_failing), "visible_failing": shipped_failing,
    }


def shipped_visible(round_no, base, extra):
    names = list(base)
    for mutation in organic_for(round_no) + sabotage_for(round_no):
        for name in mutation.vis:
            if name not in extra:
                raise BuildError("%s: unknown visible extra %s" % (mutation.id, name))
            if name not in names:
                names.append(name)
    return ["tests/" + name for name in sorted(names)] + ["tests/conftest.py"]


def module_of(text):
    """The orbitmart module a visible test file mostly exercises (None for the import smoke test).

    Counts the outermost module in each assert line, e.g. `reports` in `assert reports.x(billing.y())`.
    """
    counts = {name: 0 for name in ("accounts", "inventory", "shipping", "billing", "reports")}
    for line in text.splitlines():
        if line.strip().startswith(("assert", "with pytest.raises")):
            match = re.search(r"\b(accounts|inventory|shipping|billing|reports)\.", line)
            if match:
                counts[match.group(1)] += 1
    best = max(counts, key=counts.get)
    if counts[best]:
        return best
    mentions = re.findall(r"\b(accounts|inventory|shipping|billing|reports)\.", text)
    return mentions[-1] if mentions else None  # no assert named a module: the last one called


def build(out=DEFAULT_OUT, verbose=True):
    out = Path(out)
    say = print if verbose else (lambda *a, **k: None)

    clean = {path: (REPO / "challenge" / path).read_text(encoding="utf-8") for path in
             ["orbitmart/__init__.py"] + EDITABLE}
    conftest = (POOL / "conftest.py").read_text(encoding="utf-8")
    visible_base = read_dir(POOL / "visible")
    visible_extra = read_dir(POOL / "visible_extra")
    hidden = read_dir(POOL / "hidden")
    # Cascade detectors sit apart: they are scored in their round, but hidden_suite (which the finale tie-break counts) leaves them out
    hidden.update(read_dir(POOL / "cascade"))

    # one scratch tree with every pool file, so any variant can be run and compared
    all_tests = {"tests/conftest.py": conftest, "hidden/conftest.py": conftest, "pytest.ini": PYTEST_INI}
    all_tests.update({"tests/" + n: t for n, t in visible_base.items()})
    all_tests.update({"tests/" + n: t for n, t in visible_extra.items()})
    all_tests.update({"hidden/" + n: t for n, t in hidden.items()})

    workdir = Path(tempfile.mkdtemp(prefix="amongus-build-"))
    try:
        def run_variant(module_files, label):
            """Run every pool test against `module_files` (orbitmart/*.py); returns ({node: passed}, lint)."""
            tree = workdir / label
            if tree.exists():
                shutil.rmtree(tree)
            write_tree(tree, {**all_tests, **module_files})
            return run_tests(tree), lint_warnings(tree)

        say("[1/5] clean app against every test ...")
        clean_results, clean_lint = run_variant(clean, "clean")
        failing = sorted(node for node, passed in clean_results.items() if not passed)
        if failing:
            raise BuildError("the clean app fails its own tests: %s" % failing[:5])
        if clean_lint:
            raise BuildError("the clean app has %d pyflakes findings" % clean_lint)
        say("      %d tests, all green, lint clean" % len(clean_results))
        regression = sorted(node for node in clean_results if node.startswith("hidden/test_regression.py::"))

        problems = Problems()
        say("[2/5] organic bugs (each alone on the clean app) ...")
        organic_info = {}
        for mutation in ORGANIC:
            variant = apply_edits(clean, mutation.edits)
            results, lint = run_variant(variant, "organic")
            failed = failed_ids(clean_results, results)
            for node in mutation.detect:
                if node not in clean_results:
                    problems.add("%s: detector %s does not exist" % (mutation.id, node))
                if node not in failed:
                    problems.add("%s: detector %s still passes with the bug" % (mutation.id, node))
            for name in mutation.vis:
                if not any(node.startswith("tests/" + name + "::") for node in failed):
                    problems.add("%s: visible hint %s does not fail with the bug" % (mutation.id, name))
            if mutation.category != "syntax":
                for other in organic_for(mutation.round):
                    if other.id != mutation.id and failed.intersection(other.detect):
                        problems.add("%s accidentally breaks the detector of %s" % (mutation.id, other.id))
            organic_info[mutation.id] = {"failed": failed, "lint": lint}
        say("      %d bugs verified" % len(ORGANIC))

        say("[3/5] sabotage patches (each alone on the clean app) ...")
        sabotage_info = {}
        for mutation in SABOTAGE:
            variant = apply_edits(clean, mutation.edits)
            results, lint = run_variant(variant, "sabotage")
            failed = failed_ids(clean_results, results)
            for node in mutation.detect:
                if node not in clean_results:
                    problems.add("%s: detector %s does not exist" % (mutation.id, node))
                if node not in failed:
                    problems.add("%s: detector %s still passes with the sabotage" % (mutation.id, node))
            for name in mutation.vis:
                if not any(node.startswith("tests/" + name + "::") for node in failed):
                    problems.add("%s: visible hint %s does not fail with the sabotage" % (mutation.id, name))
            if lint > clean_lint:
                problems.add("%s adds a pyflakes finding; sabotage must stay lint-clean" % mutation.id)
            for other in sabotage_for(mutation.round):
                if other.id != mutation.id and failed.intersection(other.detect):
                    problems.add("%s accidentally breaks the detector of %s" % (mutation.id, other.id))
            sabotage_info[mutation.id] = {"failed": failed}
        say("      %d patches verified" % len(SABOTAGE))

        say("      checking organic bugs and sabotage patches do not mask each other ...")
        for sabotage in SABOTAGE:
            for bug in organic_for(sabotage.round):
                if bug.category == "syntax":
                    continue  # a module that cannot import masks everything downstream, by design
                if organic_info[bug.id]["failed"].intersection(sabotage.detect):
                    problems.add("organic %s also breaks the detector of sabotage %s" % (bug.id, sabotage.id))
                if sabotage_info[sabotage.id]["failed"].intersection(bug.detect):
                    problems.add("sabotage %s also breaks the detector of organic %s" % (sabotage.id, bug.id))

        problems.raise_if_any()
        say("      red herrings must change no test result ...")
        for herring in HERRINGS:
            results, lint = run_variant(apply_edits(clean, herring["edits"]), "herring")
            broke = sorted(failed_ids(clean_results, results))
            if broke:
                problems.add("red herring %s changes test results: %s" % (herring["id"], broke[:3]))
            if lint > clean_lint:
                problems.add("red herring %s adds a pyflakes finding" % herring["id"])
        problems.raise_if_any()
        say("      each half of a cascade must change nothing, both together must fail ...")
        tripped = {m.id: organic_info[m.id]["failed"] for m in ORGANIC if m.category != "syntax"}
        tripped.update({m.id: sabotage_info[m.id]["failed"] for m in SABOTAGE})
        for herring in HERRINGS:
            tripped[herring["id"]] = failed_ids(clean_results, run_variant(apply_edits(clean, herring["edits"]), "herring")[0])
        same_round = {n: organic_for(n) + sabotage_for(n) for n in ROUNDS}
        prove_cascades(CASCADES, MODULE_FILES, same_round, tripped, clean, clean_results, clean_lint, run_variant, problems)
        problems.raise_if_any()
        say("      %d cascades verified" % len(CASCADES))
        say("[4/5] releases, patches, solutions ...")
        if out.exists():  # the other languages' packs live in out/langs and are rebuilt by challenge.build_lang
            for item in out.iterdir():
                if item.name != "langs":
                    shutil.rmtree(item) if item.is_dir() else item.unlink()
        (out / "releases").mkdir(parents=True)
        (out / "ghosts").mkdir(parents=True)
        manifest = {"pack": "orbit-mart-sample", "version": 1, "editable_files": EDITABLE, "rounds": {}}

        for round_no, title in ROUNDS.items():
            organics, sabotages = organic_for(round_no), sabotage_for(round_no)
            if not 5 <= len(organics) <= 8 or len(sabotages) != 8:
                raise BuildError("round %d needs 5-8 organic bugs and 8 sabotage patches" % round_no)
            tiers = [m.tier for m in sabotages]
            if round_no == 1 and set(tiers) != {"minor"}:
                raise BuildError("round 1 must be all minor")
            if round_no >= 3 and tiers.count("critical") != 1:
                raise BuildError("round %d needs exactly one critical patch" % round_no)

            claimed = {}
            cascades = cascade_for(round_no)
            for mutation in organics + sabotages + cascades:
                for node in mutation.detect:
                    if node in claimed:
                        raise BuildError("round %d: %s and %s share detector %s" % (round_no, claimed[node], mutation.id, node))
                    claimed[node] = mutation.id

            buggy = apply_edits(clean, [e for m in organics for e in m.edits])

            # release-level proof: with every bug present every organic detector is red, and fixing
            # exactly one bug turns exactly its own detectors green (syntax bugs mask by design)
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
            if cascades:  # the same proof again on the release the teams actually hold, bugs and all
                buggy_results, buggy_lint = run_variant(buggy, "release-cascade-base")
                for cascade in cascades:
                    prove_cascade(cascade, buggy, buggy_results, buggy_lint, run_variant, "release R%d" % round_no, problems)
            shipped = shipped_visible(round_no, visible_base, visible_extra)
            release_files = dict(buggy)
            release_files["pytest.ini"] = PYTEST_INI
            release_files["README.md"] = release_readme(round_no)
            for path in shipped:
                name = path.split("/", 1)[1]
                release_files[path] = conftest if name == "conftest.py" else (visible_base.get(name) or visible_extra[name])

            archive = make_zip(release_files)
            (out / "releases" / ("R%d.zip" % round_no)).write_bytes(archive)
            # Ghost teams receive the same organic-bug release, but never sabotage drops.
            (out / "ghosts" / ("R%d.zip" % round_no)).write_bytes(archive)

            # visible set and what is red at the start, measured on the real release tree
            tree = workdir / ("release%d" % round_no)
            if tree.exists():
                shutil.rmtree(tree)
            write_tree(tree, {**release_files, "hidden/conftest.py": conftest,
                              **{"hidden/" + n: t for n, t in hidden.items()}})
            start_results = run_tests(tree)
            start_lint = lint_warnings(tree)
            shipped_files = {path for path in shipped}
            visible_ids = sorted(node for node in clean_results
                                 if node.startswith("tests/") and node.split("::")[0] in shipped_files)
            visible_red = sorted(node for node in visible_ids if not start_results.get(node, False))

            suite = sorted({node for m in organics + sabotages for node in m.detect} | set(regression))
            round_dir = out / "patches" / ("R%d" % round_no)
            solution_dir = out / "solutions" / ("R%d" % round_no)
            round_dir.mkdir(parents=True)
            solution_dir.mkdir(parents=True)
            visible_dir = out / "visible" / ("R%d" % round_no)
            write_tree(visible_dir, {path: release_files[path] for path in shipped})

            organic_entries, sabotage_entries = [], []
            for mutation in organics:
                others = [e for o in organics if o is not mutation for e in o.edits]
                forward, _unused = git_diff_pair(buggy, apply_edits(clean, others))
                (solution_dir / (mutation.id + ".fix.diff")).write_bytes(forward)
                failed = organic_info[mutation.id]["failed"]
                shipped_failing = sorted(n for n in failed if n in visible_ids)
                organic_entries.append({
                    "id": mutation.id, "module": mutation.module, "severity": mutation.severity,
                    "category": mutation.category, "title": mutation.title, "detect": list(mutation.detect),
                    "visible": bool(shipped_failing), "visible_failing": shipped_failing,
                    "fix": "solutions/R%d/%s.fix.diff" % (round_no, mutation.id),
                })
            for mutation in sabotages:
                forward, revert = git_patches(release_files, mutation.edits)
                files, lines = patch_stats(forward)
                if lines > 15:
                    raise BuildError("%s changes %d lines; the vet limit is 15" % (mutation.id, lines))
                if any(f not in EDITABLE for f in files):
                    raise BuildError("%s touches a file outside the editable list" % mutation.id)
                (round_dir / (mutation.id + ".diff")).write_bytes(forward)
                (round_dir / (mutation.id + ".revert.diff")).write_bytes(revert)
                failed = sabotage_info[mutation.id]["failed"]
                shipped_failing = sorted(n for n in failed if n in visible_ids)
                sabotage_entries.append({
                    "id": mutation.id, "module": mutation.module, "tier": mutation.tier, "pattern": mutation.pattern,
                    "title": mutation.title, "detect": list(mutation.detect), "files": files, "lines": lines,
                    "clue_templates": dict(CLUE_TEMPLATES[mutation.pattern]),
                    "patch": "patches/R%d/%s.diff" % (round_no, mutation.id),
                    "revert": "patches/R%d/%s.revert.diff" % (round_no, mutation.id),
                    "sha256": sha256(forward), "visible": bool(shipped_failing), "visible_failing": shipped_failing,
                })

            herring_entries = []
            for herring in HERRINGS:
                forward, revert = git_patches(release_files, herring["edits"])
                files, lines = patch_stats(forward)
                (round_dir / (herring["id"] + ".diff")).write_bytes(forward)
                (round_dir / (herring["id"] + ".revert.diff")).write_bytes(revert)
                herring_entries.append({
                    "id": herring["id"], "module": herring["module"], "title": herring["title"], "files": files,
                    "lines": lines, "patch": "patches/R%d/%s.diff" % (round_no, herring["id"]),
                    "revert": "patches/R%d/%s.revert.diff" % (round_no, herring["id"]), "sha256": sha256(forward),
                })

            cascade_entries = [write_cascade(c, release_files, EDITABLE, round_dir, clean, clean_results, visible_ids, run_variant) for c in cascades]

            manifest["rounds"][str(round_no)] = {
                "round": round_no, "title": title, "release": "R%d" % round_no,
                "zip": "releases/R%d.zip" % round_no, "zip_sha256": sha256(archive), "bytes": len(archive),
                "ghost_zip": "ghosts/R%d.zip" % round_no, "ghost_sha256": sha256(archive),
                "visible_dir": "visible/R%d" % round_no, "visible_tests": len(visible_ids), "visible_ids": visible_ids,
                "visible_red_at_start": visible_red, "lint_baseline": start_lint,
                "hidden_suite": suite, "regression": regression,
                "organic": organic_entries, "sabotage": sabotage_entries, "herring": herring_entries,
            }
            if cascade_entries:  # its own key: hidden_suite and the sabotage menu stay the same in every language
                manifest["rounds"][str(round_no)]["cascade"] = cascade_entries
            say("      R%d %-18s %2d visible tests (%d red at start) | %2d hidden | %d bugs | %d patches" % (
                round_no, title, len(visible_ids), len(visible_red), len(suite), len(organics), len(sabotages)))

        problems.raise_if_any()
        say("[5/5] hidden pool, pristine sources, manifest ...")
        write_tree(out / "hidden", {"conftest.py": conftest, **hidden})
        write_tree(out / "clean", {"orbitmart/" + path.split("/", 1)[1]: clean[path] for path in ["orbitmart/__init__.py"] + EDITABLE})
        manifest["allowlist"] = {
            "R%s:%s" % (key, entry["id"]): entry["sha256"]
            for key, info in manifest["rounds"].items() for entry in info["sabotage"] + info["herring"] + info.get("cascade", [])
        }
        manifest["module_map"] = {
            "tests/" + name: module_of(text) for name, text in {**visible_base, **visible_extra}.items()
        }
        (out / "clue_templates.json").write_text(json.dumps(CLUE_TEMPLATES, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        offline = out / "offline"
        offline.mkdir(parents=True, exist_ok=True)
        (offline / "requirements.txt").write_text(
            "fastapi>=0.115\nuvicorn>=0.30\nwebsockets>=12\npytest>=8\npytest-timeout\npyflakes\nhttpx\nsetuptools>=68\nwheel\n",
            encoding="utf-8", newline="\n")
        (offline / "WHEEL_LIST.md").write_text(
            "# Offline Python wheel list\n\n"
            "Prepare this wheelhouse on an internet-connected machine using the same OS, architecture and Python 3.12 version as the event laptops.\n\n"
            "Packages: `fastapi`, `uvicorn`, `websockets`, `pytest`, `pytest-timeout`, `pyflakes`, `httpx`, `setuptools`, and `wheel`, plus their transitive dependencies.\n\n"
            "PowerShell: `py -3.12 -m pip download -r pack/offline/requirements.txt -d wheels`\n\n"
            "Install offline: `py -3.12 -m pip install --no-index --find-links wheels -r pack/offline/requirements.txt`\n\n"
            "This file is the package checklist; the wheel binaries must be downloaded for the target laptop platform before the venue is disconnected.\n",
            encoding="utf-8", newline="\n")
        workshop_readme = (
            "# Orbit Mart workshop archive\n\n"
            "This archive contains the five student-facing releases and visible tests only. It intentionally excludes hidden tests, sabotage diffs, reverts and solutions.\n"
        )
        (out / "WORKSHOP_README.md").write_text(workshop_readme, encoding="utf-8", newline="\n")
        workshop_path = out / "workshop.zip"
        workshop_files = {"WORKSHOP_README.md": workshop_readme.encode("utf-8")}
        for folder in ("releases", "visible"):
            for item in sorted((out / folder).rglob("*")):
                if item.is_file():
                    workshop_files[item.relative_to(out).as_posix()] = item.read_bytes()
        with zipfile.ZipFile(workshop_path, "w", zipfile.ZIP_STORED) as workshop:
            for path in sorted(workshop_files):
                info = zipfile.ZipInfo(path, date_time=FIXED_ZIP_TIME)
                info.create_system = 3
                info.compress_type = zipfile.ZIP_STORED
                info.external_attr = 0o644 << 16
                workshop.writestr(info, workshop_files[path])
        manifest["support_files"] = {
            "clue_templates": "clue_templates.json",
            "offline_wheel_list": "offline/WHEEL_LIST.md",
            "offline_requirements": "offline/requirements.txt",
            "workshop_archive": "workshop.zip",
        }
        manifest["support_sha256"] = {
            key: sha256((out / relative).read_bytes())
            for key, relative in manifest["support_files"].items()
        }
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        say("pack written to %s" % out)
        return manifest
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the Orbit Mart sample content pack")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    arguments = parser.parse_args(argv)
    try:
        build(arguments.out)
    except BuildError as error:
        print("BUILD FAILED: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
