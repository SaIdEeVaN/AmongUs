"""Mutation model: every bug and every sabotage patch is a small text edit of the clean app.

Content is generated, not hand-written twice: the build applies a mutation to the clean
source, diffs it with `git diff --full-index` (so `git apply --3way` can find the blobs),
and proves with the test pools that exactly the intended tests flip.
"""
from dataclasses import dataclass

MODULES = ("accounts", "inventory", "shipping", "billing", "reports")
MODULE_FILES = {name: "orbitmart/%s.py" % name for name in MODULES}

TIERS = ("minor", "major", "critical")
PATTERNS = (
    "constant",
    "off_by_one",
    "flipped",
    "rounding",
    "swapped_args",
    "validation",
    "stale_cache",
    "timezone",
)
CATEGORIES = ("syntax", "simple", "logic", "validation", "edge", "cross", "mixed")


@dataclass(frozen=True)
class Edit:
    file: str
    old: str
    new: str


@dataclass(frozen=True)
class Mutation:
    id: str
    kind: str  # "organic" | "sabotage"
    round: int
    module: str
    title: str
    edits: tuple
    detect: tuple  # test ids that must FAIL with the mutation and PASS on the clean app
    severity: int = 1  # organic only: 1-3, fix points = 10 x severity
    tier: str = ""  # sabotage only: minor | major | critical
    pattern: str = ""  # sabotage only: one of PATTERNS
    category: str = ""  # organic only: one of CATEGORIES
    vis: tuple = ()  # files from pool/visible_extra shipped in this round's release
    wildcard_safe: bool = True


def ed(module, old, new):
    return Edit(MODULE_FILES[module], old, new)


def org(id, round_no, module, category, severity, title, edits, detect, vis=()):
    assert category in CATEGORIES and 1 <= severity <= 3, id
    return Mutation(id, "organic", round_no, module, title, tuple(edits), tuple(detect),
                    severity=severity, category=category, vis=tuple(vis))


def sab(id, round_no, module, tier, pattern, title, edits, detect, vis=()):
    assert tier in TIERS and pattern in PATTERNS, id
    return Mutation(id, "sabotage", round_no, module, title, tuple(edits), tuple(detect),
                    tier=tier, pattern=pattern, vis=tuple(vis))


def apply_edits(files, edits):
    """files: {path: text}. Every `old` must match exactly once in the current text."""
    out = dict(files)
    for edit in edits:
        text = out[edit.file]
        found = text.count(edit.old)
        if found != 1:
            raise ValueError("%s: expected exactly one match, found %d for %r" % (edit.file, found, edit.old[:70]))
        out[edit.file] = text.replace(edit.old, edit.new, 1)
    return out


def reverse_edits(edits):
    """The fix for a mutation: swap old and new, in reverse order."""
    return [Edit(e.file, e.new, e.old) for e in reversed(edits)]
