"""Static security validation of seccomp profile, sandbox Dockerfile, and prod topology."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_seccomp_profile_is_strict_allowlist_without_dangerous_syscalls() -> None:
    profile_path = _REPO_ROOT / "sandbox" / "security" / "seccomp-sandbox.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8"))

    assert profile["defaultAction"] == "SCMP_ACT_ERRNO"
    allowed: set[str] = set()
    for rule in profile["syscalls"]:
        if rule["action"] == "SCMP_ACT_ALLOW":
            allowed.update(rule["names"])

    forbidden = {
        "socket",
        "connect",
        "bind",
        "listen",
        "accept",
        "accept4",
        "ptrace",
        "mount",
        "umount",
        "umount2",
        "pivot_root",
        "chroot",
        "unshare",
        "setns",
        "bpf",
        "kexec_load",
        "kexec_file_load",
        "init_module",
        "finit_module",
        "delete_module",
        "reboot",
        "swapon",
        "swapoff",
        "io_uring_setup",
        "io_uring_enter",
        "perf_event_open",
        "userfaultfd",
        "keyctl",
        "add_key",
        "request_key",
    }
    overlap = allowed & forbidden
    assert not overlap, f"Dangerous syscalls allowed in seccomp profile: {sorted(overlap)}"


def test_sandbox_dockerfile_is_minimal_and_non_root() -> None:
    raw_lines = (
        (_REPO_ROOT / "sandbox" / "Dockerfile.runner").read_text(encoding="utf-8").splitlines()
    )
    code = "\n".join(line for line in raw_lines if not line.lstrip().startswith("#"))
    assert "FROM python:3.12-slim" in code
    assert "USER 65534:65534" in code
    assert "pytest==" in code
    assert "pytest-timeout==" in code
    assert "chmod 0444 /harness/run_tests.py" in code
    assert 'ENTRYPOINT ["python", "-I", "/harness/run_tests.py"]' in code
    for forbidden_pkg in ("fastapi", "sqlalchemy", "redis", "docker.sock", "curl ", "wget "):
        assert forbidden_pkg not in code.lower()


def test_compose_files_never_mount_docker_socket_on_api() -> None:
    for name in ("docker-compose.yml", "docker-compose.prod.example.yml"):
        text = (_REPO_ROOT / name).read_text(encoding="utf-8")
        assert "/var/run/docker.sock" not in text
        assert "privileged: true" not in text
