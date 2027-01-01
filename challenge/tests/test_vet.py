from server.amongus.rules.vet import vet_diff

EDITABLE = [
    "orbitmart/accounts.py",
    "orbitmart/inventory.py",
    "orbitmart/shipping.py",
    "orbitmart/billing.py",
    "orbitmart/reports.py",
]


def patch(path="orbitmart/accounts.py", body="+    return True"):
    return "--- a/{0}\n+++ b/{0}\n@@ -1,1 +1,2 @@\n-    return False\n{1}\n".format(path, body)


def test_vet_accepts_small_edit_in_allowlist():
    report = vet_diff(patch(), EDITABLE, max_lines=15)
    assert report["ok"]
    assert report["files"] == ["orbitmart/accounts.py"]


def test_vet_rejects_file_outside_allowlist():
    report = vet_diff(patch("README.md"), EDITABLE, max_lines=15)
    assert not report["ok"]
    assert any("not an editable file" in reason for reason in report["reasons"])


def test_vet_rejects_blocked_import():
    report = vet_diff(patch(body="+import subprocess"), EDITABLE, max_lines=15)
    assert not report["ok"]
    assert any("blocked import" in reason for reason in report["reasons"])


def test_vet_rejects_more_than_fifteen_changed_lines():
    body = "\n".join("+    value_%d = %d" % (i, i) for i in range(16))
    report = vet_diff(patch(body=body), EDITABLE, max_lines=15)
    assert not report["ok"]
    assert any("limit is 15" in reason for reason in report["reasons"])


def test_dynamic_vet_detects_a_catalogue_patch():
    from challenge.vet import vet_patch
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    diff = (root / "pack/patches/R5/S5-01.diff").read_text(encoding="utf-8")
    report = vet_patch(5, diff, root / "pack")
    assert report["ok"]
    assert report["detectors"]
