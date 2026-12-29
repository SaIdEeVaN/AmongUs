"""Unit tests verifying DockerSandboxRunner security flags, timeouts, OOM, and cleanup."""

from __future__ import annotations

import io
import json
import subprocess
import zipfile
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from amongus_m6.domain.enums import TestOutcome
from amongus_m6.sandbox import (
    DockerSandboxRunner,
    SandboxBundle,
    SandboxExecutionStatus,
    SandboxLimits,
    build_sandbox_bundle,
)
from amongus_m6.sandbox.docker_runner import _sanitized_cli_env

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.unit


def _sample_bundle(nonce: str = "a" * 32) -> SandboxBundle:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("orbit_mart/billing.py", b"def f(): return 1\n")
    return build_sandbox_bundle(
        archive_bytes=buf.getvalue(),
        allowlist_paths=("orbit_mart/billing.py",),
        pristine_tests={"test_f.py": b"def test_f(): assert True\n"},
        result_nonce=nonce,
    )


def _make_runner(tmp_path: Path) -> DockerSandboxRunner:
    seccomp = tmp_path / "seccomp.json"
    seccomp.write_text('{"defaultAction":"SCMP_ACT_ERRNO"}', encoding="utf-8")
    return DockerSandboxRunner(
        image="amongus-m6-runner:test",
        limits=SandboxLimits(
            memory_limit="256m",
            cpu_limit=1.0,
            pids_limit=128,
            timeout_seconds=20,
            max_output_bytes=1024,
        ),
        seccomp_profile_path=seccomp,
        docker_binary="/usr/bin/docker",
    )


class _FakeStdin:
    def write(self, _data: bytes) -> int:
        return len(_data)

    def flush(self) -> None:
        return None

    def close(self) -> None:
        return None


class _FakePopen:
    def __init__(
        self,
        *,
        stdout_data: bytes = b"",
        stderr_data: bytes = b"",
        return_code: int = 0,
        raise_timeout: bool = False,
    ) -> None:
        self.stdin = _FakeStdin()
        self.stdout = io.BytesIO(stdout_data)
        self.stderr = io.BytesIO(stderr_data)
        self._return_code = return_code
        self._raise_timeout = raise_timeout
        self.killed = False

    def wait(self, timeout: float | None = None) -> int:
        if self._raise_timeout:
            self._raise_timeout = False
            raise subprocess.TimeoutExpired(cmd="docker", timeout=timeout or 20)
        return self._return_code

    def kill(self) -> None:
        self.killed = True

    def poll(self) -> int | None:
        return None if self.killed else self._return_code


def test_build_run_argv_enforces_all_hardening_controls(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    argv = runner.build_run_argv(container_name="amongus-sbx-test123")
    joined = " ".join(argv)

    for required in (
        "--network=none",
        "--ipc=none",
        "--read-only",
        "--user=65534:65534",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--security-opt=seccomp=",
        "--memory=256m",
        "--memory-swap=256m",
        "--cpus=1.0",
        "--pids-limit=128",
        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m",
        "--tmpfs=/work:rw,noexec,nosuid,nodev,size=64m",
        "--ulimit=core=0",
        "--log-driver=none",
    ):
        assert required in joined, f"Missing required hardening flag: {required}"

    for forbidden in ("-v ", "--volume", "--mount", "--privileged", "docker.sock", "--net=host"):
        assert forbidden not in joined


def test_sanitized_cli_env_strips_secrets() -> None:
    env = _sanitized_cli_env(
        {
            "PATH": "/usr/bin",
            "DATABASE_URL": "postgresql://secret",
            "JWT_SECRET_KEY": "super-secret",
            "INTERNAL_SERVICE_TOKEN": "tok-secret",
            "DOCKER_HOST": "unix:///run/user/1000/docker.sock",
        }
    )
    assert env == {"PATH": "/usr/bin", "DOCKER_HOST": "unix:///run/user/1000/docker.sock"}


def test_normal_execution_parses_framed_outcomes_and_cleans_up(tmp_path: Path) -> None:
    nonce = "b" * 32
    packet = json.dumps(
        {
            "exit_code": 0,
            "duration_ms": 120,
            "outcomes": [{"test_id": "test_f.py::test_f", "outcome": "passed", "duration_ms": 12}],
        }
    )
    stdout = f"noise\n__AMONGUS_RESULT_START__:{nonce}\n{packet}\n__AMONGUS_RESULT_END__:{nonce}\n"
    fake = _FakePopen(stdout_data=stdout.encode("utf-8"), return_code=0)
    commands_seen: list[list[str]] = []

    def _fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        commands_seen.append(cmd)
        if cmd[1] == "inspect":
            return subprocess.CompletedProcess(cmd, 0, stdout="false\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    runner = _make_runner(tmp_path)
    with (
        patch("amongus_m6.sandbox.docker_runner.subprocess.Popen", return_value=fake),
        patch("amongus_m6.sandbox.docker_runner.subprocess.run", side_effect=_fake_run),
    ):
        res = runner.execute_bundle(_sample_bundle(nonce), result_nonce=nonce)

    assert res.status == SandboxExecutionStatus.COMPLETED
    assert res.cleanup_succeeded is True
    assert len(res.outcomes) == 1
    assert res.outcomes[0].outcome == TestOutcome.PASSED
    assert any(cmd[1] == "rm" and "-f" in cmd for cmd in commands_seen)


def test_timeout_kills_and_cleans_up_container(tmp_path: Path) -> None:
    fake = _FakePopen(raise_timeout=True)
    commands_seen: list[list[str]] = []

    def _fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        commands_seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="false\n", stderr="")

    runner = _make_runner(tmp_path)
    with (
        patch("amongus_m6.sandbox.docker_runner.subprocess.Popen", return_value=fake),
        patch("amongus_m6.sandbox.docker_runner.subprocess.run", side_effect=_fake_run),
    ):
        res = runner.execute_bundle(_sample_bundle(), result_nonce="a" * 32)

    assert res.status == SandboxExecutionStatus.TIMEOUT
    assert res.timed_out is True
    assert fake.killed is True
    assert any(cmd[1] == "kill" for cmd in commands_seen)
    assert any(cmd[1] == "rm" and "-f" in cmd for cmd in commands_seen)


def test_oom_kill_detected_and_cleaned_up(tmp_path: Path) -> None:
    fake = _FakePopen(return_code=137)

    def _fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        out = "true\n" if cmd[1] == "inspect" else ""
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    runner = _make_runner(tmp_path)
    with (
        patch("amongus_m6.sandbox.docker_runner.subprocess.Popen", return_value=fake),
        patch("amongus_m6.sandbox.docker_runner.subprocess.run", side_effect=_fake_run),
    ):
        res = runner.execute_bundle(_sample_bundle(), result_nonce="a" * 32)

    assert res.status == SandboxExecutionStatus.OOM_KILLED
    assert res.oom_killed is True
    assert res.cleanup_succeeded is True


def test_missing_or_forged_nonce_returns_integrity_error_and_truncates_output(
    tmp_path: Path,
) -> None:
    flood = b"X" * 5000
    fake = _FakePopen(stdout_data=flood, stderr_data=flood, return_code=0)

    def _fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout="false\n", stderr="")

    runner = _make_runner(tmp_path)
    with (
        patch("amongus_m6.sandbox.docker_runner.subprocess.Popen", return_value=fake),
        patch("amongus_m6.sandbox.docker_runner.subprocess.run", side_effect=_fake_run),
    ):
        res = runner.execute_bundle(_sample_bundle(), result_nonce="a" * 32)

    assert res.status == SandboxExecutionStatus.INTEGRITY_ERROR
    assert res.stdout_truncated is True
    assert res.stderr_truncated is True
    assert len(res.stdout) == 1024
    assert len(res.stderr) == 1024
    assert res.outcomes == ()
