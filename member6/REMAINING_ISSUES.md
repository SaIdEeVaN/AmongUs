# Remaining Issues & Open Risks — Member 6 (Post-Remediation)

Ordered strictly by severity and live-event impact.

---

## Critical / Blocking for Live Production
1. **Docker sandbox never executed live in this environment.**
   - *Evidence:* `/var/run/docker.sock` absent; all `4` live tests in `tests/security/test_docker_sandbox_live.py` remain skipped.
   - *Required action:* Build `sandbox/Dockerfile.runner` and run `pytest -m docker` on a dedicated hardened Linux worker host (ideally gVisor `runsc` or Kata microVMs) to verify real network drop, OOM kill, PID limit, `20 s` timeout, seccomp blocking, and container cleanup.
2. **PostgreSQL 16 + multi-worker (`uvicorn --workers 4`) never executed live.**
   - *Evidence:* No PostgreSQL server installed locally. Offline DDL (`11` tables, `3` append-only trigger functions) and `FOR UPDATE SKIP LOCKED` SQL compilation on both `claim_next_job()` and `recover_expired_leases()` are verified, **not** live execution. Single-process SQLite WAL (`synchronous=FULL`) previously hit `p95 = 4.57–6.03 s` under heavy `150`-user upload burst contention.
   - *Required action:* Run Alembic `upgrade head`, multi-worker `SKIP LOCKED` concurrency tests, and `load_tests/locustfile.py` against PostgreSQL 16 + `RATE_LIMIT_BACKEND=external_gateway` + `API_WORKER_COUNT=4` on event hardware.
3. **All sibling member integrations (Members 1–5, 7, 8) are mock-only.**
   - *Evidence:* `src/amongus_m6/integrations/http/__init__.py` is empty; `5` webhook/intake endpoints remain provisional `501` (`/internal/rounds/start`, `/internal/rounds/{round_id}/end`, `/internal/sabotages`, `/submissions`, `/reactor-checks`).
   - *Required action:* Complete [INTEGRATION_PENDING.md](INTEGRATION_PENDING.md) once peer contracts freeze.
4. **Unresolved specification ambiguities (`docs/ambiguities.md`).**
   - Prize amounts & currency for `S >= 60%` and `20% <= S < 60%` remain `None` (never invented).
   - Reactor `+10` vs Module 2 `+15/+5` stacking, survival-share denominator, Ghost/Impostor bonus scope, `TOP_TEAM_IN_ZONE` Impostor eligibility, and `"best Detective"` rule require committee sign-off.

## High Priority
5. **External gateway / shared rate limiter required before running `API_WORKER_COUNT > 1`.**
   - *Current state:* Startup invariant in `Settings` now **fails fast** if `RATE_LIMIT_ENABLED=true`, `RATE_LIMIT_BACKEND=memory`, and `API_WORKER_COUNT > 1`, enforcing single-process deployment until an edge proxy (Nginx/Caddy/Envoy) or shared limiter is deployed with `RATE_LIMIT_BACKEND=external_gateway`.
6. **`total_survival_share` tie-break metric is not yet persisted structurally.**
   - *Current state:* `services/metrics_service.py` now loads persisted `round_5_hidden_tests_passed` (honoring judge overrides via `round_port` metadata), unreversed paid `hint_tokens_used`, `final_submission_at_utc`, and net `rounds_survived` into all live leaderboard and prize HTTP endpoints. **`total_survival_share` intentionally remains `Decimal("0.000000")`** unless supplied explicitly via `metrics_by_team` — prose `reason` strings are NOT regex-parsed.
   - *Required action:* Add a dedicated column/table (e.g., `sabotage_survival_shares`) once Member 3's survival-share contract is finalized.
7. **Baseline archive wiring for `RuffLintChecker` awaits Member 5 baseline delivery.**
   - *Current state:* `sandbox/lint_checker.py` (`RuffLintChecker`, static-only AST check, multiset warning diff, fail-closed) is implemented, tested, and wired into `ScoringIntegrationService`. Default worker context still requires Member 5's baseline archive bytes or precomputed warning counts to suppress pre-existing starter-repo warnings.

## Medium Priority
8. **Redis Streams queue adapter intentionally not implemented.**
   - *Decision:* Per architecture review in `docs/architecture.md`, the PostgreSQL durable lease queue (`FOR UPDATE SKIP LOCKED` on both claim and lease reaping) is adequate for 75 teams / 150 connections / 4–8 workers. Revisit only if sustained throughput exceeds ~100 jobs/s. (`queue_backend="redis"` still raises `NotImplementedError`.)
9. **No live Locust run performed & benchmark not re-run post-remediation.** `load_tests/locustfile.py` is complete (`locust` not installed). Re-run benchmark after adding `load_event_tie_break_metrics` on leaderboard hot paths to verify query latency with realistic `submissions` + `test_results` rows.
10. **Simulated sandbox latency in worker benchmark.** `12 submissions in 13.61 s` used a simulated `4.5 s/sub` delay because Docker daemon was unavailable. Re-measure real container creation + `pytest` overhead on target event host.
11. **Host kernel escape residual risk (Docker alone is not a complete security boundary).** Requires dedicated worker VM + gVisor/Kata + egress firewall (`docs/security.md`).
12. **Systemd 60-second backup timer not installed/rehearsed on target host.** `scripts/backup_sqlite.py`, `scripts/amongus-backup.service`, and `scripts/amongus-backup.timer` are bundled and unit-tested (`--once`, mirror copy, `--verify-only`, `--restore-check`), but must be installed and drill-verified on the live event host.

## Low Priority / Code Hygiene
13. **Pre-existing Ruff notices in historical migrations `0001_initial_schema.py` and `0002_job_backoff_column.py`** (`TC003` / `E501`) when `migrations/` is explicitly passed to `ruff check`. Left untouched to avoid churning historical migrations.
14. **`docker-compose.prod.example.yml` intentionally fails closed** without `${DATABASE_URL:?Set PostgreSQL DSN in secret manager}`.
15. **`POST /api/v1/admin/votes/import-forms-csv` post-recovery import window rules** need final confirmation with Member 2/8.

---

## Resolved During Remediation (2026-12-28)
- ~~Live `metrics_by_team` feed not wired into HTTP leaderboard/prize endpoints~~ → Wired via `services/metrics_service.py`, `RankingService`, `PrizeService`, and `container.py` (with `total_survival_share` caveat noted in #6 above).
- ~~Live linter execution (`ruff`) not implemented~~ → Implemented static-only `RuffLintChecker` with multiset baseline diff and wired into `ScoringIntegrationService` (#7 notes Member 5 baseline delivery).
- ~~Full hash-chain integrity test at `501+` rows missing~~ → Added `tests/integration/test_audit_chain_full.py` (`550` rows, genesis & intermediate tampering).
- ~~No DB-level append-only trigger on `tie_break_rulings`~~ → Added migration `0004_tie_break_append_only_triggers.py` (SQLite + PostgreSQL triggers verified).
- ~~No automated 60 s backup scheduler script bundled~~ → Added `scripts/backup_sqlite.py`, `scripts/amongus-backup.service`, `scripts/amongus-backup.timer` with restore + audit-chain verification.
- ~~PostgreSQL multi-reaper race in `recover_expired_leases()`~~ → Added `with_for_update(skip_locked=True)` on non-SQLite dialects and documented PostgreSQL-vs-Redis decision.
- ~~Per-process rate-limit misconfiguration allowed silently~~ → `Settings` now fails fast if `api_worker_count > 1` with `rate_limit_backend="memory"`.
- ~~Zero-coverage legacy files `api/dependencies.py` and `cli.py`~~ → Covered by unit tests (`100%` and `83%`).
