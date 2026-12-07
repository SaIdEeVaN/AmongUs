"""Small pytest runner shared by the pack builder and the verifier.

The game server has its own hardened scorer (server/amongus/sandbox.py); this one only
runs trusted content (our own pools against our own mutations).
"""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

PYTEST_INI = "[pytest]\npythonpath = .\naddopts = -p no:cacheprovider --import-mode=importlib -q\n"


def clean_env():
    keep = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "LANG", "LC_ALL", "VIRTUAL_ENV")
    env = {key: value for key, value in os.environ.items() if key in keep}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONHASHSEED"] = "0"
    return env


def parse_junit(path):
    """JUnit xml -> {nodeid: passed}. Skipped counts as not passed."""
    results = {}
    path = Path(path)
    if not path.exists():
        return results
    for case in ET.parse(path).getroot().iter("testcase"):
        classname = case.get("classname") or ""
        name = case.get("name") or ""
        node = classname.replace(".", "/") + ".py::" + name if classname else name
        failed = case.find("failure") is not None or case.find("error") is not None
        skipped = case.find("skipped") is not None
        results[node] = not failed and not skipped
    return results


def run_tests(tree, targets=("tests", "hidden"), timeout=180):
    """Run pytest in `tree`; returns {nodeid: passed} for every test that ran.

    A module that fails to import is a collection error and its tests never run, so callers
    must treat a test missing from the result as failed (see `failed_ids`).
    """
    tree = Path(tree)
    junit = tree / ".junit.xml"
    if junit.exists():
        junit.unlink()
    existing = [t for t in targets if (tree / t.split("::")[0]).exists()]
    command = [sys.executable, "-m", "pytest", "--continue-on-collection-errors", "--junitxml", str(junit), *existing]
    subprocess.run(command, cwd=tree, env=clean_env(), capture_output=True, text=True, timeout=timeout)
    return parse_junit(junit)


def lint_warnings(tree):
    """Number of pyflakes findings in orbitmart/ (a syntax error counts as one)."""
    process = subprocess.run(
        [sys.executable, "-m", "pyflakes", "orbitmart"], cwd=tree, env=clean_env(), capture_output=True, text=True
    )
    return len([line for line in (process.stdout + process.stderr).splitlines() if line.strip()])


def failed_ids(known_ids, results):
    """Every known test that did not pass, including ones that never ran."""
    return {node for node in known_ids if not results.get(node, False)}
