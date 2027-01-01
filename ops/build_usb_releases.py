#!/usr/bin/env python3
"""Export team-safe USB release zips (one zip per round, strictly validated).

Why separate per-round folders?
  The game server locks future releases until the MC starts each round
  (`ship_release` returns HTTP 423 when the event is not running). To avoid
  leaking future rounds early on a USB drive, keep each round's zip on its own
  labeled USB stick (or only hand out `R<N>/` after the MC starts round N).

Usage:
  python ops/build_usb_releases.py --pack ./pack --round 1 --out ./data/usb-releases
  python ops/build_usb_releases.py --pack ./pack --all-separate --out ./data/usb-releases
  python ops/build_usb_releases.py --pack ./pack --all-separate --dry-run

Python 3.11+ standard library only. Works offline with no extra packages.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import sys
import zipfile
from pathlib import Path

FORBIDDEN_PARTS = frozenset({
    "hidden",
    "solutions",
    "solution",
    "patches",
    "patch",
    "catalogue",
    "catalog",
    "sabotage",
    "data",
    ".git",
    ".ship",
    "__pycache__",
})
FORBIDDEN_NAMES = frozenset({
    "manifest.json",
    "secrets.json",
    "registrations.csv",
})
FORBIDDEN_PREFIXES = (
    "roles_sealed",
    "team_cards",
    "registrations",
    ".env",
)
FORBIDDEN_EXTENSIONS = frozenset({
    ".patch",
    ".diff",
    ".sqlite",
    ".sqlite-wal",
    ".sqlite-shm",
    ".db",
    ".env",
    ".zip",
    ".tar",
    ".gz",
    ".pyc",
    ".pyo",
    ".pem",
    ".key",
})
FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)


class ReleaseError(Exception):
    """Raised when a release zip fails safety or integrity validation."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _visible_test_files(round_info: dict) -> set[str]:
    files = set()
    for test_id in round_info.get("visible_ids", ()):
        rel = str(test_id).split("::", 1)[0].replace("\\", "/")
        if rel:
            files.add(rel)
    return files


def _hidden_test_names(manifest: dict, pack_dir: Path) -> set[str]:
    names = set()
    for round_info in manifest.get("rounds", {}).values():
        for test_id in round_info.get("hidden_suite", ()):
            rel = str(test_id).split("::", 1)[0].replace("\\", "/")
            base = posixpath.basename(rel)
            if base and base != "conftest.py":
                names.add(base)
        for entry in round_info.get("cascade", ()):
            for test_id in entry.get("detect", ()):
                rel = str(test_id).split("::", 1)[0].replace("\\", "/")
                base = posixpath.basename(rel)
                if base and base != "conftest.py":
                    names.add(base)
    hidden_dir = pack_dir / "hidden"
    if hidden_dir.is_dir():
        for path in hidden_dir.rglob("*"):
            if path.is_file() and path.name != "conftest.py":
                names.add(path.name)
    return names


def _allowed_files_for_round(manifest: dict, round_no: int) -> set[str]:
    info = manifest["rounds"][str(round_no)]
    allowed = {"README.md", "pytest.ini", "orbitmart/__init__.py", "tests/conftest.py"}
    for path in manifest.get("editable_files", ()):
        allowed.add(str(path).replace("\\", "/"))
    allowed.update(_visible_test_files(info))
    return allowed


def _check_entry_name(name: str, allowed: set[str], hidden_names: set[str], other_round_tests: set[str]) -> str:
    if "\\" in name or name.startswith("/") or name.startswith("\\"):
        raise ReleaseError("Unsafe archive path: %r" % name)
    normalized = posixpath.normpath(name)
    if normalized != name or normalized in (".", "..") or normalized.startswith("../") or "/../" in normalized:
        raise ReleaseError("Non-canonical or traversal path in archive: %r" % name)

    parts = normalized.split("/")
    base = parts[-1]
    lower_parts = [p.lower() for p in parts]
    lower_base = base.lower()

    if any(part in FORBIDDEN_PARTS for part in lower_parts):
        raise ReleaseError("Forbidden directory/segment in release zip: %r" % name)
    if lower_base in FORBIDDEN_NAMES or lower_base.startswith(FORBIDDEN_PREFIXES):
        raise ReleaseError("Forbidden file name in release zip: %r" % name)
    _, ext = posixpath.splitext(lower_base)
    if ext in FORBIDDEN_EXTENSIONS:
        raise ReleaseError("Forbidden file extension in release zip: %r" % name)
    if base in hidden_names:
        raise ReleaseError("Hidden test file leaked into release zip: %r" % name)
    if normalized in other_round_tests:
        raise ReleaseError("Future/other round test file leaked into release zip: %r" % name)
    if normalized not in allowed:
        raise ReleaseError("Unexpected file not on team-safe allowlist: %r" % name)
    return normalized


def validate_and_read_round(pack_dir: Path, round_no: int) -> tuple[list[tuple[str, bytes]], str]:
    """Validate one round's release zip and return (sorted (arcname, bytes), source_sha256)."""
    pack_dir = Path(pack_dir)
    manifest_path = pack_dir / "manifest.json"
    if not manifest_path.is_file():
        raise ReleaseError("No manifest.json found in %s" % pack_dir)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rounds = manifest.get("rounds", {})
    key = str(round_no)
    if key not in rounds:
        raise ReleaseError("Round %d does not exist in %s" % (round_no, pack_dir))

    info = rounds[key]
    zip_path = (pack_dir / info["zip"]).resolve()
    if not zip_path.is_relative_to(pack_dir.resolve()) or not zip_path.is_file():
        raise ReleaseError("Release zip missing or outside pack directory: %s" % info.get("zip"))

    raw_bytes = zip_path.read_bytes()
    actual_sha = sha256_bytes(raw_bytes)
    expected_sha = info.get("zip_sha256")
    if expected_sha and actual_sha != expected_sha:
        raise ReleaseError("Round %d zip SHA-256 mismatch (expected %s, got %s)" % (round_no, expected_sha, actual_sha))

    allowed = _allowed_files_for_round(manifest, round_no)
    hidden_names = _hidden_test_names(manifest, pack_dir)
    this_visible = _visible_test_files(info)
    other_round_tests = set()
    for other_key, other_info in rounds.items():
        if other_key != key:
            other_round_tests.update(_visible_test_files(other_info) - this_visible)

    entries: list[tuple[str, bytes]] = []
    seen: set[str] = set()
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            raise ReleaseError("Corrupt member in source zip: %r" % bad_member)
        for member in zf.infolist():
            if member.is_dir():
                continue
            # Reject symlinks (Unix mode bits in upper 16 bits of external_attr)
            mode = (member.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise ReleaseError("Symlink entry refused in release zip: %r" % member.filename)
            clean_name = _check_entry_name(member.filename, allowed, hidden_names, other_round_tests)
            if clean_name in seen:
                raise ReleaseError("Duplicate entry in release zip: %r" % clean_name)
            seen.add(clean_name)
            entries.append((clean_name, zf.read(member.filename)))

    if not entries:
        raise ReleaseError("Round %d release zip is empty." % round_no)

    entries.sort(key=lambda item: item[0])
    return entries, actual_sha


def write_usb_zip(entries: list[tuple[str, bytes]], dest_zip: Path) -> str:
    """Write a deterministic team-safe zip atomically and return its SHA-256."""
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = dest_zip.with_suffix(".zip.tmp")
    try:
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for arcname, data in entries:
                info = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                zf.writestr(info, data)
        with zipfile.ZipFile(tmp_zip, "r") as check:
            bad = check.testzip()
            if bad is not None:
                raise ReleaseError("Written zip failed integrity check on %r" % bad)
        tmp_zip.replace(dest_zip)
    finally:
        tmp_zip.unlink(missing_ok=True)
    return sha256_bytes(dest_zip.read_bytes())


def export_round(pack_dir: Path, out_dir: Path, round_no: int, dry_run: bool = False) -> dict:
    entries, source_sha = validate_and_read_round(pack_dir, round_no)
    round_dir = Path(out_dir) / ("R%d" % round_no)
    zip_name = "R%d.zip" % round_no
    dest_zip = round_dir / zip_name
    result = {
        "round": round_no,
        "files": len(entries),
        "source_sha256": source_sha,
        "dest": str(dest_zip),
        "dry_run": dry_run,
    }
    if dry_run:
        return result

    out_sha = write_usb_zip(entries, dest_zip)
    (round_dir / ("R%d.sha256" % round_no)).write_text("%s  %s\n" % (out_sha, zip_name), encoding="utf-8")
    (round_dir / "README_USB.txt").write_text(
        "ROUND %d USB RELEASE (FALLBACK ONLY)\n"
        "=====================================\n"
        "- Do NOT copy other rounds onto this USB drive.\n"
        "- Keep this drive sealed with the Head GM until the MC starts Round %d.\n"
        "- Verify checksum before handing out: %s  %s\n"
        "- Teams: unzip %s into a fresh folder named R%d (not over an older round).\n"
        % (round_no, round_no, out_sha, zip_name, zip_name, round_no),
        encoding="utf-8",
    )
    result["sha256"] = out_sha
    return result


def available_rounds(pack_dir: Path) -> list[int]:
    manifest = json.loads((Path(pack_dir) / "manifest.json").read_text(encoding="utf-8"))
    return sorted(int(k) for k in manifest.get("rounds", {}).keys())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build validated, team-safe USB release zips (one zip per round).")
    parser.add_argument("--pack", default=os.environ.get("AMONGUS_PACK") or "pack", help="content pack folder (default: AMONGUS_PACK or ./pack)")
    parser.add_argument("--out", default=str(Path("data") / "usb-releases"), help="output parent folder (default: ./data/usb-releases)")
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--round", type=int, help="export a single round into OUT/R<N>/")
    choice.add_argument("--all-separate", action="store_true", help="export every round into its own OUT/R<N>/ subfolder")
    parser.add_argument("--dry-run", action="store_true", help="validate only; write no files")
    args = parser.parse_args(argv)

    pack_dir = Path(args.pack)
    out_dir = Path(args.out)
    try:
        targets = [args.round] if args.round is not None else available_rounds(pack_dir)
        for round_no in targets:
            info = export_round(pack_dir, out_dir, round_no, dry_run=args.dry_run)
            verb = "VERIFIED" if args.dry_run else "EXPORTED"
            print("%s R%d: %d team-safe files -> %s" % (verb, round_no, info["files"], info["dest"]))
            if not args.dry_run:
                print("  sha256: %s" % info["sha256"])
        if args.all_separate and not args.dry_run:
            print("\nREMINDER: Copy ONLY the active round's R<N>/ folder to a team-facing USB stick.")
            print("Keep future rounds sealed with the Head GM until the MC starts each round.")
    except (ReleaseError, OSError, json.JSONDecodeError, zipfile.BadZipFile) as error:
        print("usb-releases: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
