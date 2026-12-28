"""Is the committed pack what the catalogue builds today?

    python -m challenge.compare BUILT COMMITTED

Compares every file, and the files inside each release zip rather than the zip's own bytes, because another zlib may compress the same
content differently. `langs/` is left out: each language is built and compared on its own.
"""
import json
import sys
import zipfile
from pathlib import Path


def _content(path):
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            return {name: archive.read(name) for name in archive.namelist()}
    if path.name == "manifest.json":
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for info in manifest["rounds"].values():
            for key in ("zip_sha256", "bytes"):
                info.pop(key, None)
        return manifest
    return path.read_bytes()


def differences(built, committed):
    def files(root):
        return {str(p.relative_to(root)): p for p in Path(root).rglob("*")
                if p.is_file() and p.relative_to(root).parts[0] != "langs" and "__pycache__" not in p.parts}

    left, right = files(built), files(committed)
    return (["only in the fresh build: " + n for n in sorted(left.keys() - right.keys())]
            + ["only in the committed pack: " + n for n in sorted(right.keys() - left.keys())]
            + ["differs: " + n for n in sorted(left.keys() & right.keys()) if _content(left[n]) != _content(right[n])])


def main(argv=None):
    built, committed = argv or sys.argv[1:]
    found = differences(built, committed)
    print("\n".join(found) if found else "OK: %s is what the catalogue builds." % committed)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
