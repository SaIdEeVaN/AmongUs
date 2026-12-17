"""Applying a sabotage patch to a team's code, the way the ship client does it on a laptop.

The ship CLI applies a signed diff with `git apply --3way` inside the team's working copy. A browser workspace lives on the
server, so the server does the same thing on a throw-away copy: the release is committed first (so git holds the common
ancestor the 3-way merge needs), the team's current files are laid over it, and every diff is applied in turn. `apply_patch`
mirrors `ship/ship.py:apply_patch` line for line in what it decides; a test runs both on every patch in the pack and requires
the same verdict and the same bytes, so a browser team and a laptop team are sabotaged identically.

Patches are DATA. Nothing here runs the team's code or the patch.
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path

BAD_HEADERS = re.compile(r"^(rename |copy |old mode|new mode|new file mode|deleted file mode|similarity |Binary files|GIT binary patch)", re.MULTILINE)


class GitMissing(Exception):
    """git is not installed on the server: nothing was decided, so callers retry instead of recording a verdict."""


def patch_paths(diff_text):
    return [line[6:].strip() for line in diff_text.splitlines() if line.startswith("+++ b/")]


def check_patch_shape(diff_text, editable):
    """Refuse anything that is not a plain text edit of an editable file."""
    if BAD_HEADERS.search(diff_text):
        return "not a plain text edit (rename, mode change, binary or new file)"
    paths = patch_paths(diff_text)
    if not paths:
        return "no file header"
    for path in paths:
        if path.startswith("/") or ".." in path.split("/") or "\\" in path:
            return "unsafe path %r" % path
        if path not in editable:
            return "%s is not an editable file" % path
    return None


def git(args, cwd, stdin=None):
    env = {key: value for key, value in os.environ.items() if key in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME")}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull})
    command = ["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", "-c", "commit.gpgsign=false", *args]
    try:
        return subprocess.run(command, cwd=str(cwd), env=env, input=stdin, capture_output=True, timeout=60)
    except FileNotFoundError:
        raise GitMissing("git is not installed on the server")


def _snapshot(workdir, editable):
    return {name: (Path(workdir) / name).read_bytes() for name in editable if (Path(workdir) / name).exists()}


def apply_patch(workdir, diff_text, editable):
    """`git apply --3way` inside workdir. Returns (status, detail): applied | conflict | rejected.

    `git apply --3way` refuses files with unstaged edits ("does not match index"), so the team's work is staged first (staging
    never changes a file). A merge that conflicts leaves markers in the working tree, so the team's files are put back exactly as
    they were; the patch then waits for a moderator's volunteer to apply it by hand and the sabotage still counts."""
    workdir = Path(workdir)
    problem = check_patch_shape(diff_text, editable)
    if problem:
        return "rejected", problem
    before = _snapshot(workdir, editable)
    git(["add", "-u"], workdir)
    done = git(["apply", "--3way", "--whitespace=nowarn", "-"], workdir, stdin=diff_text.encode("utf-8"))
    if done.returncode != 0:
        for name, data in before.items():
            (workdir / name).write_bytes(data)
        git(["reset", "-q"], workdir)
        return "conflict", done.stderr.decode("utf-8", "replace").strip()[:300]
    return "applied", ""


def apply_diffs(release, current, diffs, editable):
    """Apply several diffs, in order, to a team's files.

    release and current are {path: bytes} for the editable files (the release as shipped, the team's files now); diffs is a list of
    (key, diff_text). Returns (changed, results): changed holds only the files a patch rewrote, results is [(key, status, detail)].
    """
    results = []
    with tempfile.TemporaryDirectory(prefix="amongus-ws-") as temp:
        work = Path(temp)
        for name, data in release.items():
            target = work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        git(["init", "-q"], work)
        git(["add", "-A"], work)
        done = git(["-c", "user.name=workspace", "-c", "user.email=workspace@example.invalid", "commit", "-q", "-m", "release"], work)
        if done.returncode != 0:
            raise RuntimeError("git could not commit the release: " + done.stderr.decode("utf-8", "replace").strip()[:200])
        for name in editable:
            if name in current:
                (work / name).write_bytes(current[name])
        for key, diff in diffs:
            status, detail = apply_patch(work, diff, editable)
            results.append((key, status, detail))
        changed = {}
        for name in editable:
            path = work / name
            if path.exists():
                data = path.read_bytes()
                if data != current.get(name):
                    changed[name] = data
    return changed, results
