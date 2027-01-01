"""Tests for ops/apply_shared_patch.py (reusing ship.py verification and git apply --3way)."""
import hashlib
import hmac
import importlib.util
import json
import subprocess
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "ops" / "apply_shared_patch.py"
PACK = REPO / "pack"


def _load_module():
    spec = importlib.util.spec_from_file_location("apply_shared_patch", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _init_round_workdir(tmp_path: Path, round_no: int = 1) -> Path:
    manifest = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))
    zip_path = PACK / manifest["rounds"][str(round_no)]["zip"]
    workdir = tmp_path / f"R{round_no}"
    workdir.mkdir(parents=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(workdir)
    for cmd in (
        ["git", "init", "-q"],
        ["git", "config", "core.autocrlf", "false"],
        ["git", "config", "core.safecrlf", "false"],
        ["git", "config", "user.name", "T01"],
        ["git", "config", "user.email", "t01@orbit.invalid"],
        ["git", "add", "-A"],
        ["git", "commit", "-q", "-m", f"release R{round_no}"],
    ):
        subprocess.run(cmd, cwd=workdir, check=True, capture_output=True)
    return workdir


def _first_sample_patch(round_no: int = 1) -> tuple[str, str]:
    manifest = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))
    entry = manifest["rounds"][str(round_no)]["sabotage"][0]
    diff = (PACK / entry["patch"]).read_text(encoding="utf-8")
    return entry["id"], diff


def _sign(patch_id: str, diff: str, zone: int, round_no: int, key: str) -> tuple[str, str]:
    sha = hashlib.sha256(diff.encode("utf-8")).hexdigest()
    msg = f"{patch_id}|{sha}|{zone}|{round_no}".encode("utf-8")
    sig = hmac.new(key.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return sha, sig


def test_applies_allowlisted_patch_with_3way_and_dry_run_leaves_tree_clean(tmp_path: Path):
    mod = _load_module()
    workdir = _init_round_workdir(tmp_path, 1)
    patch_id, diff = _first_sample_patch(1)
    sha = hashlib.sha256(diff.encode("utf-8")).hexdigest()

    bundle_path = tmp_path / "shared" / "01_patch.json"
    bundle_path.parent.mkdir()
    bundle_path.write_text(json.dumps({
        "id": "101",
        "patch": patch_id,
        "zone": 1,
        "round": 1,
        "sha256": sha,
        "signature": "",
        "diff": diff,
    }), encoding="utf-8")

    before = subprocess.run(["git", "status", "--porcelain"], cwd=workdir, capture_output=True, text=True).stdout
    assert before == ""

    # Dry run must succeed without editing workdir.
    rc = mod.main([
        "--patch", str(bundle_path),
        "--workdir", str(workdir),
        "--pack-manifest", str(PACK / "manifest.json"),
        "--round", "1",
        "--zone", "1",
        "--dry-run",
    ])
    assert rc == 0
    after_dry = subprocess.run(["git", "status", "--porcelain"], cwd=workdir, capture_output=True, text=True).stdout
    assert after_dry == ""

    # Real apply modifies the workdir and writes audit log.
    log_path = tmp_path / "apply.jsonl"
    rc = mod.main([
        "--shared-dir", str(bundle_path.parent),
        "--workdir", str(workdir),
        "--pack-manifest", str(PACK / "manifest.json"),
        "--round", "1",
        "--zone", "1",
        "--log", str(log_path),
    ])
    assert rc == 0
    after_real = subprocess.run(["git", "status", "--porcelain"], cwd=workdir, capture_output=True, text=True).stdout
    assert after_real.strip() != ""
    logged = json.loads(log_path.read_text(encoding="utf-8").strip())
    assert logged["status"] == "applied"
    assert logged["id"] == "101"


def test_applies_hmac_signed_patch_not_on_allowlist(tmp_path: Path):
    mod = _load_module()
    workdir = _init_round_workdir(tmp_path, 1)
    # Create a tiny harmless comment edit against orbitmart/billing.py.
    billing = workdir / "orbitmart" / "billing.py"
    lines = billing.read_text(encoding="utf-8").splitlines(True)
    billing.write_text("# temp\n" + "".join(lines), encoding="utf-8")
    diff = subprocess.run(["git", "diff", "orbitmart/billing.py"], cwd=workdir, capture_output=True, text=True).stdout
    subprocess.run(["git", "checkout", "--", "orbitmart/billing.py"], cwd=workdir, check=True)

    secret_key = "test-moderator-hmac-key"
    sha, sig = _sign("999", diff, 2, 1, secret_key)
    bundle = tmp_path / "signed.json"
    bundle.write_text(json.dumps({
        "id": "999",
        "patch": "W1",
        "zone": 2,
        "round": 1,
        "sha256": sha,
        "signature": sig,
        "diff": diff,
    }), encoding="utf-8")
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps({"editable": ["orbitmart/billing.py"], "allowlist": {}, "hmac_key": secret_key}), encoding="utf-8")

    rc = mod.main([
        "--patch", str(bundle),
        "--workdir", str(workdir),
        "--config", str(cfg),
        "--round", "1",
        "--zone", "2",
    ])
    assert rc == 0
    assert billing.read_text(encoding="utf-8").startswith("# temp\n")


def test_rejects_unverified_tampered_wrong_zone_and_raw_patch(tmp_path: Path):
    mod = _load_module()
    workdir = _init_round_workdir(tmp_path, 1)
    patch_id, diff = _first_sample_patch(1)
    sha = hashlib.sha256(diff.encode("utf-8")).hexdigest()
    ship = mod.load_ship()
    verify_cfg = mod.load_verify_config(pack_manifest=PACK / "manifest.json", round_no=1)

    # 1. Raw .patch file (no metadata/signature) -> rejected.
    raw = tmp_path / "raw.patch"
    raw.write_text(diff, encoding="utf-8")
    res = mod.verify_and_apply_file(raw, workdir, verify_cfg, ship_mod=ship)
    assert res["status"] == "rejected"
    assert "unverified" in res["detail"]

    # 2. Tampered diff with old sha -> rejected.
    tampered = tmp_path / "tampered.json"
    tampered.write_text(json.dumps({
        "id": "1",
        "patch": patch_id,
        "zone": 1,
        "round": 1,
        "sha256": sha,
        "diff": diff + "\n# injected\n",
    }), encoding="utf-8")
    res = mod.verify_and_apply_file(tampered, workdir, verify_cfg, ship_mod=ship)
    assert res["status"] == "rejected"
    assert res["detail"] == "hash mismatch"

    # 3. Forged signature using empty hmac_key -> rejected.
    fake_diff = diff + "\n# forged\n"
    fake_sha, fake_sig = _sign("2", fake_diff, 1, 1, "")
    forged = tmp_path / "forged.json"
    forged.write_text(json.dumps({
        "id": "2",
        "patch": "X1",
        "zone": 1,
        "round": 1,
        "sha256": fake_sha,
        "signature": fake_sig,
        "diff": fake_diff,
    }), encoding="utf-8")
    res = mod.verify_and_apply_file(forged, workdir, verify_cfg, ship_mod=ship)
    assert res["status"] == "rejected"
    assert "unverified" in res["detail"]

    # 4. Wrong zone -> rejected.
    wrong_zone = tmp_path / "wrong_zone.json"
    wrong_zone.write_text(json.dumps({
        "id": "3",
        "patch": patch_id,
        "zone": 3,
        "round": 1,
        "sha256": sha,
        "diff": diff,
    }), encoding="utf-8")
    res = mod.verify_and_apply_file(wrong_zone, workdir, verify_cfg, expected_zone=1, ship_mod=ship)
    assert res["status"] == "rejected"
    assert "zone mismatch" in res["detail"]

    # 5. Workdir stays completely clean after all rejections.
    status = subprocess.run(["git", "status", "--porcelain"], cwd=workdir, capture_output=True, text=True).stdout
    assert status == ""


def test_rejects_bad_signature_even_when_hmac_key_is_present(tmp_path: Path):
    mod = _load_module()
    workdir = _init_round_workdir(tmp_path, 1)
    _, diff = _first_sample_patch(1)
    custom_diff = diff + "\n# wildcard\n"
    sha, _bad = _sign("5", custom_diff, 1, 1, "wrong-key")
    bundle = tmp_path / "bad_sig.json"
    bundle.write_text(json.dumps({
        "id": "5",
        "patch": "W2",
        "zone": 1,
        "round": 1,
        "sha256": sha,
        "signature": "a" * 64,
        "diff": custom_diff,
    }), encoding="utf-8")
    verify_cfg = {"editable": ["orbitmart/billing.py"], "allowlist": {}, "hmac_key": "real-key"}
    res = mod.verify_and_apply_file(bundle, workdir, verify_cfg)
    assert res["status"] == "rejected"
    assert "neither on the allowlist" in res["detail"]
