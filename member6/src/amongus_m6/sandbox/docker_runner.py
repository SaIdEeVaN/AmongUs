"""Hardened Docker sandbox runner (worker plane ONLY — never called in API process).

Enforces defense-in-depth on every single test run:
- Dedicated non-root UID/GID (`65534:65534`)
- `--network=none` and `--ipc=none`
- `--read-only` root filesystem + bounded `noexec,nosuid,nodev` tmpfs for `/tmp` and `/work`
- `--cap-drop=ALL`
- `--security-opt=no-new-privileges:true`
- `--security-opt=seccomp=<allowlist-profile>`
- `--memory=256m --memory-swap=256m` (no swap escape)
- `--cpus=1.0`, `--pids-limit=128`, `--ulimit nofile/core/fsize`
- Hard wall-clock timeout (default 20 s) + `docker kill` + OOM check + forced `docker rm -f`
- Zero host bind mounts (`-v`/`--mount` forbidden); tar bundle streamed over stdin
- Zero host secrets passed to Docker CLI environment or container `-e`
- Bounded stdout/stderr capture preventing worker host OOM from print-flood attacks

Docker alone does NOT eliminate Linux kernel escape risk — run workers on a dedicated,
hardened VM (ideally with gVisor `runsc` or Kata Containers / Firecracker microVMs).
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess  # nosec B404
import threading
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from amongus_m6.domain.enums import TestOutcome
from amongus_m6.sandbox.models import (
    SandboxExecutionResult,
    SandboxExecutionStatus,
    SandboxLimits,
    SandboxTestCaseOutcome,
)
from amongus_m6.sandbox.port import SandboxHealth

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import IO

    from amongus_m6.sandbox.bundle_builder import SandboxBundle

_RESULT_START_PREFIX = "__AMONGUS_RESULT_START__"
_RESULT_END_PREFIX = "__AMONGUS_RESULT_END__"
_DEFAULT_SECCOMP_PATH = (
    Path(__file__).resolve().parents[3] / "sandbox" / "security" / "seccomp-sandbox.json"
)
_ALLOWED_CLI_ENV_KEYS = ("PATH", "HOME", "DOCKER_HOST", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH")
_VALID_OUTCOMES = {item.value: item for item in TestOutcome}


def _sanitized_cli_env(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Pass only minimal Docker-client variables; strip DB, JWT, and service secrets."""
    source = os.environ if environ is None else environ
    cleaned = {key: source[key] for key in _ALLOWED_CLI_ENV_KEYS if key in source}
    cleaned.setdefault("PATH", "/usr/bin:/bin")
    return cleaned


def _read_stream_bounded(stream: IO[bytes] | None, max_bytes: int, sink: list[object]) -> None:
    if stream is None:
        sink.extend([b"", False])
        return
    collected = bytearray()
    truncated = False
    try:
        while True:
            chunk = stream.read(16 * 1024)
            if not chunk:
                break
            remaining = max_bytes - len(collected)
            if remaining > 0:
                collected.extend(chunk[:remaining])
            if len(chunk) > remaining:
                truncated = True
    finally:
        stream.close()
    sink.extend([bytes(collected), truncated])


def _parse_harness_packet(
    stdout_text: str,
    nonce: str,
) -> tuple[bool, tuple[SandboxTestCaseOutcome, ...]]:
    start_marker = f"{_RESULT_START_PREFIX}:{nonce}"
    end_marker = f"{_RESULT_END_PREFIX}:{nonce}"
    start_idx = stdout_text.rfind(start_marker)
    end_idx = stdout_text.rfind(end_marker)
    if start_idx == -1 or end_idx == -1 or end_idx <= start_idx:
        return False, ()
    raw_json = stdout_text[start_idx + len(start_marker) : end_idx].strip()
    try:
        payload = json.loads(raw_json)
    except json.JSONDecodeError:
        return False, ()
    if not isinstance(payload, dict) or not isinstance(payload.get("outcomes"), list):
        return False, ()

    parsed: list[SandboxTestCaseOutcome] = []
    for entry in payload["outcomes"]:
        if not isinstance(entry, dict):
            return False, ()
        test_id = str(entry.get("test_id", "")).strip()
        raw_outcome = str(entry.get("outcome", "")).strip()
        if not test_id or raw_outcome not in _VALID_OUTCOMES:
            return False, ()
        duration_ms = max(0, int(entry.get("duration_ms", 0)))
        parsed.append(
            SandboxTestCaseOutcome(
                test_id=test_id,
                outcome=_VALID_OUTCOMES[raw_outcome],
                duration_ms=duration_ms,
            )
        )
    return True, tuple(parsed)


class DockerSandboxRunner:
    """Executes validated SandboxBundles inside hardened ephemeral Docker containers."""

    def __init__(
        self,
        *,
        image: str,
        limits: SandboxLimits | None = None,
        seccomp_profile_path: Path | str | None = None,
        docker_binary: str | None = None,
        runtime: str | None = None,
    ) -> None:
        if not image or any(ch.isspace() for ch in image):
            raise ValueError("Sandbox image reference must be non-empty and contain no whitespace")
        self._image = image
        self._limits = limits or SandboxLimits()
        self._seccomp_path = Path(seccomp_profile_path or _DEFAULT_SECCOMP_PATH).resolve()
        if not self._seccomp_path.is_file():
            raise FileNotFoundError(f"Seccomp profile not found: {self._seccomp_path}")
        resolved_bin = docker_binary or shutil.which("docker")
        if not resolved_bin:
            raise FileNotFoundError("docker CLI binary not found on PATH")
        self._docker_bin = resolved_bin
        self._runtime = runtime

    def build_run_argv(self, *, container_name: str) -> list[str]:
        """Build the immutable hardened `docker run` argv (zero bind mounts, zero secrets)."""
        argv = [
            self._docker_bin,
            "run",
            "--interactive",
            f"--name={container_name}",
            "--network=none",
            "--ipc=none",
            "--read-only",
            "--user=65534:65534",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            f"--security-opt=seccomp={self._seccomp_path}",
            f"--memory={self._limits.memory_limit}",
            f"--memory-swap={self._limits.memory_limit}",
            f"--cpus={self._limits.cpu_limit}",
            f"--pids-limit={self._limits.pids_limit}",
            f"--tmpfs=/tmp:rw,noexec,nosuid,nodev,size={self._limits.tmpfs_size}",
            f"--tmpfs=/work:rw,noexec,nosuid,nodev,size={self._limits.tmpfs_size}",
            f"--ulimit=nofile={self._limits.nofile_limit}:{self._limits.nofile_limit}",
            "--ulimit=core=0",
            f"--ulimit=fsize={self._limits.fsize_limit_bytes}:{self._limits.fsize_limit_bytes}",
            "--env=PYTHONDONTWRITEBYTECODE=1",
            "--env=PYTHONNOUSERSITE=1",
            "--env=HOME=/tmp",
            "--log-driver=none",
        ]
        if self._runtime:
            argv.append(f"--runtime={self._runtime}")
        argv.append(self._image)
        return argv

    def health_check(self) -> SandboxHealth:
        """Check Docker daemon reachability without executing untrusted code."""
        try:
            proc = subprocess.run(  # noqa: S603  # nosec B603
                [self._docker_bin, "info", "--format", "{{.ServerVersion}}"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                env=_sanitized_cli_env(),
            )
            ok = proc.returncode == 0
            detail = (
                f"Docker daemon reachable (runtime={self._runtime or 'runc'})"
                if ok
                else "Docker daemon unreachable or permission denied"
            )
            return SandboxHealth(
                enabled=True,
                runtime=self._runtime or "docker",
                reachable=ok,
                detail=detail,
            )
        except Exception:
            return SandboxHealth(
                enabled=True,
                runtime=self._runtime or "docker",
                reachable=False,
                detail="Docker daemon check failed",
            )

    def _inspect_oom_killed(self, container_name: str, env: dict[str, str]) -> bool:
        try:
            proc = subprocess.run(  # noqa: S603  # nosec B603
                [self._docker_bin, "inspect", "--format", "{{.State.OOMKilled}}", container_name],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                env=env,
            )
            return proc.returncode == 0 and proc.stdout.strip().lower() == "true"
        except Exception:
            return False

    def _force_remove_container(self, container_name: str, env: dict[str, str]) -> bool:
        try:
            proc = subprocess.run(  # noqa: S603  # nosec B603
                [self._docker_bin, "rm", "-f", container_name],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
                env=env,
            )
            return proc.returncode == 0 or "No such container" in proc.stderr
        except Exception:
            return False

    def _kill_container(self, container_name: str, env: dict[str, str]) -> None:
        try:
            subprocess.run(  # noqa: S603  # nosec B603
                [self._docker_bin, "kill", container_name],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                env=env,
            )
        except Exception:
            return

    def execute_bundle(
        self,
        bundle: SandboxBundle,
        *,
        result_nonce: str,
    ) -> SandboxExecutionResult:
        """Run one validated tar bundle in a fresh ephemeral container with guaranteed cleanup."""
        container_name = f"amongus-sbx-{uuid.uuid4().hex[:16]}"
        argv = self.build_run_argv(container_name=container_name)
        env = _sanitized_cli_env()

        stdout_sink: list[object] = []
        stderr_sink: list[object] = []
        timed_out = False
        oom_killed = False
        exit_code: int | None = None
        cleanup_ok = False
        start = time.monotonic()

        proc: subprocess.Popen[bytes] | None = None
        stdout_thread: threading.Thread | None = None
        stderr_thread: threading.Thread | None = None
        try:
            proc = subprocess.Popen(  # noqa: S603  # nosec B603
                argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
            )
            stdout_thread = threading.Thread(
                target=_read_stream_bounded,
                args=(proc.stdout, self._limits.max_output_bytes, stdout_sink),
                daemon=True,
            )
            stderr_thread = threading.Thread(
                target=_read_stream_bounded,
                args=(proc.stderr, self._limits.max_output_bytes, stderr_sink),
                daemon=True,
            )
            stdout_thread.start()
            stderr_thread.start()

            if proc.stdin is not None:
                try:
                    proc.stdin.write(bundle.tar_bytes)
                    proc.stdin.flush()
                except BrokenPipeError:
                    pass
                finally:
                    proc.stdin.close()

            try:
                exit_code = proc.wait(timeout=self._limits.timeout_seconds)
            except subprocess.TimeoutExpired:
                timed_out = True
                self._kill_container(container_name, env)
                proc.kill()
                try:
                    exit_code = proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    exit_code = None

            if stdout_thread is not None:
                stdout_thread.join(timeout=5)
            if stderr_thread is not None:
                stderr_thread.join(timeout=5)

            oom_killed = self._inspect_oom_killed(container_name, env)
        except Exception:
            if proc is not None and proc.poll() is None:
                self._kill_container(container_name, env)
                proc.kill()
            duration_ms = round((time.monotonic() - start) * 1000.0)
            cleanup_ok = self._force_remove_container(container_name, env)
            return SandboxExecutionResult(
                status=SandboxExecutionStatus.INFRA_ERROR,
                exit_code=exit_code,
                timed_out=timed_out,
                oom_killed=oom_killed,
                duration_ms=max(0, duration_ms),
                stdout="",
                stderr="Sandbox execution encountered an infrastructure error.",
                stdout_truncated=False,
                stderr_truncated=False,
                outcomes=(),
                container_name=container_name,
                cleanup_succeeded=cleanup_ok,
                bundle_sha256=bundle.bundle_sha256,
            )
        finally:
            cleanup_ok = self._force_remove_container(container_name, env)

        duration_ms = round((time.monotonic() - start) * 1000.0)
        stdout_bytes = (
            stdout_sink[0] if len(stdout_sink) >= 1 and isinstance(stdout_sink[0], bytes) else b""
        )
        stdout_trunc = bool(stdout_sink[1]) if len(stdout_sink) >= 2 else False
        stderr_bytes = (
            stderr_sink[0] if len(stderr_sink) >= 1 and isinstance(stderr_sink[0], bytes) else b""
        )
        stderr_trunc = bool(stderr_sink[1]) if len(stderr_sink) >= 2 else False

        stdout_text = stdout_bytes.decode("utf-8", errors="replace")
        stderr_text = stderr_bytes.decode("utf-8", errors="replace")

        if timed_out:
            exec_status = SandboxExecutionStatus.TIMEOUT
            outcomes: tuple[SandboxTestCaseOutcome, ...] = ()
        elif oom_killed or exit_code == 137:
            exec_status = SandboxExecutionStatus.OOM_KILLED
            outcomes = ()
        else:
            packet_ok, outcomes = _parse_harness_packet(stdout_text, result_nonce)
            if not packet_ok:
                exec_status = SandboxExecutionStatus.INTEGRITY_ERROR
            elif exit_code in (0, 1, 5):  # pytest pass / fail / no-tests-collected
                exec_status = SandboxExecutionStatus.COMPLETED
            else:
                exec_status = SandboxExecutionStatus.INFRA_ERROR

        return SandboxExecutionResult(
            status=exec_status,
            exit_code=exit_code,
            timed_out=timed_out,
            oom_killed=oom_killed,
            duration_ms=max(0, duration_ms),
            stdout=stdout_text,
            stderr=stderr_text,
            stdout_truncated=stdout_trunc,
            stderr_truncated=stderr_trunc,
            outcomes=outcomes,
            container_name=container_name,
            cleanup_succeeded=cleanup_ok,
            bundle_sha256=bundle.bundle_sha256,
        )


def generate_result_nonce() -> str:
    """Generate a fresh cryptographically random nonce for framing harness output."""
    return secrets.token_hex(16)
