#!/usr/bin/env python3
"""Apply a verified moderator patch from a shared folder using git apply --3way.

Reuses `check_patch_shape`, `verify_patch`, and `apply_patch` directly from
`ship/ship.py` without duplicating patch logic or modifying `ship/ship.py`.
Any patch that is missing metadata, fails hash/allowlist/HMAC verification,
targets the wrong zone/round, or touches a non-editable file is rejected.

Usage:
  # Verify and apply one signed/allowlisted patch JSON bundle:
  python ops/apply_shared_patch.py --patch shared/R1_P1.json --workdir ~/amongus/R1 --config verify.json

  # Apply all *.json patch bundles in a shared folder (dry run first):
  python ops/apply_shared_patch.py --shared-dir /mnt/shared/patches --workdir ~/amongus/R1 \
      --pack-manifest ./pack/manifest.json --round 1 --zone 1 --dry-run

  # For moderator-signed wildcard patches, also supply --secrets /secure/secrets.json

Python 3.11+ standard library only. Works offline with no extra packages.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SHIP_PY = REPO_ROOT / "ship" / "ship.py"
HEX_CHARS = frozenset("0123456789abcdef")


class PatchApplyError(Exception):
    """Raised when configuration or patch loading fails."""


def load_ship():
    """Import ship/ship.py directly so we reuse its exact checks and patcher."""
    spec = importlib.util.spec_from_file_location("amongus_ship_client", SHIP_PY)
    if spec is None or spec.loader is None:
        raise PatchApplyError("Could not load %s" % SHIP_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_verify_config(
    *,
    config_file: Path | None = None,
    pack_manifest: Path | None = None,
    round_no: int | None = None,
    secrets_file: Path | None = None,
) -> dict:
    """Build the verification config dict expected by `ship.verify_patch`."""
    editable: list[str] = []
    allowlist: dict[str, str] = {}
    hmac_key = ""

    if config_file:
        raw = json.loads(Path(config_file).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise PatchApplyError("Config file must be a JSON object.")
        editable = list(raw.get("editable") or raw.get("editable_files") or ())
        allowlist = dict(raw.get("allowlist") or {})
        hmac_key = str(raw.get("hmac_key") or "")

    if pack_manifest:
        manifest = json.loads(Path(pack_manifest).read_text(encoding="utf-8"))
        if not editable:
            editable = list(manifest.get("editable_files") or ())
        prefix = ("R%d:" % round_no) if round_no is not None else ""
        for key, value in dict(manifest.get("allowlist") or {}).items():
            if not prefix or str(key).startswith(prefix):
                allowlist[str(key)] = str(value)

    if secrets_file:
        secrets = json.loads(Path(secrets_file).read_text(encoding="utf-8"))
        key = str(secrets.get("hmac_key") or "")
        if not key:
            raise PatchApplyError("Secrets file is missing a non-empty hmac_key.")
        hmac_key = key

    if not editable:
        raise PatchApplyError("No editable file list provided. Pass --config or --pack-manifest.")
    if not allowlist and not hmac_key:
        raise PatchApplyError("No verification source provided. Pass --config, --pack-manifest, or --secrets.")

    return {"editable": editable, "allowlist": allowlist, "hmac_key": hmac_key}


def _load_patch_bundle(path: Path) -> tuple[dict | None, str | None]:
    if path.suffix.lower() != ".json":
        return None, "unverified file type (expected signed/allowlisted .json patch bundle, not raw diff)"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return None, "could not read patch JSON: %s" % error
    if not isinstance(data, dict):
        return None, "patch bundle must be a JSON object"
    for field in ("id", "diff", "sha256"):
        if field not in data or data[field] in (None, ""):
            return None, "missing required field %r" % field
    if not isinstance(data["diff"], str) or not isinstance(data["sha256"], str):
        return None, "diff and sha256 must be strings"
    digest = data["sha256"].strip().lower()
    if len(digest) != 64 or not set(digest).issubset(HEX_CHARS):
        return None, "sha256 must be a 64-character lowercase hex digest"
    normalized = dict(data)
    normalized["sha256"] = digest
    return normalized, None


def verify_and_apply_file(
    patch_path: Path,
    workdir: Path,
    verify_cfg: dict,
    *,
    expected_round: int | None = None,
    expected_zone: int | None = None,
    dry_run: bool = False,
    ship_mod=None,
) -> dict:
    """Verify one patch bundle and apply it (or simulate in a temp copy for dry_run)."""
    ship = ship_mod or load_ship()
    patch_path = Path(patch_path)
    workdir = Path(workdir)
    result = {
        "file": str(patch_path),
        "id": None,
        "patch": None,
        "status": "rejected",
        "detail": "",
        "dry_run": dry_run,
    }

    patch, load_err = _load_patch_bundle(patch_path)
    if load_err or patch is None:
        result["detail"] = load_err or "invalid patch bundle"
        return result

    result["id"] = patch.get("id")
    result["patch"] = patch.get("patch")

    if expected_round is not None and str(patch.get("round")) != str(expected_round):
        result["detail"] = "round mismatch (expected %s, got %s)" % (expected_round, patch.get("round"))
        return result
    if expected_zone is not None and str(patch.get("zone")) != str(expected_zone):
        result["detail"] = "zone mismatch (expected %s, got %s)" % (expected_zone, patch.get("zone"))
        return result

    # Guard against forged empty-key HMAC signatures without modifying ship/ship.py.
    actual_sha = hashlib.sha256(patch["diff"].encode("utf-8")).hexdigest()
    in_allowlist = actual_sha in set(verify_cfg.get("allowlist", {}).values())
    has_key = bool(verify_cfg.get("hmac_key"))
    if actual_sha != patch["sha256"]:
        result["detail"] = "hash mismatch"
        return result
    if not in_allowlist and not has_key:
        result["detail"] = "unverified patch: not on allowlist and no signing key provided"
        return result

    verify_err = ship.verify_patch(patch, verify_cfg)
    if verify_err:
        result["detail"] = verify_err
        return result

    shape_err = ship.check_patch_shape(patch["diff"], verify_cfg["editable"])
    if shape_err:
        result["detail"] = shape_err
        return result

    if not (workdir / ".git").exists():
        raise PatchApplyError("Workdir is not a git repository: %s" % workdir)

    if dry_run:
        with tempfile.TemporaryDirectory(prefix="amongus-dryrun-") as tmp:
            clone_dir = Path(tmp) / "work"
            shutil.copytree(workdir, clone_dir)
            status, detail = ship.apply_patch(clone_dir, patch["diff"], verify_cfg["editable"])
    else:
        status, detail = ship.apply_patch(workdir, patch["diff"], verify_cfg["editable"])

    result["status"] = status
    result["detail"] = detail
    return result


def collect_patch_files(patch_file: Path | None, shared_dir: Path | None) -> list[Path]:
    if patch_file is not None:
        return [patch_file]
    if shared_dir is None or not shared_dir.is_dir():
        raise PatchApplyError("Shared folder does not exist: %s" % shared_dir)
    return sorted(p for p in shared_dir.iterdir() if p.is_file() and p.suffix.lower() in (".json", ".patch", ".diff"))


def append_log(log_path: Path, entry: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {"ts": time.time(), **entry}
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify and apply moderator patch bundles using ship.py + git apply --3way.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--patch", type=Path, help="path to a single signed/allowlisted patch JSON file")
    source.add_argument("--shared-dir", type=Path, help="shared folder containing patch JSON bundles")
    parser.add_argument("--workdir", type=Path, required=True, help="team round folder (git repo)")
    parser.add_argument("--config", type=Path, help="verification config JSON (editable, allowlist, optional hmac_key)")
    parser.add_argument("--pack-manifest", type=Path, help="content pack manifest.json for editable files and allowlist")
    parser.add_argument("--secrets", type=Path, help="protected secrets.json containing hmac_key (for wildcard patches)")
    parser.add_argument("--round", dest="round_no", type=int, help="expected round number")
    parser.add_argument("--zone", type=int, help="expected zone number")
    parser.add_argument("--dry-run", action="store_true", help="verify and test 3-way merge in a temp copy only")
    parser.add_argument("--log", type=Path, help="append JSONL results to this file")
    args = parser.parse_args(argv)

    try:
        ship = load_ship()
        verify_cfg = load_verify_config(
            config_file=args.config,
            pack_manifest=args.pack_manifest,
            round_no=args.round_no,
            secrets_file=args.secrets,
        )
        files = collect_patch_files(args.patch, args.shared_dir)
        if not files:
            print("No patch files found.")
            return 0
        any_problem = False
        for path in files:
            outcome = verify_and_apply_file(
                path,
                args.workdir,
                verify_cfg,
                expected_round=args.round_no,
                expected_zone=args.zone,
                dry_run=args.dry_run,
                ship_mod=ship,
            )
            if args.log:
                append_log(args.log, outcome)
            tag = outcome["status"].upper()
            prefix = "[DRY-RUN] " if args.dry_run else ""
            detail = (" - " + outcome["detail"]) if outcome["detail"] else ""
            print("%s%-8s %s%s" % (prefix, tag, path.name, detail))
            if outcome["status"] != "applied":
                any_problem = True
        return 1 if any_problem else 0
    except (PatchApplyError, OSError, json.JSONDecodeError) as error:
        print("apply-shared-patch: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
