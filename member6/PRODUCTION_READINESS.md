# Production Readiness Assessment — Member 6 (`amongus-m6`)

**Updated:** 2026-12-28 (Post-Remediation)

## Overall Verdict: **NO-GO FOR LIVE PRODUCTION (YET)**
Member 6 has closed all locally resolvable code, trigger, audit-test, lint-pipeline, persisted-metrics (except structured `total_survival_share`), backup-scheduler, PostgreSQL reaper-race, and single-process rate-limit enforcement gaps (`222 passed, 4 skipped`, `90.72%` branch coverage, `0` Bandit/Ruff/mypy issues).

It remains **READY for mock-backed staging, code review, and cross-member integration kickoff**, and **NOT** cleared for live production event execution until every **Blocking** item below is verified with evidence on actual event infrastructure.

---

## Readiness Checklist
| Gate | Status | Evidence / Missing Proof |
| --- | --- | --- |
| Domain formulas & exact `Decimal`/integer arithmetic | **GO** | Pure modules, AST-verified zero infra imports, `90–100%` coverage |
| Ledger immutability, DB triggers (`3` tables), full hash-chain integrity | **GO (local)** | SQLite triggers verified on `score_transactions`, `audit_events`, and `tie_break_rulings` (`0004`); `550`-event genesis + mid-chain tamper test passes; PG DDL verified offline |
| Persisted tie-break metrics on HTTP leaderboard & prize routes | **GO (partial — survival share pending)** | `services/metrics_service.py` wired into `RankingService`/`PrizeService`; `total_survival_share` stays `0.000000` until Member 3 supplies structured data |
| Static lint-baseline verification pipeline (`ruff`) | **GO (Member 5 baseline pending)** | `sandbox/lint_checker.py` (`RuffLintChecker`, static-only, multiset diff, fail-closed) tested & wired into `ScoringIntegrationService` |
| Static security (`bandit`, Ruff `S`, `mypy --strict`) | **GO** | `0` issues across `13,962` LOC, `87` source files, `score.py`, and `scripts/backup_sqlite.py` |
| Single-process rate-limit safety guard | **GO (enforced)** | `Settings` fails fast when `api_worker_count > 1` with `rate_limit_backend="memory"` |
| ZIP/USB intake hardening & CSV formula neutralization | **GO** | Traversal/symlink/dotfile/bomb/allowlist + OWASP CSV tests pass |
| 60 s SQLite backup script, mirror & restore check | **GO (host timer install pending)** | `scripts/backup_sqlite.py` + `amongus-backup.{service,timer}` tested incl. audit-chain restore check |
| OpenAPI spec parity | **GO** | `docs/openapi.json` matches live `create_app().openapi()` byte-for-byte (`34` paths, `63` schemas) |
| Queue architecture decision (PostgreSQL vs Redis) | **GO** | PostgreSQL durable lease queue (`FOR UPDATE SKIP LOCKED` on claim & reaper) selected & documented in `docs/architecture.md`; Redis Streams intentionally omitted |
| **Live Docker sandbox isolation (`pytest -m docker`)** | **NO-GO (unverified)** | Docker daemon absent locally; `4` live probes skipped. Must run on hardened worker host (gVisor/Kata recommended) |
| **PostgreSQL 16 + `uvicorn --workers 4` + gateway limiter** | **NO-GO (unverified)** | Only offline DDL & SQL compilation verified; no live PostgreSQL server or reverse-proxy limiter tested |
| **150-user + hard-stop burst SLA (`< 250 ms` p95)** | **NO-GO on single SQLite WAL** | Prior baseline hit `p95 = 4.57–6.03 s` under upload `fsync` contention; needs PostgreSQL + 4 workers + edge limiter + re-benchmark |
| **Sibling integrations (Members 1–5, 7, 8)** | **NO-GO (mock-only)** | `5` webhooks remain `501`; live HTTP adapters not built yet ([INTEGRATION_PENDING.md](INTEGRATION_PENDING.md)) |
| **Specification freeze (prize amounts, ambiguities)** | **NO-GO (pending committee)** | `12` open items in [docs/ambiguities.md](docs/ambiguities.md); `S >= 60%` & `20–60%` payouts strictly `None` |

---

## Promotion Criteria (To Flip Verdict from NO-GO → GO)
1. **Sandbox proof:** Build `sandbox/Dockerfile.runner` on the event worker host and pass `pytest -m docker` (network drop, OOM kill, PID cap, `20 s` timeout kill, seccomp block, cleanup).
2. **Database & worker scale proof:** Deploy PostgreSQL 16 + `API_WORKER_COUNT=4` + `RATE_LIMIT_BACKEND=external_gateway` (edge rate limiter), run Alembic `upgrade head`, and execute `load_tests/locustfile.py` (`150` users + `75`-team burst) hitting target p95 latency.
3. **Mock-round timing proof:** Run `12` real Docker-scored submissions in **under 3 minutes** on target event hardware.
4. **Live peer integration:** Wire Members 1–5, 7, and 8 (including Member 3 structured `total_survival_share` and Member 5 baseline archive) per [INTEGRATION_PENDING.md](INTEGRATION_PENDING.md) and rehearse R1–R5 end to end.
5. **Committee sign-off:** Freeze all `12` items in [docs/ambiguities.md](docs/ambiguities.md) (especially prize amounts/currency).
6. **Operational rehearsal:** Enable `scripts/amongus-backup.timer` (or `pg_basebackup` on PostgreSQL) and rehearse a `< 3 min` standby failover per [docs/disaster_recovery.md](docs/disaster_recovery.md).
