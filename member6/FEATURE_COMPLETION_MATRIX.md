# Feature Completion Matrix — Member 6 Specification (Post-Remediation)

Classification legend:
1. **Implemented and tested** — Code exists and automated tests pass locally against real/unit/integration paths.
2. **Implemented but not tested** — Code exists, live runtime verification could not run in this environment.
3. **Partially implemented** — Core logic or interface exists, but a live dependency, external data feed, or sub-feature remains incomplete.
4. **Mock-only** — Protocol interface + deterministic in-memory mock adapter exist; live sibling adapter does not.
5. **Not implemented** — Feature explicitly not built yet.

---

## Module 1: Docker Scoring Sandbox
| Requirement | Classification | Evidence / Notes |
| --- | --- | --- |
| Execute submissions inside isolated Docker containers | **Implemented but not tested** | `sandbox/docker_runner.py`, `sandbox/Dockerfile.runner`, `sandbox/harness/run_tests.py`; `tests/security/test_docker_sandbox_live.py` (`4` skipped — no Docker daemon) |
| Memory `256 MB`, CPU `1`, PID `128`, timeout `20 s` | **Implemented and tested** (argv/config) / **not live-tested** | `SandboxLimits` + `build_run_argv()` asserted; live enforcement requires Docker host |
| Non-root, `--network=none`, `--read-only`, `--cap-drop=ALL`, `no-new-privileges`, allowlist seccomp, zero host bind mounts, zero secrets | **Implemented and tested** (static/argv) / **not live-tested** | `sandbox/security/seccomp-sandbox.json`, `test_seccomp_and_dockerfile.py`, `test_security_and_reliability.py`; live probes skipped |
| Copy only allowlisted source files & overlay pristine hidden tests | **Implemented and tested** | `sandbox/zip_validator.py`, `sandbox/bundle_builder.py` (`100%` coverage) |
| Four configurable scoring workers initially | **Implemented and tested** | `workers/scoring_worker.py` (`ScoringWorkerPool`, `worker_count=4`) |
| Run each submission 3 times & median-of-three scoring | **Implemented and tested** | `domain/scoring/median.py` (`100%`), `services/scoring_integration.py` (`91%`) |
| On-demand Reactor fix checks | **Partially implemented** | `ScoringIntegrationService.run_reactor_fix_check()` implemented & tested; HTTP `POST /api/v1/reactor-checks` remains provisional `501` pending Member 2/7 contract |
| Judge override for flaky tests with mandatory logged reason | **Implemented and tested** | `POST /api/v1/judge/overrides/tests`, `SubmissionRepository.override_test_result()`, `AuditAction.FLAKY_TEST_OVERRIDDEN` |

## Module 2: Crewmate and Ghost Scoring
| Requirement | Classification | Evidence / Notes |
| --- | --- | --- |
| Organic bug fix: `10 × severity` (explicit metadata only) | **Implemented and tested** | `domain/scoring/crewmate.py`, fails closed with `MissingBugMetadataError` |
| Sabotage bug fix: `+15` | **Implemented and tested** | `domain/scoring/crewmate.py` |
| First three sabotage fixers in zone: `+5` | **Implemented and tested** | `domain/scoring/crewmate.py` |
| All visible tests green: `+5` | **Implemented and tested** | `domain/scoring/crewmate.py` |
| Lint clean, no new warnings: `+5` | **Implemented and tested** *(Member 5 baseline archive pending)* | Static-only `sandbox/lint_checker.py` (`RuffLintChecker`, multiset diff, fail-closed, venv-safe path resolution) wired into `ScoringIntegrationService` and verified in `tests/unit/test_lint_checker.py` |
| Survive round: `+5` | **Implemented and tested** | `domain/scoring/crewmate.py` |
| Ghost fix points: `50%` of normal fix points | **Implemented and tested** | `domain/scoring/ghost.py` |
| Detective scores as Crewmate | **Implemented and tested** | `calculate_detective_round_items()` |
| Double Time: marked hidden test counts double in R5 | **Implemented and tested** | Unit tests & 5-round simulation |

## Module 3: Impostor Scoring and Ledger
| Requirement | Classification | Evidence / Notes |
| --- | --- | --- |
| Minor `10` / Major `20` / Critical `35` sabotage points | **Implemented and tested** | `domain/scoring/impostor.py` |
| Survival share × points, minimum `0.3` | **Implemented and tested** | Exact `Decimal` arithmetic |
| Cascade `1.5×` points | **Implemented and tested** | `domain/scoring/impostor.py` |
| Survive round: `+20` | **Implemented and tested** | `domain/scoring/impostor.py` |
| Successful ejection of Crewmate: `+15` | **Implemented and tested** | `domain/scoring/impostor.py` |
| Impostor organic fixes: `50%` of Crewmate points | **Implemented and tested** | `domain/scoring/impostor.py` |
| Centralized points ledger (immutable, compensating reversals) | **Implemented and tested** | `services/ledger_service.py`, `repositories/ledger_repo.py`, SQLite + PG append-only triggers |
| Mandatory reason on every transaction & manual adjustment | **Implemented and tested** | Pydantic `NonEmptyReason`, DB `CHECK`, API `422` tests |
| Hint `-5`/free `0`, Smear `-15`, Reactor `-10/+10`, sanction `-20` helpers | **Implemented and tested** | `LedgerService` methods + `POST /api/v1/ledger/transactions` |
| Judge strategy score (max `10` per game) | **Implemented and tested** | `POST /api/v1/judge/strategy-scores` (`409` on overflow) |
| Role-leak point voiding | **Implemented and tested** | `POST /api/v1/admin/ledger/role-leak-void` (`ADMIN` only) |
| Hash-chained audit log & full-chain verification (`501+` rows) | **Implemented and tested** | `services/audit_service.py` (`100%` coverage) + `tests/integration/test_audit_chain_full.py` (`550` rows, genesis & intermediate tampering) |

## Module 4: Voting and Tally
| Requirement | Classification | Evidence / Notes |
| --- | --- | --- |
| Ballot: suspect team or Skip + module & time-window dropdowns | **Implemented and tested** | `POST /api/v1/rounds/{round_id}/ballots`, `domain/voting.py` |
| Voting window `27:30–29:00` (server UTC) | **Implemented and tested** | `[voting_open_at_utc, voting_close_at_utc)` |
| One vote per active team; ejected/ghost teams cannot vote | **Implemented and tested** | DB unique constraint + status guard (`403`) |
| One-third valid-vote threshold (exact integer math) | **Implemented and tested** | `votes * 3 >= total_valid_votes` |
| Tie ejects nobody; Skip counts valid, cannot eject | **Implemented and tested** | `domain/voting.py`, `test_voting_engine.py`, `test_voting_service.py` |
| Correct Impostor vote `+20` & evidence bonus `+5` | **Implemented and tested** | Idempotent ledger posting; Red Herrings excluded |
| Moderator confirms/rejects ejection & Member 2 callback | **Implemented and tested** | `POST /api/v1/moderator/rounds/{round_id}/ejection/confirm` (mock Member 2) |

## Module 5: Rankings, Prizes and Certificates
| Requirement | Classification | Evidence / Notes |
| --- | --- | --- |
| Team & zone leaderboards (paginated, anti-spoiler) | **Implemented and tested** | `GET /api/v1/leaderboards/teams`, `/zones`, `/teams/revealed`; zero `role` fields on public routes |
| Own-team score breakdown endpoint | **Implemented and tested** | `GET /api/v1/teams/{team_id}/score` |
| Crewmate & Impostor tie-break rules + `PENDING_JUDGE` | **Partially implemented** | `services/metrics_service.py` (`98%`) wired into live HTTP `RankingService` & `PrizeService` (`R5` passed hidden tests w/ overrides via `round_port`, unreversed paid hints, final non-reactor submission, net `rounds_survived`). **`total_survival_share` remains `Decimal("0.000000")` until Member 3 supplies structured per-sabotage shares** |
| Judge tie-break ruling persistence + DB append-only triggers | **Implemented and tested** | `POST /api/v1/judge/tie-breaks/resolve`, migrations `0003` + `0004` (SQLite triggers tested; PG trigger DDL verified offline) |
| Prize rules (`S >= 60%`, `20% <= S < 60%`, `S < 20% = 5k/3k/2k`) | **Implemented and tested** | `domain/prizes.py`, `GET /api/v1/prizes`; unspecified payouts/currency strictly `None` |
| Certificate list (top per zone + best Detective) | **Implemented and tested** | `GET /api/v1/certificates` |
| Reproducible SHA-256 fingerprint & formula-safe CSV exports | **Implemented and tested** | `GET /api/v1/prizes/export.csv`, `/certificates/export.csv`, `X-Calculation-SHA256` |

## Module 6: Manual Fallbacks
| Requirement | Classification | Evidence / Notes |
| --- | --- | --- |
| `score.py` manual USB submission folder utility | **Implemented and tested** (dry-run & mocked runner) | Refuses host execution (`exit 2`); live Docker execution untested locally |
| Google Forms CSV import compatibility | **Implemented and tested** | `POST /api/v1/admin/votes/import-forms-csv` |
| Google Sheets-compatible vote export | **Implemented and tested** | `GET /api/v1/admin/votes/export.csv` |

## Capacity, Platform, Security & Integrations
| Requirement | Classification | Evidence / Notes |
| --- | --- | --- |
| Durable queue, leases, retries, backoff, dead-letter, restart survival | **Implemented and tested** | `queue/db_queue.py` (`FOR UPDATE SKIP LOCKED` on claim **and** expired-lease reaping on PostgreSQL), `workers/scoring_worker.py` |
| Request & upload rate limiting + backpressure | **Implemented and tested** *(single-process enforced)* | `Settings` fails fast if `api_worker_count > 1` with `rate_limit_backend="memory"`; multi-worker requires `external_gateway` |
| SQLite WAL local DB + Alembic migrations (`0001`–`0004`) | **Implemented and tested** | Upgrade/downgrade/upgrade + `tie_break_rulings` triggers verified |
| PostgreSQL adapter & multi-worker behavior | **Partially implemented** | `psycopg` dialect, `ExactDecimal`, `SKIP LOCKED` claim + reaper SQL compilation, and offline DDL (`11` tables, `3` triggers) verified. **No live Postgres server test run** |
| Redis-compatible queue adapter | **Not implemented** *(intentional)* | Documented in `docs/architecture.md`: PostgreSQL durable lease queue is adequate for 75 teams / 150 connections / 4–8 workers |
| Online SQLite backup, 60 s scheduler, mirror copy, SHA-256 verify & restore check | **Implemented and tested** | `db/backup.py`, `scripts/backup_sqlite.py`, `scripts/amongus-backup.service`, `scripts/amongus-backup.timer`, `tests/unit/test_backup_scheduler.py` |
| ZIP upload security & streaming cap | **Implemented and tested** | `zip_validator.py`, `_read_upload_bounded()`, `0700`/`0600` unextracted staging |
| RBAC & audit logging across all `22` protected live endpoints | **Implemented and tested** | `401` audit test, `403` role/zone tests, `0` Bandit issues |
| OpenAPI documentation & parity | **Implemented and tested** | `docs/openapi.json` matches live `create_app().openapi()` byte-for-byte (`34` paths, `63` schemas) |
| Locust load-test script & benchmark harness | **Implemented and tested** (`httpx` harness baseline) / **Locust not executed** | Re-run recommended after remediation changes & on PostgreSQL |
| Member 1–5, 7, 8 live adapters | **Mock-only** | `integrations/ports/__init__.py`, `integrations/mocks/__init__.py`; `integrations/http/` empty |
| Provisional internal webhooks (`/internal/rounds/*`, `/internal/sabotages`, `/submissions`, `/reactor-checks`) | **Mock-only / `501` stub** | Schema-validated contracts returning `501` |
| `src/amongus_m6/api/dependencies.py` & `src/amongus_m6/cli.py` | **Implemented and tested** | Covered by `tests/unit/test_remediation_guards.py` (`100%` and `83%`) |
