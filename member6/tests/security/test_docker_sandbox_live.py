"""Live Docker container isolation tests (run ONLY on a Docker-enabled worker host).

Execute with:
    pytest -m docker tests/security/test_docker_sandbox_live.py
Automatically skipped when the Docker daemon is unreachable or permission-denied.
"""

from __future__ import annotations

import io
import shutil
import subprocess
import zipfile

import pytest

from amongus_m6.domain.enums import TestOutcome
from amongus_m6.sandbox import (
    DockerSandboxRunner,
    SandboxExecutionStatus,
    SandboxLimits,
    build_sandbox_bundle,
    generate_result_nonce,
)

pytestmark = pytest.mark.docker


def _docker_available() -> bool:
    docker_bin = shutil.which("docker")
    if not docker_bin:
        return False
    probe = subprocess.run(  # noqa: S603
        [docker_bin, "info"],
        capture_output=True,
        timeout=5,
        check=False,
    )
    return probe.returncode == 0


def _image_available(image: str) -> bool:
    docker_bin = shutil.which("docker")
    if not docker_bin:
        return False
    probe = subprocess.run(  # noqa: S603
        [docker_bin, "image", "inspect", image],
        capture_output=True,
        timeout=5,
        check=False,
    )
    return probe.returncode == 0


_IMAGE = "amongus-m6-runner:local"


def _zip_source(code: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("orbit_mart/app.py", code)
    return buf.getvalue()


@pytest.fixture
def live_runner() -> DockerSandboxRunner:
    if not _docker_available():
        pytest.skip("Docker daemon unreachable or permission denied in this environment")
    if not _image_available(_IMAGE):
        pytest.skip(f"Sandbox image '{_IMAGE}' not built yet")
    return DockerSandboxRunner(image=_IMAGE, limits=SandboxLimits(timeout_seconds=20))


def test_live_normal_tests_execute(live_runner: DockerSandboxRunner) -> None:
    nonce = generate_result_nonce()
    bundle = build_sandbox_bundle(
        archive_bytes=_zip_source(b"def add(a, b): return a + b\n"),
        allowlist_paths=("orbit_mart/app.py",),
        pristine_tests={
            "test_app.py": (
                b"from orbit_mart.app import add\ndef test_add(): assert add(2, 3) == 5\n"
            )
        },
        result_nonce=nonce,
    )
    res = live_runner.execute_bundle(bundle, result_nonce=nonce)
    assert res.status == SandboxExecutionStatus.COMPLETED
    assert res.cleanup_succeeded is True
    assert res.outcomes[0].outcome == TestOutcome.PASSED


def test_live_infinite_loop_times_out_and_cleans_up(live_runner: DockerSandboxRunner) -> None:
    nonce = generate_result_nonce()
    bundle = build_sandbox_bundle(
        archive_bytes=_zip_source(b"def spin():\n    while True: pass\n"),
        allowlist_paths=("orbit_mart/app.py",),
        pristine_tests={"test_spin.py": b"from orbit_mart.app import spin\ndef test_s(): spin()\n"},
        result_nonce=nonce,
    )
    res = live_runner.execute_bundle(bundle, result_nonce=nonce)
    assert res.status == SandboxExecutionStatus.TIMEOUT
    assert res.cleanup_succeeded is True


def test_live_memory_exhaustion_contained(live_runner: DockerSandboxRunner) -> None:
    nonce = generate_result_nonce()
    bundle = build_sandbox_bundle(
        archive_bytes=_zip_source(b"def eat(): return bytearray(400 * 1024 * 1024)\n"),
        allowlist_paths=("orbit_mart/app.py",),
        pristine_tests={"test_mem.py": b"from orbit_mart.app import eat\ndef test_m(): eat()\n"},
        result_nonce=nonce,
    )
    res = live_runner.execute_bundle(bundle, result_nonce=nonce)
    assert res.status in (SandboxExecutionStatus.OOM_KILLED, SandboxExecutionStatus.COMPLETED)
    assert res.cleanup_succeeded is True


def test_live_network_and_host_files_blocked(live_runner: DockerSandboxRunner) -> None:
    nonce = generate_result_nonce()
    test_code = b"""
import os, socket

def test_no_network():
    try:
        s = socket.create_connection(("1.1.1.1", 53), timeout=1)
        s.close()
        raise AssertionError("network should be blocked")
    except OSError:
        pass

def test_no_docker_socket_or_host_shadow():
    assert not os.path.exists("/var/run/docker.sock")
    assert os.geteuid() == 65534
"""
    bundle = build_sandbox_bundle(
        archive_bytes=_zip_source(b"x = 1\n"),
        allowlist_paths=("orbit_mart/app.py",),
        pristine_tests={"test_iso.py": test_code},
        result_nonce=nonce,
    )
    res = live_runner.execute_bundle(bundle, result_nonce=nonce)
    assert res.status == SandboxExecutionStatus.COMPLETED
    assert all(o.outcome == TestOutcome.PASSED for o in res.outcomes)
    assert res.cleanup_succeeded is True
