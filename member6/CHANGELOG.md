# Changelog

All notable changes to Member 6 (`amongus-m6`) are documented in this file.

## [0.16.1] — Remediation Mode (2026-12-28)

### Added
- Persisted tie-break metrics loader (`src/amongus_m6/services/metrics_service.py`) computing `round_5_hidden_tests_passed` (via `round_port` metadata, honoring judge overrides), unreversed paid `hint_tokens_used`, `final_submission_at_utc` (excluding cancelled/failed/reactor submissions), and net `rounds_survived` (handling reversals/voids) without regex-parsing prose reason strings (`total_survival_share` remains `Decimal("0.000000")` until Member 3 provides structured data).
- Lightweight repository queries `SubmissionRepository.list_event_submission_rows()` and `list_test_results_for_submissions()`.
- Static-only Ruff lint-baseline verifier (`src/amongus_m6/sandbox/lint_checker.py`, `RuffLintChecker`): validated allowlisted `.py` extraction to `0700` temp dir, stripped env, `shell=False`, `--isolated --no-cache`, multiset warning diff against baseline archive/warnings, venv-safe binary resolution, and fail-closed `lint_ran=False`.
- Alembic migration `migrations/versions/0004_tie_break_append_only_triggers.py` adding dual SQLite + PostgreSQL DB-level append-only triggers to `tie_break_rulings`.
- Scheduled 60-second SQLite backup and recovery verification CLI (`scripts/backup_sqlite.py`) plus systemd templates (`scripts/amongus-backup.service`, `scripts/amongus-backup.timer`) with `--once`, `--loop --interval 60`, `--secondary-dir` SHA-256 mirror copy, `--verify-only`, and `--restore-check` verifying `PRAGMA integrity_check` + `AuditService.verify_chain()`.
- Regression tests: `tests/integration/test_audit_chain_full.py` (`550` events + genesis & intermediate tampering), `tests/integration/test_persisted_tie_break_metrics.py`, `tests/unit/test_lint_checker.py`, `tests/unit/test_backup_scheduler.py`, `tests/unit/test_remediation_guards.py`, plus `tie_break_rulings` trigger checks in `tests/integration/test_migrations.py`.

### Changed / Hardened
- Wired `round_port` and `load_event_tie_break_metrics()` into `RankingService`, `PrizeService`, and `core/container.py` so live leaderboard, prize, certificate, and tie-break HTTP endpoints consume persisted round metrics when `metrics_by_team is None`.
- Wired optional `lint_checker` (plus `baseline_archive_bytes` / `baseline_warnings` context fields) into `ScoringIntegrationService` and re-exported `LintCheckResult` explicitly.
- Fixed potential multi-reaper race on PostgreSQL by adding `with_for_update(skip_locked=True)` to `DbQueueAdapter.recover_expired_leases()` on non-SQLite dialects; documented PostgreSQL durable lease queue selection over Redis Streams in `docs/architecture.md`.
- Added `api_worker_count` and `rate_limit_backend` (`"memory" | "external_gateway"`) to `Settings` with fail-fast startup rejection when `api_worker_count > 1` uses in-memory rate limiting; logged startup mode in `src/amongus_m6/main.py`.
- Regenerated `TEST_RESULTS.md`, `REMAINING_ISSUES.md`, `FEATURE_COMPLETION_MATRIX.md`, and `PRODUCTION_READINESS.md` (`222 passed, 4 skipped`, `90.72%` branch coverage; live Docker/PostgreSQL/sibling integrations remain unverified blockers).

## [0.16.0] — Phase 16: Independent Completion Mode (2026-12-28)

### Added
- Full 75-team / 150-token / 5-round end-to-end simulation (`tests/integration/test_full_five_round_simulation.py`) verifying all six Member 6 modules working together with mock adapters: Crewmate/Detective/Impostor/Ghost scoring, median-of-three flaky-run handling, Reactor fix check, Double Time, centralized ledger operations, zone voting/tally/ejection confirmation + ejected-voter blocking, Google Forms/Sheets fallbacks, worker crash recovery, app restart queue survival, anti-spoiler leaderboard, prizes, certificates, 75-team balance reconciliation, own-team score RBAC, and audit hash-chain verification.
- Generated complete OpenAPI specification snapshot at `docs/openapi.json`.
- Created `docs/integration_endpoints_guide.md` documenting example request/response JSON for every live and provisional integration endpoint across Members 1–5, 7, and 8.
- Created repo-root `INTEGRATION_PENDING.md` listing required peer artifacts, contracts, database dependencies, callbacks, open ambiguities, and remaining integration/deployment tasks without claiming unverified 8-member integration or production readiness.

### Changed
- Updated `docs/architecture.md`, `README.md`, `router.py`, and `tests/integration/test_api_health.py` to `phase-16-independent-completion`.

## [0.15.0] — Phase 15: Load and Performance Testing (2026-12-28)

### Added
- Load-testing suite under `load_tests/`: `locustfile.py` (Locust `HttpUser` simulation for 150 users + admin monitoring), `bench_server.py` (75-team / 150-token benchmark wrapper), and `run_benchmark.py` (live `uvicorn` TCP harness measuring 25/50/100/150/150+burst stages, `/proc` CPU/RSS, 12-submission scoring, server restart persistence, and worker crash recovery).
- Performance & bottleneck report (`docs/performance_report.md`) documenting real measurements, the 4-run optimization progression, SQLite vs PostgreSQL capacity guidance, hardware requirements, and honest simulated-sandbox caveats.
- Live authenticated `GET /api/v1/teams/{team_id}/score` endpoint (`src/amongus_m6/api/v1/contracts/scoring.py`) returning exact-`Decimal` own-score breakdowns (owner team or `ADMIN`/`JUDGE` only).

### Performance Optimizations
- Added `ScoreLedgerRepository.list_event_score_rows()` and `aggregate_score_rows()` / `rank_teams_from_rows()` / `build_zone_leaderboard_from_rows()` bypassing ORM hydration and Pydantic re-validation on read-only leaderboard hot paths and quantizing once per team/round (`GET /leaderboards/teams`: `22.16 → 6.35 ms`; `GET /leaderboards/zones`: `22.42 → 5.38 ms`).
- Converted all four HTTP middlewares (`RequestContextMiddleware`, `SecurityHeadersMiddleware`, `MaxRequestBodySizeMiddleware`, `RateLimitMiddleware`) from `BaseHTTPMiddleware` to pure ASGI middleware.
- Offloaded `upload_submission_zip` ZIP validation + `fsync` staging to `anyio.to_thread.run_sync()` while keeping fast CPU-bound read routes `async def` (avoiding Python 3.12 GIL spin-lock contention). Throughput at 25 users increased `78.87 → 287.42 RPS` (`p50: 273.6 → 26.3 ms`); at 150 users `43.00 → 91.01 RPS` with `0` unexpected `5xx` errors and `110.75 MB` peak RSS.

## [0.14.0] — Phase 14: Security and Reliability (2026-12-28)

### Added
- Thread-safe sliding-window `RateLimitMiddleware` (`src/amongus_m6/api/middleware.py`) wired into `main.py` with configurable API (`120/60s`) and upload (`10/60s`) buckets in `Settings`, Bearer-token SHA-256 keying (NAT-safe for 75 teams), bounded key eviction (`4,096` keys), health probe exemptions, and RFC 7807 `429` + `Retry-After` responses.
- WAL-safe online SQLite backup & verification utility (`src/amongus_m6/db/backup.py`, exported from `amongus_m6.db`): online `Connection.backup()`, `PRAGMA integrity_check`, atomic `0600` writes, `.sha256` sidecars, symlink rejection, and retention pruning.
- Disaster recovery & failover runbook (`docs/disaster_recovery.md`) covering 60 s backups, `< 3 min` standby failover, PostgreSQL production notes, crash/outage recovery, graceful shutdown, and manual fallback handover.
- Comprehensive security & reliability test suite (`tests/security/test_security_and_reliability.py`) auditing unauthenticated fail-closed behavior across all 21 protected routes, request/upload rate limits, NAT-safe keying, mismatched reversal guard, online backup/tamper/restore/pruning, worker expired-lease crash recovery, DB outage recovery & graceful shutdown, malformed ZIPs & malicious Python seccomp/argv defenses, and unauthorized score/voting mutation attempts.

### Fixed / Hardened
- Rejected mismatched `reverses_transaction_id` on non-reversal `event_type` in `POST /api/v1/ledger/transactions` (`422`).
- Updated FastAPI application description in `src/amongus_m6/main.py` and finalized the endpoint RBAC matrix and residual risk notes in `docs/security.md`.

## [0.13.0] — Phase 13: Admin APIs and Manual Fallbacks (2026-12-28)

### Added
- Staff-facing live APIs authenticated via Member 1's integration adapter (`src/amongus_m6/services/admin_service.py`, `src/amongus_m6/api/v1/contracts/scoring.py`, `src/amongus_m6/api/v1/contracts/internal.py`):
  - `POST /api/v1/ledger/transactions` — centralized ledger adjustments/reversals with mandatory reason, idempotency, RBAC (`ADMIN`/`JUDGE`/`SERVICE_INTERNAL`), and hash-chained audit logging.
  - `POST /api/v1/judge/strategy-scores` — judge strategy score awards enforcing the cumulative `10.00`/game cap (`ADMIN`/`JUDGE`).
  - `POST /api/v1/judge/overrides/tests` — idempotent flaky-test override persisted on the median-selected (or latest) `TestResultORM` row with mandatory reason and `AuditAction.FLAKY_TEST_OVERRIDDEN` (`ADMIN`/`JUDGE`).
  - `POST /api/v1/admin/ledger/role-leak-void` — compensating `ROLE_LEAK_VOID` voiding strictly restricted to `ADMIN`.
  - `GET /api/v1/admin/audit-events` — hash-chained append-only audit log query (`ADMIN`/`JUDGE`).
  - `POST /api/v1/admin/votes/import-forms-csv` and `GET /api/v1/admin/votes/export.csv` — Google Forms CSV import (atomic validation, dry-run, duplicate/post-tally guards) and Google Sheets-compatible formula-safe CSV vote export (`ADMIN`/`JUDGE`/zone-scoped `MODERATOR`).
- Pure manual fallback helpers (`src/amongus_m6/domain/manual_fallbacks.py`, zero FastAPI/Docker/DB imports): Google Forms CSV parser, Google Sheets CSV renderer, and symlink/traversal/allowlist-hardened USB folder packer.
- Repo-root manual fallback CLI [`score.py`](score.py) for USB-drop folders using exclusively the hardened `DockerSandboxRunner` (plus `--dry-run`; never executes untrusted code on the host).
- `SubmissionRepository.override_test_result()` for durable flaky-test overrides.
- Unit and integration tests (`tests/unit/test_manual_fallbacks.py`, `tests/integration/test_admin_apis.py`).

## [0.12.0] — Phase 12: Prize and Certificate Engine (2026-12-28)

### Added
- Pure post-round-5 prize, certificate, reproducibility, and CSV export engine (`src/amongus_m6/domain/prizes.py`, zero FastAPI/Docker/DB imports): exact integer cross-multiplication for surviving Impostor share `S` brackets (`S >= 60%` → `IMPOSTOR_HIGH`, `20% <= S < 60%` → `BALANCED`, `S < 20%` → `CREWMATE_DOMINANT` paying `5000.00 / 3000.00 / 2000.00`), leaving unspecified branch amounts and currency strictly `None`, excluding disqualified teams, ranking Impostor and Crewmate/Detective pools with role-specific tie-breaks, flagging unresolved boundary ties as `PENDING_JUDGE`, computing `TOP_TEAM_IN_ZONE` and `BEST_DETECTIVE` certificates, wall-clock-independent SHA-256 `calculation_sha256` fingerprinting, and OWASP formula-injection-safe CSV rendering.
- Persistent append-only judge tie-break rulings: `TieBreakRulingORM` (`src/amongus_m6/db/models.py`), Alembic migration `0003_tie_break_rulings.py` (SQLite + PostgreSQL compatible), and `TieBreakRepository` (`src/amongus_m6/repositories/tie_break_repo.py`).
- `PrizeService` (`src/amongus_m6/services/prize_service.py`) wired into `AppContainer` and honored dynamically by `RankingService` when reading persisted rulings.
- Live Admin/Judge-protected endpoints in `src/amongus_m6/api/v1/contracts/rankings.py`: `GET /api/v1/prizes`, `GET /api/v1/prizes/export.csv`, `GET /api/v1/certificates`, `GET /api/v1/certificates/export.csv`, and `POST /api/v1/judge/tie-breaks/resolve` (mandatory reason, idempotent replay/conflict guard, equal-points validation, hash-chained `AuditAction.TIE_BREAK_RESOLVED` and `AuditAction.EXPORT_GENERATED`).
- Unit and integration tests (`tests/unit/test_prizes_engine.py`, `tests/integration/test_prize_service.py`) covering all three prize scenarios, exact bracket boundaries, tie-break resolution, RBAC, CSV formula neutralization, audit-chain verification, reproducibility, and dynamic ledger recalculation.

## [0.11.0] — Phase 11: Leaderboard and Tie-Break Engine (2026-12-28)

### Added
- Pure leaderboard & tie-break engine (`src/amongus_m6/domain/rankings.py`, zero FastAPI/Docker/DB imports): deduplicates `transaction_id` and `team_id` to prevent double counting, computes exact `Decimal` team totals & per-round scores, implements Crewmate/Detective tie-breaks (R5 hidden tests desc → fewer Hint Tokens asc → earlier final submission asc), Impostor tie-breaks (rounds survived desc → total survival share desc), flags unresolved same-role and cross-role ties as `PENDING_JUDGE`, supports explicit judge tie-break rulings (`JUDGE_RESOLVED`), computes zone leaderboards (`sum` or `average`), and provides deterministic pagination.
- `RankingService` (`src/amongus_m6/services/ranking_service.py`) dynamically recomputing standings from `ScoreLedgerRepository.list_event_transactions()` so authorized corrections (reversals, role-leak voids, adjustments) immediately reflect.
- Live paginated endpoints in `src/amongus_m6/api/v1/contracts/rankings.py`: `GET /api/v1/leaderboards/teams` (anti-spoiler, zero role fields), `GET /api/v1/leaderboards/teams/revealed` (Admin/Judge only), and `GET /api/v1/leaderboards/zones`.
- Added `list_event_teams()` to Member 1 port & mock adapter and `list_event_transactions()` to `ScoreLedgerRepository`.
- Comprehensive ranking, tie-break, cross-role tie, recalculation, RBAC, and pagination tests (`tests/unit/test_rankings_engine.py`, `tests/integration/test_ranking_service.py`).

## [0.10.0] — Phase 10: Voting Engine (2026-12-28)

### Added
- Pure voting tally and bonus engine (`src/amongus_m6/domain/voting.py`, zero FastAPI/Docker/DB imports): exact integer one-third threshold (`votes * 3 >= total_valid_votes`), Skip-valid-cannot-eject, suspect/Skip ties, UTC window validation (`[voting_open, voting_close)`), and idempotent `+20.00` Impostor / `+5.00` evidence bonuses (excluding Red Herrings).
- `VotingService` (`src/amongus_m6/services/voting_service.py`) wired into `AppContainer`: authenticated ballots, active-only voters (rejects ejected/ghost/disqualified), same-zone suspect & no-self-vote checks, one ballot per team per round, tally creating pending ejections without revealing roles prematurely, two-step moderator confirmation/rejection (mandatory reason on reject; Member 2 notified strictly post-commit on confirm only), idempotent bonus ledger posting, and hash-chained audit events.
- Live authenticated voting endpoints in `src/amongus_m6/api/v1/contracts/voting.py`: `POST /api/v1/rounds/{round_id}/ballots`, `POST /api/v1/rounds/{round_id}/tally`, `GET /api/v1/rounds/{round_id}/vote-result`, and `POST /api/v1/moderator/rounds/{round_id}/ejection/confirm`.
- Unit and integration tests (`tests/unit/test_voting_engine.py`, `tests/integration/test_voting_service.py`) covering valid ejection, below-threshold vote, tie, Skip majority, ejected voter, duplicate ballot, early/late ballot, moderator rejection, cross-zone moderator guard, and Member 2 notification hand-off.

### Changed
- Unauthenticated `POST /api/v1/rounds/{round_id}/ballots` now fails closed with `401` (replacing Phase 2's `501` stub).

## [0.9.0] — Phase 9: Scoring Integration (2026-12-28)

### Added
- Per-test median-of-three aggregator (`src/amongus_m6/domain/scoring/median.py`) using exact integer majority (`passed_count * 2 > total_runs`), deterministic non-pass tie-break priority, integrity-error propagation, and representative median run selection (zero FastAPI/Docker/DB imports).
- `SubmissionArchiveStore.read_archive()` (`src/amongus_m6/sandbox/staging.py`) with optional size-cap verification.
- End-to-end `ScoringIntegrationService` and `SandboxJobProcessor` (`src/amongus_m6/services/scoring_integration.py`):
  - Loads staged submission archive, Member 5 manifest, authoritative `BugMetadata` (fail-closed if missing), Member 2 round/Double Time flag, and Member 3 zone sabotage events.
  - Executes `runs_required` (3) sandbox runs with fresh nonces, aggregates median per test, identifies passed/failed/missing tests, and marks multi-test bugs fixed only when ALL associated hidden tests pass.
  - Separates sabotage tests from organic tests (zero double-scoring), persists all per-run `TestResult` rows with `is_median_selected`, calculates Crewmate/Detective/Ghost/Impostor/Double Time scores, and posts idempotent `ScoreTransaction`s via `ScoringWorkerPool` + hash-chained audit logs.
  - Provides independent `run_reactor_fix_check()` without awarding organic/visible/lint/survival bonuses.
- Median unit tests (`tests/unit/scoring/test_median.py`) and end-to-end Crewmate, Impostor, Ghost, missing-metadata, multi-test bug, integrity-error, infra-retry, and Reactor-check tests (`tests/integration/test_scoring_integration.py`).

## [0.8.0] — Phase 8: Scoring Worker and Queue System (2026-12-28)

### Added
- Alembic migration `0002_job_backoff_column.py` adding `next_attempt_at_utc` and `ix_jobs_retry_ready` to `submission_jobs` (SQLite + PostgreSQL compatible).
- Upgraded `DbQueueAdapter` (`src/amongus_m6/queue/db_queue.py`) with atomic priority-lane job claiming (`SKIP LOCKED` on PostgreSQL, `RLock + BEGIN IMMEDIATE` on SQLite WAL), fenced `lease_token` transitions (`mark_running`, `renew_lease`, `complete_job`, `fail_or_retry_job`, `release_lease`), `StaleLeaseError`, bounded exponential backoff (`calculate_backoff_seconds`), exhausted-lease dead-lettering, and `get_metrics()`.
- `ScoringWorkerPool` (`src/amongus_m6/workers/scoring_worker.py`) with 4 configurable worker threads, bounded concurrency gate, per-job lease heartbeat thread, periodic expired-lease reaper, idempotent score transaction persistence (duplicate jobs cannot award duplicate points), graceful drain shutdown, and `health_snapshot()`.
- Authenticated monitoring endpoint `GET /api/v1/admin/queue/metrics` (`401`/`403` fail-closed).
- `Retry-After: 5` header on queue backpressure `429` responses (counting `RETRY_WAIT` jobs toward `max_queue_depth`).
- Concurrency, fencing, backoff, crash recovery, deduplication, graceful shutdown, backpressure, non-blocking API, and metrics tests (`tests/integration/test_worker_pool.py`).

## [0.7.0] — Phase 7: Docker Sandbox (2026-12-27)

### Added
- Minimal non-root sandbox image (`sandbox/Dockerfile.runner`: `python:3.12-slim`, `pytest==8.4.2`, `pytest-timeout==2.3.1`, `USER 65534:65534`).
- Immutable container harness (`sandbox/harness/run_tests.py`) safely extracting stdin tar bundles to `/work` tmpfs and emitting nonce-framed JSON results.
- Allowlist-based seccomp profile (`sandbox/security/seccomp-sandbox.json`, `SCMP_ACT_ERRNO` default, omitting `socket`, `ptrace`, `mount`, `bpf`, `io_uring_setup`, `unshare`, etc.).
- Separated control-plane vs sandbox-worker topology template (`docker-compose.prod.example.yml`).
- Sandbox execution models (`src/amongus_m6/sandbox/models.py`), deterministic zero-bind-mount tar bundle builder (`src/amongus_m6/sandbox/bundle_builder.py`), and hardened `DockerSandboxRunner` (`src/amongus_m6/sandbox/docker_runner.py`).
- Unit, security, and `@pytest.mark.docker` live-container tests (`tests/unit/test_seccomp_and_dockerfile.py`, `tests/unit/test_bundle_builder.py`, `tests/unit/test_docker_runner.py`, `tests/security/test_docker_sandbox_live.py`).

### Verification Note
- All mocked runner, bundle-builder, seccomp, and Dockerfile security checks pass. Live Docker container tests (`-m docker`) are cleanly skipped in this environment because `/var/run/docker.sock` returned `permission denied` and must be executed on a Docker-enabled isolated worker host before the event.

## [0.6.0] — Phase 6: Submission Management (2026-12-27)

### Added
- Defense-in-depth ZIP validator (`src/amongus_m6/sandbox/zip_validator.py`) blocking empty/oversized/corrupt/encrypted archives, path traversal, Windows drive/backslash paths, symlinks/FIFOs/devices/setuid modes, dotfiles, forbidden files/dirs/extensions, duplicate & case-colliding entries, Zip64/streaming uncompressed bombs, compression-ratio bombs, and non-allowlisted files (fail-closed on empty allowlist).
- Safe unextracted archive storage (`src/amongus_m6/sandbox/staging.py`) writing validated ZIPs atomically with `0700`/`0600` permissions (never extracting untrusted code onto the API server).
- Authoritative DB-backed durable queue adapter (`src/amongus_m6/queue/db_queue.py`) powering `/health/ready` queue depth and `recover_expired_leases()`.
- `SubmissionService` (`src/amongus_m6/services/submission_service.py`) authenticating via Member 1 adapter, validating team/round/manifest, deduplicating via `Idempotency-Key` and archive SHA-256, enforcing queue backpressure, tracking all 7 canonical states (`RECEIVED`, `VALIDATING`, `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`), supporting manual/auto hard-stop/Reactor lanes, safe cancellation, and hash-chained audit logging.
- Authenticated HTTP endpoints wired in `src/amongus_m6/api/v1/contracts/submissions.py`: `POST /api/v1/submissions/upload` (bounded streaming reader), `GET /api/v1/submissions/{submission_id}`, `GET /api/v1/jobs/{job_id}`, and `POST /api/v1/submissions/{submission_id}/cancel`.
- Comprehensive ZIP security tests (`tests/unit/test_zip_validator.py`) and intake/restart/RBAC/dedupe/queue tests (`tests/integration/test_submission_service.py`).

### Changed
- Updated `SubmissionStatus` to the canonical 7 Phase 6 states (`received`, `validating`, `queued`, `running`, `completed`, `failed`, `cancelled`) and added `JobStatus.CANCELLED`.
- `AppContainer` now defaults to `DbQueueAdapter` instead of `NoopQueueAdapter` (unmigrated DB now truthfully reports queue readiness `unavailable`).

## [0.5.0] — Phase 5: Centralized Points Ledger (2026-12-27)

### Added
- Hash-chained tamper-evident `AuditService` (`src/amongus_m6/services/audit_service.py`) computing SHA-256 `prev_hash → entry_hash` chains inside caller write transactions, with `verify_chain()`.
- Centralized `LedgerService` (`src/amongus_m6/services/ledger_service.py`) wired into `AppContainer`:
  - Cross-member helpers: Hint Token (`-5.00` or `0.00` moderator free hint), Smear Tip (`-15.00`), Reactor Meltdown unfixed penalty (`-10.00`) & first-three bonus (`+10.00`), cheating sanction (`-20.00`), manual judge adjustment, and strategy score (serialized cumulative max `10.00` per game).
  - Immutable compensating `reverse_transaction()` and `void_role_leak_points()` (`round` / `game` / `selected_transactions` scopes, preventing double reversal/voiding).
  - Idempotent retry handling (same key + same payload returns original tx; conflicting payload raises `ConflictError`), strict `AuthPrincipal` RBAC enforcement, and transactional audit logging on every mutation.
  - `get_team_balance()`, `list_team_history()`, and `reconcile_team_balance()`.
- Added read helpers (`list_team_round_transactions`, `list_reversals_for`) to `ScoreLedgerRepository`.
- Integration, RBAC, concurrency, hash-chain, restart-recovery, and balance reconciliation tests (`tests/integration/test_ledger_service.py`).

### Security Note
- HTTP `/api/v1/ledger/transactions` remains `501 Not Implemented` until real Member 1 authentication middleware is wired so no unauthenticated ledger mutation endpoint is ever exposed.

## [0.4.0] — Phase 4: Scoring Engine (2026-12-27)

### Added
- Independent pure-Python scoring engine (`src/amongus_m6/domain/scoring/`) with zero FastAPI, Docker, or SQLAlchemy imports:
  - `scoring_rules.py` — exact `Decimal` constants, `ROUND_HALF_UP` quantization, deterministic SHA-256 idempotency keys, and explicit `ScoringPolicy` for documented ambiguities.
  - `crewmate.py` — organic fixes (`10 × severity 1..3`), explicit `BugMetadata` requirement (never infers severity from test names), sabotage fix (`+15`), first-three-fixers bonus (`+5`, ranks 1–3 only), all visible tests green (`+5`), lint clean (`+5`), survival (`+5`), Double Time (`2×` marked round-5 test), and Detective scoring (identical to Crewmate).
  - `ghost.py` — Ghost fix points at `50%` (zero survival bonus; optional policy flags for non-fix bonuses).
  - `impostor.py` — sabotage tier points (`10 / 20 / 35`, Red Herring `0`), exact `Decimal` survival share (min `0.3` floor, zero-denominator guard), Cascade `1.5×` uplift (base + bonus == quantized total), survival (`+20`), successful Crewmate ejection (`+15`), and Impostor organic fixes at `50%`.
  - `calculator.py` — deterministic orchestrator with deduplication and `to_score_transactions()` ledger adapter.
- Comprehensive unit and ledger-deduplication tests (`tests/unit/scoring/`).

### Intentionally Deferred
- Wiring scoring engine to API endpoints (`scoring_enabled` remains `false`), Docker sandbox execution, voting tally, and rankings/prizes.

## [0.3.0] — Phase 3: Database and Repository Layer (2026-12-27)

### Added
- Portable SQLAlchemy column types (`src/amongus_m6/db/types.py`): `UTCDateTime` (restores UTC tzinfo on SQLite reads) and `ExactDecimal` (native `NUMERIC(12, 2)` on PostgreSQL, canonical fixed-scale `TEXT` on SQLite to prevent float drift and pysqlite Decimal warnings).
- SQLAlchemy 2.0 ORM models (`src/amongus_m6/db/models.py`) for `submissions`, `submission_jobs`, `test_results`, `score_transactions`, `ballots`, `vote_results`, `ejections`, `audit_events`, and `idempotency_keys` with explicit unique constraints, CHECK constraints, and composite indexes.
- Alembic initial migration (`migrations/versions/0001_initial_schema.py`) with dual SQLite + PostgreSQL append-only triggers blocking `UPDATE`/`DELETE` on `score_transactions` and `audit_events`.
- Enhanced `DatabaseManager` (`src/amongus_m6/db/session.py`) with thread-safe SQLite write serialization (`RLock` + `BEGIN IMMEDIATE` + bounded jittered busy-retry), lock-free concurrent WAL reads, `wal_autocheckpoint=1000`, `busy_timeout=5000`, and PostgreSQL MVCC + `schema_translate_map` support.
- Persistent repositories (`src/amongus_m6/repositories/`): `SubmissionRepository`, `ScoreLedgerRepository` (append-only), `VotingRepository`, `AuditEventRepository` (append-only), and `IdempotencyRepository`.
- Migration, restart-survival, append-only trigger, rollback, and concurrent read/write tests (`tests/integration/test_migrations.py`, `tests/integration/test_repositories.py`).

### Intentionally Deferred
- Scoring formulas, sandbox worker execution, voting tally calculation, rankings/prizes, and API handler wiring to repositories.

## [0.2.0] — Phase 2: API Contracts and Data Models (2026-12-27)

### Added
- Stable identifier, UTC timestamp, non-empty reason, SHA-256 hex, and exact `Decimal` types (`src/amongus_m6/domain/identifiers.py`).
- Domain enumerations (`src/amongus_m6/domain/enums.py`): team & staff roles, team status, skill tiers, round phases, chaos cards, Orbit Mart modules, drop windows, submission/job status & priority lanes, test visibility/outcomes, bug kinds, sabotage tiers & change types, full centralized `ScoringEventType` taxonomy, ejection states, tie-break & prize brackets, certificates, and audit actions.
- All 16 canonical immutable Pydantic v2 models (`src/amongus_m6/domain/contracts.py`) with cross-field invariants, `extra="forbid"`, and anti-spoiler guards: `Team`, `Participant`, `GameRound`, `Submission`, `SubmissionJob`, `TestResult`, `BugMetadata`, `SabotageEvent`, `ScoreTransaction`, `TeamScore`, `Ballot`, `VoteResult`, `Ejection`, `LeaderboardEntry`, `PrizeResult`, and `AuditEvent`.
- Versioned `/api/v1` request/response schemas (`src/amongus_m6/api/v1/schemas/`) separating anti-spoiler public/team views from admin/judge/finale views.
- Provisional `/api/v1` contract routes (`src/amongus_m6/api/v1/contracts/`) generating full OpenAPI 3.1 docs, strictly validating inputs (`422`), and returning RFC 7807 `501 Not Implemented` until execution phases land.
- Seedable in-memory mock Member 1–5 adapters (`src/amongus_m6/integrations/mocks/`) returning validated Phase 2 models.
- Proposed interface docs: `docs/member7_portal_contract.md` and `docs/member8_admin_contract.md`.
- Unit and contract test suites (`tests/unit/test_domain_models.py`, `tests/contract/test_api_contracts.py`, updated `tests/contract/test_adapters.py`).

### Changed
- Standardized `round_id` from provisional `int` (Phase 1) to opaque validated string `RoundId` paired with `round_number: int (1..5)` so UUID/slug/int keys all fit cleanly.
- Updated `/api/v1/system/info` `phase` field to `phase-2-contracts-and-models` (`scoring_enabled` remains `false`).

### Intentionally Deferred
- Database ORM tables/migrations (pending Member 1 shared-DB vs separate-DB confirmation), scoring engines, sandbox execution, voting tally execution, and fallback scripts.

## [0.1.0] — Phase 1: Project Foundation (2026-12-27)

### Added
- Modular Python 3.12 (`src/amongus_m6`) package layout following Ports & Adapters architecture.
- `pyproject.toml` specifying runtime dependencies, optional `postgres`/`redis`/`sandbox` extras, dev tooling (`pytest`, `ruff`, `mypy`, `bandit`), and coverage threshold.
- Centralized Pydantic Settings (`core/config.py`) with strict fail-fast validation for staging/production (blocks debug mode, mock auth/adapters, wildcard CORS, and short/missing secrets).
- Structured JSON/console logging (`core/logging.py`) via `structlog` with correlation IDs and sensitive-key / bearer-token redaction.
- RFC 7807 Problem Details error hierarchy and exception handlers (`core/errors.py`).
- Security primitives (`core/security.py`), injectable UTC clock (`core/clock.py`), and composition root DI container (`core/container.py`).
- SQLAlchemy 2.0 declarative base with deterministic naming conventions and SQLite WAL / PostgreSQL engine factory (`db/`), plus Alembic scaffold (`alembic.ini`, `migrations/`).
- HTTP middleware (`api/middleware.py`): validated `X-Request-ID`, structured access logs, security headers, and `Content-Length` body cap.
- Endpoints: `/health`, `/health/live`, `/health/ready`, and `/api/v1/system/info`.
- Provisional integration ports and mock adapters for Members 1–5, 7, and 8 aligned with the 12-page team work allocation PDF.
- Non-root multi-stage `Dockerfile` and hardened `docker-compose.yml` (API only by default; optional `postgres` and `redis` profiles with required env password).
- Architecture, security, integration contract, and specification ambiguity documentation (`docs/`).
- Automated unit, integration, and contract tests covering startup, probes, config safety, logging redaction, middleware, SQLite WAL pragmas, and mock ports.

### Intentionally Deferred
- Scoring formulas, Docker sandbox execution, ledger tables, voting/tally logic, rankings, prizes, `score.py`, and CSV fallbacks (Phases 2–5).
