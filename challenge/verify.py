"""Prove the pack works the way a team laptop will use it.

    python -m challenge.verify [--rounds 1,2] [--copies 10] [--seed 7] [--quick]

For every round:
  1. extract the release and commit it unchanged (what `ship start` does);
  2. every sabotage patch applies to the clean release and its revert restores the exact bytes;
  3. fix every organic bug with the solution patches, then for every sabotage: apply it, the hidden
     detector turns red, revert it, the suite is green again;
  4. apply all eight patches, in random order, to N randomly edited copies (comments, new helpers,
     docstring tweaks, a few organic fixes); none may conflict and every file must still compile.
"""
import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from .build import DEFAULT_OUT, EDITABLE, git_env, write_tree
from .runner import lint_warnings, run_tests

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", re.MULTILINE)


class VerifyError(Exception):
    pass


def run_git(args, cwd, stdin=None):
    return subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", *args],
        cwd=cwd, env=git_env(), input=stdin, capture_output=True,
    )


def start_repo(zip_path, repo):
    """What `ship start` does: unzip, git init, commit the release byte for byte."""
    repo = Path(repo)
    repo.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(repo)
    run_git(["init", "-q"], repo)
    run_git(["add", "-A"], repo)
    done = run_git(["-c", "user.name=ship", "-c", "user.email=ship@example.invalid", "commit", "-q", "-m", "release"], repo)
    if done.returncode != 0:
        raise VerifyError("could not commit the release: %s" % done.stderr.decode())


def snapshot(repo):
    return {name: (Path(repo) / name).read_bytes() for name in EDITABLE}


def _load_ship():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ship_cli", Path(__file__).resolve().parents[1] / "ship" / "ship.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SHIP = _load_ship()


def safe_apply(repo, patch):
    """Apply a patch with the very function `ship watch` uses. Returns (ok, detail)."""
    status, detail = SHIP.apply_patch(Path(repo), patch.decode("utf-8"), EDITABLE)
    return status == "applied", ("%s: %s" % (status, detail) if status != "applied" else "")


def hunk_ranges(patch_text):
    """Old-file line ranges touched by a patch, widened by the usual three lines of context."""
    ranges = []
    for match in HUNK.finditer(patch_text):
        start = int(match.group(1))
        length = int(match.group(2) or 1)
        ranges.append((start - 4, start + length + 3))
    return ranges


def harmless_edit(repo, rng, avoid):
    """One edit a busy team might make that should not touch any line a sabotage patch cares about."""
    for _ in range(30):
        name = rng.choice(EDITABLE)
        path = Path(repo) / name
        lines = path.read_text(encoding="utf-8").split("\n")
        blocked = avoid.get(name, [])

        def free(line_number):
            return all(not (low <= line_number <= high) for low, high in blocked)

        kind = rng.choice(["comment_end", "helper", "docstring", "inline_comment"])
        if kind in ("comment_end", "helper"):
            if not free(len(lines)):
                continue
            text = "# reviewed by the team" if kind == "comment_end" else "\n\ndef _team_note():\n    return 'checked'"
            lines.insert(len(lines) - 1, text)
        elif kind == "docstring":
            if not free(1) or not lines[0].endswith('"""'):
                continue
            lines[0] = lines[0][:-3] + ' (team copy)"""'
        else:
            candidates = [
                index for index, line in enumerate(lines)
                if line.strip() and not line.strip().startswith(('"""', "#", "@", "def ", "class ", "return", "if ", "for "))
                and not line.rstrip().endswith(("(", "[", "{", ",", "\\", ":")) and '"""' not in line
                and free(index + 1)
            ]
            if not candidates:
                continue
            index = rng.choice(candidates)
            lines[index] = lines[index] + "  # note"
        path.write_bytes("\n".join(lines).encode("utf-8"))
        return


def halves(patch):
    """A two-file diff split into its two one-file diffs."""
    text = patch.decode("utf-8")
    parts = ["diff --git " + part for part in text.split("diff --git ") if part]
    return [part.encode("utf-8") for part in parts]


def check_cascade(tree, entry, patch, suite_dir_files, work, where,round_no):
    """On `tree`: each half alone changes no test result and no lint finding; both together turn the detector red."""
    failures = []
    parts = halves(patch)
    if len(parts) != 2:
        return ["%s is not a diff of two files" % entry["id"]]
    base_tree = work / ("cascade-R%d-%s-base-%s" % (round_no, entry["id"], where))
    shutil.copytree(tree, base_tree)
    write_tree(base_tree, suite_dir_files)
    base, base_lint = run_tests(base_tree), lint_warnings(base_tree)
    for index, (label, diff) in enumerate((("first half", parts[0]), ("second half", parts[1]), ("both halves", patch))):
        probe = work / (base_tree.name + "-probe-%d" % index)
        shutil.copytree(base_tree, probe, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        ok, detail = safe_apply(probe, diff)
        if not ok:
            failures.append("%s: the %s does not apply to %s: %s" % (entry["id"], label, where, detail))
        else:
            result = run_tests(probe)
            if label == "both halves":
                passing = [node for node in entry["detect"] if result.get(node, False) or not base.get(node, False)]
                if passing:
                    failures.append("%s: %s does not turn red on %s" % (entry["id"], passing, where))
            else:
                changed = sorted(node for node in set(base) | set(result) if base.get(node) != result.get(node))
                if changed or lint_warnings(probe) > base_lint:
                    failures.append("%s: the %s alone changes something on %s: %s" % (entry["id"], label, where, changed[:3]))
        shutil.rmtree(probe, ignore_errors=True)
    shutil.rmtree(base_tree, ignore_errors=True)
    return failures


def compiles(source, name):
    try:
        compile(source, name, "exec")
    except SyntaxError:
        return False
    return True


def compile_problem(repo, expected_ok):
    for name in expected_ok:
        source = (Path(repo) / name).read_text(encoding="utf-8")
        try:
            compile(source, name, "exec")
        except SyntaxError as error:
            return "%s does not compile: %s" % (name, error)
    return None


def verify(pack=DEFAULT_OUT, rounds=None, copies=10, seed=7, quick=False, verbose=True):
    pack = Path(pack)
    say = print if verbose else (lambda *a, **k: None)
    manifest = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
    hidden_files = {path.name: path.read_text(encoding="utf-8") for path in (pack / "hidden").glob("*.py")}
    say("Verifying %s" % pack.resolve())
    failures = []
    rng = random.Random(seed)
    work = Path(tempfile.mkdtemp(prefix="amongus-verify-"))
    try:
        for key, info in sorted(manifest["rounds"].items(), key=lambda item: int(item[0])):
            round_no = int(key)
            if rounds and round_no not in rounds:
                continue
            say("R%d %s" % (round_no, info["title"]))
            release = work / ("R%d" % round_no)
            start_repo(pack / info["zip"], release)
            base = snapshot(release)
            compilable = [name for name in EDITABLE if compiles(base[name].decode("utf-8"), name)]
            cascades = info.get("cascade", [])
            entries = info["sabotage"] + info["herring"] + cascades
            patches = {entry["id"]: (pack / entry["patch"]).read_bytes() for entry in entries}
            reverts = {entry["id"]: (pack / entry["revert"]).read_bytes() for entry in entries}
            fixes = {entry["id"]: (pack / entry["fix"]).read_bytes() for entry in info["organic"]}

            # 2. clean apply and revert, no tests needed
            for entry in entries:
                fresh = work / ("clean-R%d-%s" % (round_no, entry["id"]))
                shutil.copytree(release, fresh)
                ok, detail = safe_apply(fresh, patches[entry["id"]])
                if not ok:
                    failures.append("%s does not apply to the clean release: %s" % (entry["id"], detail))
                    continue
                if snapshot(fresh) == base:
                    failures.append("%s applied but changed nothing" % entry["id"])
                ok, detail = safe_apply(fresh, reverts[entry["id"]])
                if not ok or snapshot(fresh) != base:
                    failures.append("%s revert does not restore the release: %s" % (entry["id"], detail))
                shutil.rmtree(fresh, ignore_errors=True)
            say("    patches apply to the clean release and revert byte for byte: %d" % len(patches))

            # 3. flip test on a fully fixed tree
            if not quick:
                fixed = work / ("fixed-%d" % round_no)
                shutil.copytree(release, fixed)
                for bug_id, fix in fixes.items():
                    ok, detail = safe_apply(fixed, fix)
                    if not ok:
                        failures.append("solution %s does not apply: %s" % (bug_id, detail))
                write_tree(fixed, {"hidden/" + name: text for name, text in hidden_files.items()})
                suite = info["hidden_suite"] + [node for entry in cascades for node in entry["detect"]]
                visible = [node for node in info["visible_red_at_start"]]
                green = run_tests(fixed)
                not_green = [node for node in suite + visible if not green.get(node, False)]
                if not_green:
                    failures.append("R%d is not fully green after every solution: %s" % (round_no, not_green[:4]))
                fixed_snapshot = snapshot(fixed)
                for entry in entries:
                    probe = work / ("probe-R%d-%s" % (round_no, entry["id"]))
                    shutil.copytree(fixed, probe)
                    ok, detail = safe_apply(probe, patches[entry["id"]])
                    if not ok:
                        failures.append("%s does not apply to the fixed tree: %s" % (entry["id"], detail))
                        continue
                    result = run_tests(probe)
                    for node in entry.get("detect", []) + entry.get("visible_failing", []):
                        if result.get(node, False):
                            failures.append("%s: %s still passes after the patch" % (entry["id"], node))
                    ok, detail = safe_apply(probe, reverts[entry["id"]])
                    result = run_tests(probe)
                    if snapshot(probe) != fixed_snapshot or [n for n in suite if not result.get(n, False)]:
                        failures.append("%s: revert does not bring the fixed tree back to green" % entry["id"])
                    shutil.rmtree(probe, ignore_errors=True)
                for entry in cascades:
                    for tree, where in ((release, "the release"), (fixed, "the fixed tree")):
                        failures.extend(check_cascade(tree, entry, patches[entry["id"]], {"hidden/" + name: text for name, text in hidden_files.items()}, work, where, round_no))
                    say("    %s: each half alone changes nothing, both together fail (on the release and on a fixed tree)" % entry["id"])
                say("    every patch turns its detector red on a fixed tree and its revert turns it green: %d" % len(patches))

            # 4. edited copies
            avoid = {}
            for entry in entries:
                text = patches[entry["id"]].decode("utf-8")
                for file_name in entry["files"]:
                    avoid.setdefault(file_name, []).extend(hunk_ranges(text))
            conflicts = 0
            for copy_no in range(copies):
                edited = work / ("edited-%d-%d" % (round_no, copy_no))
                shutil.copytree(release, edited)
                for _ in range(rng.randint(2, 6)):
                    harmless_edit(edited, rng, avoid)
                for bug_id in rng.sample(sorted(fixes), k=rng.randint(0, len(fixes))):
                    safe_apply(edited, fixes[bug_id])
                order = sorted(patches)
                rng.shuffle(order)
                for patch_id in order:
                    ok, detail = safe_apply(edited, patches[patch_id])
                    if not ok:
                        conflicts += 1
                        failures.append("R%d edited copy %d: %s conflicts: %s" % (round_no, copy_no, patch_id, detail.splitlines()[0] if detail else ""))
                problem = compile_problem(edited, compilable)
                if problem:
                    failures.append("R%d edited copy %d: %s" % (round_no, copy_no, problem))
                shutil.rmtree(edited, ignore_errors=True)
            say("    %d randomly edited copies x %d patches: %d conflicts" % (copies, len(patches), conflicts))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    if failures:
        say("\nFAILED (%d):" % len(failures))
        for failure in failures:
            say("  - " + failure)
        return failures
    say("\nOK: every patch applies cleanly, flips its detector and reverts.")
    return []


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify the Orbit Mart content pack")
    parser.add_argument("--pack", default=os.environ.get("AMONGUS_PACK") or str(DEFAULT_OUT), help="default: AMONGUS_PACK, or the sample pack")
    parser.add_argument("--rounds", default="")
    parser.add_argument("--copies", type=int, default=10)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--quick", action="store_true", help="skip the test-running flip check")
    arguments = parser.parse_args(argv)
    rounds = {int(part) for part in arguments.rounds.split(",") if part} or None
    return 1 if verify(arguments.pack, rounds, arguments.copies, arguments.seed, arguments.quick) else 0


if __name__ == "__main__":
    sys.exit(main())
