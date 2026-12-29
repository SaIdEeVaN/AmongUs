# Sandbox Assets (Phase 7)

Untrusted-code execution boundary for Member 6's isolated worker plane:
- `Dockerfile.runner`: minimal `python:3.12-slim` image with `pytest==8.4.2` and `pytest-timeout==2.3.1` only, running as non-root UID/GID `65534:65534`. Pin the base image by SHA-256 digest before the live event.
- `harness/run_tests.py`: immutable read-only (`0444`, owned `0:0`) runner that extracts the validated stdin tar bundle into `/work` tmpfs and emits one nonce-framed JSON result packet.
- `security/seccomp-sandbox.json`: allowlist-based (`SCMP_ACT_ERRNO`) seccomp profile omitting `socket`, `ptrace`, `mount`, `unshare`, `setns`, `bpf`, `io_uring_setup`, `kexec_load`, and module syscalls.

## Build Runner Image (on dedicated sandbox host)
```bash
docker build -f sandbox/Dockerfile.runner -t amongus-m6-runner:local sandbox/
```

## Run Live Container Security Tests (only on a Docker-enabled worker host)
```bash
.venv/bin/pytest -m docker tests/security/test_docker_sandbox_live.py
```

Docker alone does **not** eliminate kernel escape risk — see [../docs/security.md](../docs/security.md).
