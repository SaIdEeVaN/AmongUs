"""Command-line wildcard vet for the Python Orbit Mart release.

Usage:
    python -m challenge.vet --round 3 --patch candidate.diff

The vet checks the editable-file allowlist and dangerous constructs, applies the diff to
an untouched release, compiles changed modules, and requires at least one previously
passing test to fail (no more than ten). It never edits the source release or user files.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from server.amongus.rules.vet import vet_diff
from .runner import run_tests

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACK = ROOT / "pack"


def git(args, cwd, stdin=None):
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME")}
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    return subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
                          cwd=cwd, env=env, input=stdin, capture_output=True, text=False)


def vet_patch(round_no, diff_text, pack=DEFAULT_PACK, max_detectors=10):
    pack = Path(pack)
    manifest = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
    info = manifest["rounds"].get(str(round_no))
    if not info:
        return {"ok": False, "reasons": ["unknown release round"], "detectors": [], "files": []}
    static = vet_diff(diff_text, manifest["editable_files"], max_lines=15)
    if not static["ok"]:
        return {"ok": False, "reasons": static["reasons"], "detectors": [], "files": static["files"]}

    with tempfile.TemporaryDirectory(prefix="orbitmart-wildcard-vet-") as tmp:
        tree = Path(tmp)
        with zipfile.ZipFile(pack / info["zip"]) as archive:
            archive.extractall(tree)
        hidden = pack / "hidden"
        (tree / "hidden").mkdir(exist_ok=True)
        for source in hidden.glob("*.py"):
            (tree / "hidden" / source.name).write_bytes(source.read_bytes())
        init = git(["init", "-q"], tree)
        if init.returncode:
            return {"ok": False, "reasons": ["git is required for wildcard verification"], "detectors": [], "files": static["files"]}
        git(["add", "-A"], tree)
        commit = git(["-c", "user.name=Orbit Mart vet", "-c", "user.email=vet@example.invalid", "commit", "-q", "-m", "clean release"], tree)
        if commit.returncode:
            return {"ok": False, "reasons": ["could not prepare clean release"], "detectors": [], "files": static["files"]}
        before = run_tests(tree)
        applied = git(["apply", "--3way", "-"], tree, stdin=diff_text.encode("utf-8"))
        if applied.returncode:
            return {"ok": False, "reasons": ["patch does not apply to the clean release: " + applied.stderr.decode("utf-8", "replace")[:240]], "detectors": [], "files": static["files"]}
        for name in static["files"]:
            try:
                compile((tree / name).read_text(encoding="utf-8"), name, "exec")
            except (OSError, SyntaxError) as error:
                return {"ok": False, "reasons": ["patched module does not compile: %s" % error], "detectors": [], "files": static["files"]}
        after = run_tests(tree)
        if set(before) != set(after):
            return {"ok": False, "reasons": ["the test suite did not collect the same tests before and after the patch"], "detectors": [], "files": static["files"]}
        detectors = sorted(test for test, passed in before.items() if passed and not after.get(test, False))
        if not detectors:
            return {"ok": False, "reasons": ["no test detects the wildcard change"], "detectors": [], "files": static["files"]}
        if len(detectors) > max_detectors:
            return {"ok": False, "reasons": ["wildcard changes fail %d tests; maximum is %d" % (len(detectors), max_detectors)],
                    "detectors": detectors, "files": static["files"]}
        return {"ok": True, "reasons": [], "detectors": detectors, "files": static["files"], "changed_lines": static["lines"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Statically and dynamically vet an Orbit Mart wildcard diff")
    parser.add_argument("--round", type=int, required=True, choices=range(1, 6))
    parser.add_argument("--patch", required=True, help="path to a unified diff")
    parser.add_argument("--pack", default=str(DEFAULT_PACK))
    args = parser.parse_args(argv)
    result = vet_patch(args.round, Path(args.patch).read_text(encoding="utf-8"), args.pack)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
