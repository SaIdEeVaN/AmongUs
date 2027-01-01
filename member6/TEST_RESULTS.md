# Test Results — Member 6 Remediation Verification

**Run Date:** 2026-12-28  
**Host:** Linux, Intel Core i7-7700HQ @ 2.80 GHz (`4C / 8T`), `15 GiB` RAM, `/dev/sda2` SATA SSD (`290 GB` free)  
**Python:** `3.12.16` (`.venv`), `uvicorn 0.58.0`, `httpx 0.29.0`, `ruff 0.17.8`  
**Docker / PostgreSQL / Redis / Locust:** **NOT running / NOT installed** — no live Docker, PostgreSQL, Redis, or Locust results are claimed.

---

## 1. Static Analysis, Formatting & Security Gates
| Command | Result |
| --- | --- |
| `.venv/bin/ruff format --check src tests score.py sandbox/harness scripts migrations/versions/0003_tie_break_rulings.py migrations/versions/0004_tie_break_append_only_triggers.py` | **PASS** — `133 files already formatted` |
| `.venv/bin/ruff check src tests score.py sandbox/harness scripts migrations/versions/0003_tie_break_rulings.py migrations/versions/0004_tie_break_append_only_triggers.py` | **PASS** — `All checks passed!` |
| `.venv/bin/mypy` | **PASS** — `Success: no issues found in 87 source files` |
| `.venv/bin/mypy score.py` | **PASS** — `Success: no issues found in 1 source file` |
| `.venv/bin/mypy scripts/backup_sqlite.py` | **PASS** — `Success: no issues found in 1 source file` |
| `.venv/bin/bandit -c pyproject.toml -r src score.py sandbox/harness scripts` | **PASS** — `No issues identified` (`13,962` LOC scanned, `9` scoped `#nosec` markers, `0` Low/Medium/High) |

## 2. Contract, CLI, Migration & Compose Checks
| Check | Result |
| --- | --- |
| `docs/openapi.json` vs live `create_app().openapi()` | **PASS** — exact byte-for-byte match (`34` paths, `63` schemas) |
| Alembic SQLite migration (`0001`→`0002`→`0003`→`0004`→`base`→`head`) | **PASS** (via `tests/integration/test_migrations.py`, including SQLite `UPDATE`/`DELETE` trigger refusal on `tie_break_rulings`) |
| Alembic PostgreSQL offline SQL (`upgrade head --sql`) | **PASS** — `12,916` bytes, `11` tables (`10` app + `alembic_version`), **`3` append-only trigger functions** (`score_transactions`, `audit_events`, `tie_break_rulings`), `NUMERIC(12, 2)`, zero SQLite `RAISE(ABORT` |
| `.venv/bin/python scripts/backup_sqlite.py --help` | **PASS** (`--once`, `--loop`, `--interval`, `--secondary-dir`, `--verify-only`, `--restore-check`, `--verify-after-backup`) |
| `docker compose config --quiet` | **PASS** *(prior Final Audit check; compose files unchanged in Remediation)* |

## 3. Automated Test Suite (`.venv/bin/pytest --cov=amongus_m6 --cov-report=term-missing:skip-covered`)
- **Result:** **`222 passed, 4 skipped`** in **`15.48 s`** (`filterwarnings = ["error"]`) — `+10` net new passing tests over the Final Audit baseline (`212 passed, 4 skipped`).
- **Branch coverage:** **`90.72%`** (`6,135` stmts, `403` miss, `1,372` branches, `250` partial; required `>= 80%`; `39` files at `100%` coverage).
- **Skipped tests (`4`):** All `4` live container probes in `tests/security/test_docker_sandbox_live.py` (Docker daemon unreachable / permission denied in this environment).
- **New/updated regression suites:**
  - `tests/integration/test_audit_chain_full.py` — `550` chained audit events, full-chain (`limit=None`) & tail (`limit=100`) verification, genesis `prev_hash` tampering, genesis payload tampering, intermediate (`seq=250`) metadata tampering, and intermediate `prev_hash` tampering.
  - `tests/integration/test_persisted_tie_break_metrics.py` — live HTTP `GET /api/v1/leaderboards/teams/revealed` and `GET /api/v1/prizes` honoring persisted R5 passed hidden tests (including judge overrides, non-`"round-5"` ID lookup via `round_port`), unreversed paid vs free/reversed hints, earlier non-cancelled/non-failed/non-reactor final submission, and Impostor net `rounds_survived` after reversal.
  - `tests/unit/test_lint_checker.py` — clean vs baseline Ruff warnings, warning substitution multiset diff (`-1 old + 1 new = 1 new`), precomputed `baseline_warnings`, missing binary & timeout fail-closed (`lint_ran=False`), and end-to-end `ScoringIntegrationService` auto-lint wiring (`+5.00` vs `0.00`).
  - `tests/unit/test_backup_scheduler.py` — `scripts/backup_sqlite.py` `--once`, `--secondary-dir` SHA-256 mirror copy, `--verify-only`, `--restore-check` with `AuditService.verify_chain()`, and tamper detection (`stage == "audit_chain"`).
  - `tests/unit/test_remediation_guards.py` — `Settings` fail-fast on `api_worker_count > 1` with `rate_limit_backend="memory"`, `external_gateway` multi-worker allowance, PostgreSQL `FOR UPDATE SKIP LOCKED` SQL assertion on `DbQueueAdapter.recover_expired_leases()`, and unit coverage of `api/dependencies.py` (`100%`) & `cli.py` (`83%`).
  - `tests/integration/test_migrations.py` — updated PG offline assertion to `fn_tie_break_rulings_append_only` and added SQLite trigger refusal test for `UPDATE`/`DELETE` on `tie_break_rulings`.
- **Notable remediation module coverage:** `services/audit_service.py` `100%`, `api/dependencies.py` `100%`, `services/metrics_service.py` `98%`, `core/config.py` `98%`, `services/scoring_integration.py` `91%`, `services/ranking_service.py` `90%`, `services/prize_service.py` `90%`, `queue/db_queue.py` `86%`, `cli.py` `83%`, `sandbox/lint_checker.py` `82%`.

## 4. Load & Burst Benchmark Baseline (NOT Re-run During Remediation)
Prior Final Delivery Audit run (`.venv/bin/python load_tests/run_benchmark.py`, single-process `uvicorn` + SQLite WAL `synchronous=FULL`, `75` teams / `150` tokens, simulated `4.5 s/sub` worker delay — NOT re-run after Remediation edits):
- `users_25`: `285.67 RPS`, `0` `5xx`, `p50=27.83 ms`, `p95=100.19 ms`
- `users_50`: `214.33 RPS`, `0` `5xx`, `p50=112.18 ms`, `p95=482.64 ms`
- `users_100`: `98.52 RPS`, `0` `5xx`, `p50=486.78 ms`, `p95=3,164.05 ms`
- `users_150`: `113.02 RPS`, `0` `5xx`, `p50=596.48 ms`, `p95=4,567.44 ms`
- `users_150_burst`: `82.71 RPS`, `0` `5xx`, `75/75` ballots `201`, `110 × 429` queue cap `500`, `p95=6,025.18 ms`, `109.89 MB` peak RSS
- `server_restart`: `500 → 500` queued jobs preserved; `12 submissions` (simulated): `13.61 s` (`0` duplicates); `worker_restart`: `2` expired leases reclaimed, `4/4` recovered.
- *Caveat:* Re-run `load_tests/run_benchmark.py` and `load_tests/locustfile.py` against target PostgreSQL 16 + gateway rate limiter + live Docker workers before live event sign-off (note `RankingService.compute_team_leaderboard` now reads `submissions` + R5 `test_results` when `metrics_by_team is None`, which should be measured under realistic PostgreSQL/SQLite load).
