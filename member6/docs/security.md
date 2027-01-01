# Security Architecture — Among Us Live (Member 6)

## Threat Model Principle
All uploaded participant code and USB submission folders are treated as **untrusted and potentially malicious**. Untrusted code must **never** execute inside the FastAPI API process or directly on a judge host machine.

## Implemented Controls (Phases 1–14)
- **No hardcoded secrets** anywhere in source, Compose files, or templates (`.env.example` leaves secrets blank).
- **Fail-fast environment guards** (`core/config.py`): staging/production refuse `DEBUG=true`, `AUTH_MODE=mock`, wildcard `*` CORS origins, and missing/short secrets (`< 32` chars); production refuses `INTEGRATION_MODE=mock` and individual mock adapters.
- **Correlation ID validation** (`X-Request-ID` allowlisted regex) preventing log injection; structured access logs omit query strings and scrub sensitive keys (`authorization`, `token`, `secret`, `password`, `pin`, `jwt`, `dsn`, `database_url`, `redis_url`) and `Bearer ...` substrings.
- **Defensive HTTP headers**: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cache-Control: no-store`, and strict API `Content-Security-Policy`.
- **Rate limiting** (`api/middleware.py:RateLimitMiddleware`): thread-safe sliding-window limits with separate API (`api_rate_limit_per_window=120/60s`) and upload (`upload_rate_limit_per_window=10/60s`) buckets, keyed by SHA-256 Bearer token fingerprint (preventing 75 teams behind one venue NAT from starving each other) falling back to client IP, bounded key table eviction (`4,096` keys), health probe exemptions, and RFC 7807 `429` + `Retry-After`. *(Single-process memory limiter; add Redis/gateway rate limiting for multi-replica deployments.)*
- **Body caps & streaming upload guard**: `MaxRequestBodySizeMiddleware` returns `413` on oversized `Content-Length`, and `_read_upload_bounded()` enforces the hard byte cap during streaming reads to defeat spoofed/chunked headers.
- **Strict ZIP & USB folder validation** (`zip_validator.py`, `manual_fallbacks.py`): compressed/uncompressed/ratio/entry caps, traversal/null/symlink/FIFO/setuid/dotfile rejection, case-insensitive collision checks, encrypted-entry refusal, and Member 5 allowlist enforcement.
- **Isolated Docker sandbox** (`sandbox/Dockerfile.runner`, `seccomp-sandbox.json`, `docker_runner.py`): non-root `65534:65534`, `--network=none`, `--ipc=none`, `--read-only`, `--cap-drop=ALL`, `no-new-privileges:true`, allowlist seccomp omitting `socket`/`connect`/`ptrace`/`mount`/`unshare`/`setns`/`bpf`/`io_uring_setup`, `--memory=256m --memory-swap=256m`, `--cpus=1.0`, `--pids-limit=128`, `noexec,nosuid,nodev` tmpfs, `--ulimit` caps, `20 s` wall-clock timeout + `docker kill` + `OOMKilled` inspect + guaranteed `docker rm -f`, zero host bind mounts, stripped CLI env, bounded `256 KB` stdout/stderr, and nonce-framed JSON (`INTEGRITY_ERROR` on tamper).
- **Append-only ledger & hash-chained audit trail**: DB triggers block `UPDATE`/`DELETE` on `score_transactions` and `audit_events`; every mutation requires a non-empty reason and idempotency key; `AuditService.verify_chain()` verifies SHA-256 linkage; `reverses_transaction_id` is rejected on non-reversal event types.
- **Anti-spoiler projections & CSV injection defense**: Public `/leaderboards/teams` and `/leaderboards/zones` structurally omit `role` fields; CSV exports neutralize leading `=`, `+`, `-`, `@`, `\t`, `\r` (preserving plain decimal literals); `score.py` refuses host execution when Docker is unavailable.
- **Verified online SQLite backups**: `db/backup.py` uses SQLite's online backup API, `PRAGMA integrity_check`, `0600` atomic writes, `.sha256` sidecars, symlink refusal, and retention pruning (see [disaster_recovery.md](disaster_recovery.md)).
- **Static & automated security gates**: `bandit`, Ruff `S` rules, `mypy --strict`, and `tests/security/test_security_and_reliability.py` (including automated unauthenticated-caller checks across all 22 protected live routes).

## API Endpoint Authorization Matrix (Live Routes)
| Endpoint | Allowed Roles | Notes |
| --- | --- | --- |
| `GET /health`, `/health/live`, `/health/ready`, `/api/v1/system/info` | Public | Non-sensitive status only; rate-limit exempt on `/health*` |
| `GET /api/v1/leaderboards/teams`, `/leaderboards/zones` | Public | Anti-spoiler DTO (zero `role` fields) |
| `POST /api/v1/submissions/upload` | Authenticated team / staff | Bounded streaming ZIP + `Idempotency-Key` + upload rate limit |
| `GET /api/v1/submissions/{id}`, `/jobs/{id}`, `POST .../cancel` | Owner team / staff | Ownership enforced |
| `POST /api/v1/rounds/{round_id}/ballots` | Active team | Server UTC `[27:30, 29:00)` window; rejects ejected/ghost |
| `POST /api/v1/rounds/{round_id}/tally` | `ADMIN`, `JUDGE`, `MODERATOR`, `SERVICE_INTERNAL` | Exact integer 1/3 floor; idempotent bonuses |
| `GET /api/v1/rounds/{round_id}/vote-result` | Staff (`ADMIN`, `JUDGE`, `MODERATOR`) | Zone-scoped for moderator |
| `POST /api/v1/moderator/rounds/{round_id}/ejection/confirm` | `ADMIN`, zone `MODERATOR` | Mandatory reason on reject |
| `GET /api/v1/leaderboards/teams/revealed` | `ADMIN`, `JUDGE` | Finale role reveal |
| `GET /api/v1/prizes`, `/prizes/export.csv`, `/certificates`, `/certificates/export.csv` | `ADMIN`, `JUDGE` | Reveals Impostor share & Best Detective; CSV exports audited |
| `POST /api/v1/judge/tie-breaks/resolve` | `ADMIN`, `JUDGE` | Equal-points guard, mandatory reason, idempotent |
| `POST /api/v1/ledger/transactions` | `ADMIN`, `JUDGE`, `SERVICE_INTERNAL` | Event-type RBAC enforced in `LedgerService` |
| `POST /api/v1/judge/strategy-scores`, `/judge/overrides/tests` | `ADMIN`, `JUDGE` | Max `10.00`/game strategy cap; idempotent override |
| `POST /api/v1/admin/ledger/role-leak-void` | `ADMIN` only | `JUDGE` rejected with `403` |
| `GET /api/v1/admin/audit-events` | `ADMIN`, `JUDGE` | Append-only hash-chained audit trail |
| `POST /api/v1/admin/votes/import-forms-csv`, `GET /api/v1/admin/votes/export.csv` | `ADMIN`, `JUDGE`, zone `MODERATOR` | Atomic validation; post-tally `409` guard |
| `GET /api/v1/admin/queue/metrics` | `ADMIN`, `JUDGE`, `MODERATOR` | Backpressure monitoring |

## Honest Boundary: Docker Alone Is Not Enough
Containers share the host Linux kernel. For live events:
- Run scoring workers on a **dedicated isolated VM / bare-metal host** separate from API, DB, auth secrets, and organizer laptops.
- Prefer **gVisor (`runsc`)** or **Kata Containers / Firecracker microVMs** where supported by host hardware/kernel.
- Use rootless Docker (or `userns-remap`), AppArmor/SELinux enforcing, patched LTS kernel, disk quotas, and host-level egress firewall rules.
- Residual risks documented:
  - Kernel 0-day container escape risk on shared-kernel hosts.
  - In-process Python test inspection if student code shares the `pytest` interpreter (mitigated with immutable `/harness/run_tests.py`, post-copy test overlay, and nonce-framed JSON integrity detection).
  - Timing jitter near the `20 s` timeout on contended hardware.
  - In-memory rate limiter scope is per API process (pair with Redis or reverse-proxy limits for horizontal multi-replica scaling).
  - Live Docker container security probes (`-m docker`) require a Docker-enabled worker host (`permission denied` on `/var/run/docker.sock` in this dev environment).
