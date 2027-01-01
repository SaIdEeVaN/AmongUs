"""Static vetting for a free-form wildcard patch. Whitelisted files only, no os / subprocess /
socket imports, under 15 changed lines, plain unified diff. The server then proves it applies to
the clean release and that the tests still run before a moderator may approve it.
"""
import re

from .. import config

BLOCKED_IMPORT = re.compile(
    r"^\s*(?:import|from)\s+(?:os|sys|subprocess|socket|shutil|ctypes|importlib|pathlib|urllib|http|requests|pickle|marshal|builtins|multiprocessing|threading|signal|resource|tempfile|glob|io)\b"
)
BLOCKED_TOKEN = re.compile(r"__import__|__builtins__|\beval\s*\(|\bexec\s*\(|\bopen\s*\(|\bcompile\s*\(|\bgetattr\s*\(|\bglobals\s*\(|\bos\.|subprocess|\bsystem\s*\(")
BLOCKED_HEADER = re.compile(r"^(?:rename |copy |old mode|new mode|new file mode|deleted file mode|similarity |Binary files|GIT binary patch|symlink)")


def vet_diff(diff_text, editable_files, max_lines=None):
    """Returns {'ok': bool, 'reasons': [..], 'files': [..], 'lines': int}."""
    max_lines = max_lines or config.WILDCARD_MAX_LINES
    reasons, files = [], []
    lines = diff_text.splitlines()
    if not diff_text.strip():
        return {"ok": False, "reasons": ["empty patch"], "files": [], "lines": 0}
    changed = 0
    for line in lines:
        if BLOCKED_HEADER.match(line):
            reasons.append("not a plain text edit: %s" % line.split(" ", 1)[0])
        if line.startswith("+++ "):
            if not line.startswith("+++ b/"):
                reasons.append("invalid file header %r (expected +++ b/...)" % line)
                continue
            path = line[6:].strip()
            files.append(path)
            if path.startswith("/") or ".." in path.split("/") or "\\" in path:
                reasons.append("unsafe path %r" % path)
            elif path not in editable_files:
                reasons.append("%s is not an editable file" % path)
        elif line.startswith("--- "):
            continue
        elif line[:1] in ("+", "-"):
            changed += 1
            if line.startswith("+"):
                body = line[1:]
                if BLOCKED_IMPORT.match(body):
                    reasons.append("blocked import: %s" % body.strip())
                if BLOCKED_TOKEN.search(body):
                    reasons.append("blocked construct: %s" % body.strip()[:60])
    if not files:
        reasons.append("no file header found")
    if changed > max_lines:
        reasons.append("%d changed lines; the limit is %d" % (changed, max_lines))
    if changed == 0:
        reasons.append("the patch changes nothing")
    return {"ok": not reasons, "reasons": sorted(set(reasons)), "files": files, "lines": changed}
