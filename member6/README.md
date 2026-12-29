# Among Us Live — Member 6 (Sandbox, Scoring, Voting and Prize Engine)

Backend service for **Member 6** of the Among Us Live Event. This repository covers **Member 6 only** (not the complete eight-member event platform): submission intake, isolated Docker sandbox runner architecture, deterministic scoring engine, hash-chained centralized points ledger, voting/tally engine, leaderboards and tie-breaks, prize/certificate evaluation, staff admin APIs, offline/manual fallbacks, backups, disaster recovery documentation, and synthetic load-test tooling.

> **Disclaimer:** This service is **not** production-ready and has **not** been integrated with live sibling modules (Members 1–5, 7, and 8), validated against a live Docker daemon, or load-tested on PostgreSQL 16 with multiple API workers. See [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md) and [REMAINING_ISSUES.md](REMAINING_ISSUES.md) before any event deployment.

---

## Development Status

**Independent implementation completed; sibling integration and production validation pending.**

| Area | Status | Notes |
| --- | --- | --- |
| Overall Member 6 scope (Modules 1–6) | **Implemented / Locally Tested** | Verified standalone using deterministic mock adapters (`0.16.1` Remediation baseline) |
| Automated unit, integration, contract & security tests | **Locally Tested** | `222 passed, 4 skipped`, `90.72%` branch coverage (prior Final Audit baseline: `212 passed, 4 skipped`, `90.35%`) |
| Static formatting, typing & security checks | **Locally Tested** | Ruff, MyPy (`--strict`), and Bandit (`0` Low/Medium/High findings) pass |
| Docker sandbox runtime isolation | **Pending Live Validation** | Image, harness, seccomp profile & runner implemented; `4` live container tests skipped (no Docker daemon) |
| PostgreSQL 16 multi-worker concurrency | **Pending Live Validation** | Offline DDL (`11` tables, `3` triggers) & `SKIP LOCKED` SQL compilation verified; no live PostgreSQL server run |
| Redis Streams queue adapter | **Not Implemented** | `QUEUE_BACKEND=redis` raises `NotImplementedError`; PostgreSQL durable lease queue is the selected design |
| Sibling integrations (Members 1–5, 7, 8) | **Mock-only / Pending** | Protocol ports + in-memory mocks only; `5` provisional HTTP endpoints return `501 Not Implemented` |
| Live-event production readiness | **NO-GO (Pending Validation)** | Requires Docker worker host, PostgreSQL + edge rate limiting, peer integrations, and committee sign-off |

---

## Feature Overview

Status legend:
- **Locally Tested** — Implemented and verified by automated unit, integration, contract, or security tests in this environment.
- **Implemented** — Code, config, or assets exist; full runtime behavior depends on external infrastructure or peer artifacts.
- **Simulated** — Exercised using mock adapters or synthetic delays rather than live Docker / production services.
- **Mock-only** — Protocol interface and deterministic in-memory mock exist; live adapter does not.
- **Pending** — Requires external infrastructure, peer contracts, or committee approval before completion.
- **Not Implemented** — Explicitly omitted.

| Module / Capability | Status | Evidence & Remaining Caveats |
| --- | --- | --- |
| 1. Docker sandbox architecture & submission management | **Implemented / Locally Tested** *(live Docker Pending)* | Streaming bounded ZIP validation, unextracted `0700`/`0600` staging, tar bundle builder, `Dockerfile.runner`, immutable harness, allowlist seccomp, `DockerSandboxRunner` argv/unit tests, `4`-worker pool, `3`-run median-of-three. Live container tests (`tests/security/test_docker_sandbox_live.py`) skipped because `/var/run/docker.sock` is unavailable; `POST /api/v1/submissions` and `POST /api/v1/reactor-checks` remain provisional `501`. |
| 2. Scoring engine (Crewmates, Ghosts, Detectives, Impostors) | **Locally Tested** | Pure exact-`Decimal` engine (`src/amongus_m6/domain/scoring/`) with zero FastAPI/SQLAlchemy/Docker imports; organic `10 × severity`, sabotage `+15` / first-three `+5`, visible-green `+5`, lint `+5`, survival `+5`, Ghost `50%`, Detective-as-Crewmate, Round 5 Double Time, Impostor `10/20/35 × max(share, 0.3)`, Cascade `1.5×`, Impostor survival `+20`, ejection `+15`, Impostor organic `50%`. Static `RuffLintChecker` is implemented and locally tested, awaiting Member 5's baseline archive/warning counts for live event repos. |
| 3. Centralized hash-chained points ledger | **Locally Tested** | Append-only `score_transactions`, `audit_events`, and `tie_break_rulings` tables with DB-level triggers (SQLite verified; PostgreSQL DDL verified offline), idempotency keys, compensating reversals, mandatory reasons, Hint (`-5`/free `0`), Smear (`-15`), Reactor (`-10/+10`), sanction (`-20`), strategy cap (`10.00`/game), `ADMIN`-only role-leak voiding, and `550`-event full-chain tamper verification (`tests/integration/test_audit_chain_full.py`). |
| 4. Voting, quorum, Skip & ejection logic | **Locally Tested** *(live Member 2 callback Mock-only)* | UTC window `[27:30, 29:00)`, one vote per active team (ejected/ghost rejected), exact integer `1/3` quorum (`votes * 3 >= total_valid_votes`), Skip valid / cannot eject, tie ejects nobody, `+20` Impostor / `+5` evidence bonuses (excluding Red Herrings), two-step moderator confirm/reject with mandatory reject reason. |
| 5. Leaderboards & tie-break engine | **Locally Tested** *(partial metric Pending)* | Paginated anti-spoiler public team/zone leaderboards (zero `role` fields), `ADMIN`/`JUDGE` revealed leaderboard, Crewmate/Impostor tie-breaks, `PENDING_JUDGE` flagging, persisted judge tie-break rulings. Persisted `round_5_hidden_tests_passed` (honoring overrides via `round_port`), unreversed paid `hint_tokens_used`, `final_submission_at_utc`, and net `rounds_survived` are wired into HTTP routes via `services/metrics_service.py`; `total_survival_share` remains `Decimal("0.000000")` until Member 3 supplies structured per-sabotage share data. |
| 6. Prize evaluation, certificates & CSV exports | **Locally Tested** *(committee amounts Pending)* | Exact integer surviving-Impostor-share brackets (`S >= 60%`, `20% <= S < 60%`, `S < 20% = 5000/3000/2000`), unspecified branch amounts & currency intentionally left `None`, `TOP_TEAM_IN_ZONE` & `BEST_DETECTIVE` certificates, SHA-256 `calculation_sha256` fingerprinting, OWASP formula-injection-safe CSV exports. |
| 7. Admin APIs & manual `score.py` fallback | **Locally Tested** *(live Docker run Pending)* | Staff RBAC routes for adjustments, strategy scores, flaky-test overrides, role-leak voids, audit reads, and queue metrics. Repo-root `score.py` validates USB-drop folders and refuses host execution (`--dry-run` and mocked runner tested; live Docker execution untested). |
| 8. Google Forms / Sheets fallback workflows | **Locally Tested** | Atomic Google Forms CSV ballot import (`dry_run`, duplicate/post-tally guards) and formula-safe Google Sheets-compatible CSV tally export. |
| 9. Rate limiting, backup & disaster recovery docs | **Locally Tested** *(timer install Pending)* | Pure-ASGI sliding-window in-memory `RateLimitMiddleware` (single-process enforced by `Settings`), online SQLite WAL backup (`src/amongus_m6/db/backup.py`), `scripts/backup_sqlite.py` (`--once`, `--loop --interval 60`, `--secondary-dir`, `--verify-only`, `--restore-check` with audit-chain verification), systemd timer/service templates, and `docs/disaster_recovery.md`. Host timer installation and live `< 3 min` failover drill remain pending. |
| 10. Automated testing, API docs & synthetic load testing | **Locally Tested / Simulated** | OpenAPI snapshot matches live app (`34` paths / `34` operations / `63` schemas). `load_tests/run_benchmark.py` ran up to `150` concurrent users + burst against single-process SQLite WAL; `12`-submission worker test used a **simulated** `4.5 s/sub` delay (not live Docker). `load_tests/locustfile.py` is included but Locust is not installed here. |
| Sibling adapters (Members 1–5, 7, 8) | **Mock-only** | `src/amongus_m6/integrations/http/` contains no live adapter modules yet. |
| Redis Streams queue adapter | **Not Implemented** | Deferred in favor of PostgreSQL `FOR UPDATE SKIP LOCKED` lease queue (see [docs/architecture.md](docs/architecture.md)). |

---

## Architecture Overview

Member 6 is structured as a **modular monolith with a decoupled worker plane** following Ports & Adapters:

1. **Domain (`src/amongus_m6/domain/`)** — Pure Python business rules (`contracts.py`, `enums.py`, `scoring/`, `voting.py`, `rankings.py`, `prizes.py`, `manual_fallbacks.py`) with zero FastAPI, SQLAlchemy, or Docker imports, reused by both the API server and `score.py`.
2. **Services (`src/amongus_m6/services/`)** — Use-case orchestration, transaction boundaries, RBAC checks, idempotency, hash-chained audit logging, and persisted tie-break metric aggregation.
3. **Ports & Adapters (`repositories/`, `queue/`, `sandbox/`, `integrations/`)** — Structural `typing.Protocol` interfaces separating business logic from SQLAlchemy, Docker CLI, and sibling module adapters.
4. **API Tier (`src/amongus_m6/api/`)** — Versioned FastAPI REST layer (`/api/v1`), strict Pydantic v2 schemas, RFC 7807 error responses, pure-ASGI security/body-limit/rate-limit middleware, and health/readiness probes. **Participant code is never executed inside the API process.**
5. **Worker Plane (`src/amongus_m6/workers/`)** — Configurable `ScoringWorkerPool` (default `4` workers) claiming durable lease-backed jobs from `submission_jobs`, renewing leases via heartbeat, recovering expired leases, and invoking the isolated sandbox runner.

See [docs/architecture.md](docs/architecture.md) for the full capacity model and queue architecture decision.

---

## Technology Stack

Core dependencies defined in [pyproject.toml](pyproject.toml) (Python `>=3.12,<3.13`):

- **API & Validation:** FastAPI `>=0.115.0,<1.0.0`, Uvicorn `[standard] >=0.30.0,<1.0.0`, Pydantic `>=2.9.0,<3.0.0`, `pydantic-settings >=2.5.0,<3.0.0`, `python-multipart >=0.0.12,<1.0.0`
- **Database & Migrations:** SQLAlchemy `>=2.0.35,<3.0.0`, Alembic `>=1.13.3,<2.0.0`
- **Logging & HTTP:** `structlog >=24.4.0,<26.0.0`, `httpx >=0.27.2,<1.0.0`
- **Optional Extras:**
  - `postgres`: `psycopg[binary] >=3.2.0,<4.0.0` *(offline DDL verified; live PostgreSQL server not yet tested)*
  - `redis`: `redis >=5.1.0,<6.0.0` *(dependency extra reserved; Redis queue adapter is **not implemented**)*
  - `sandbox`: `docker >=7.1.0,<8.0.0` *(Docker CLI runner implemented; live Docker daemon not yet tested)*
  - `dev`: `pytest`, `pytest-asyncio`, `pytest-cov`, `ruff`, `mypy`, `bandit`, `httpx2`

---

## Project Structure

```text
.
├── README.md
├── CHANGELOG.md
├── INTEGRATION_PENDING.md
├── FINAL_DELIVERY_AUDIT.md        # Earlier audit snapshot (212 passed / 90.35%)
├── TEST_RESULTS.md                # Latest remediation test results (222 passed / 90.72%)
├── FEATURE_COMPLETION_MATRIX.md
├── REMAINING_ISSUES.md
├── PRODUCTION_READINESS.md
├── pyproject.toml
├── Makefile
├── .env.example
├── alembic.ini
├── Dockerfile                     # Non-root API image (no Docker socket)
├── docker-compose.yml             # Dev Compose (SQLite default; optional postgres/redis profiles)
├── docker-compose.prod.example.yml
├── score.py                       # Manual USB-drop fallback CLI (Docker-only; refuses host exec)
├── docs/                          # Architecture, security, DR, perf, contracts, OpenAPI snapshot
├── migrations/
│   └── versions/
│       ├── 0001_initial_schema.py
│       ├── 0002_job_backoff_column.py
│       ├── 0003_tie_break_rulings.py
│       └── 0004_tie_break_append_only_triggers.py
├── sandbox/
│   ├── Dockerfile.runner          # Non-root (65534:65534) pytest runner image
│   ├── README.md
│   ├── harness/run_tests.py       # Immutable read-only tar extractor & nonce JSON emitter
│   └── security/seccomp-sandbox.json
├── scripts/
│   ├── README.md
│   ├── backup_sqlite.py           # 60s WAL-safe backup, mirror, verify & restore-check CLI
│   ├── amongus-backup.service     # systemd oneshot template
│   └── amongus-backup.timer       # systemd 60s timer template
├── load_tests/
│   ├── bench_server.py
│   ├── locustfile.py
│   ├── run_benchmark.py
│   └── latest_results.json
├── src/amongus_m6/
│   ├── api/                       # Middleware, dependencies, v1 routers & schemas
│   ├── cli.py                     # Uvicorn launcher entrypoint
│   ├── core/                      # Settings, DI container, clock, errors, logging, security
│   ├── db/                        # Engine/session manager, ORM models, types, SQLite backup
│   ├── domain/                    # Pure contracts, enums, scoring/, voting, rankings, prizes
│   ├── integrations/              # ports/, mocks/, and empty http/ placeholder
│   ├── queue/                     # Queue port & authoritative DB lease queue (db_queue.py)
│   ├── repositories/              # SQLAlchemy repositories
│   ├── sandbox/                   # ZIP validator, tar builder, Docker runner, RuffLintChecker
│   ├── services/                  # Business orchestration & metrics_service.py
│   └── workers/                   # ScoringWorkerPool
└── tests/                         # unit/, integration/, contract/, security/
```

---

## Local Setup and Installation

Requires **Python 3.12** (tested locally on Python `3.12.16` with `uv`).

```bash
# 1. Create Python 3.12 virtual environment and install dev dependencies
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"

# 2. Create local environment file (no hardcoded secrets; review values before starting)
cp .env.example .env

# 3. Apply SQLite WAL database migrations (0001 -> 0004)
.venv/bin/alembic upgrade head

# 4. Run the FastAPI server (mock adapters, SQLite WAL, sandbox disabled by default)
.venv/bin/uvicorn amongus_m6.main:app --host 127.0.0.1 --port 8000 --reload
```

Equivalent `Makefile` shortcuts: `make install`, `make migrate`, `make run`, `make test`, `make lint`, `make format-check`, `make typecheck`, `make security`, `make check`.

Useful standalone CLIs:

```bash
# Manual USB-drop fallback CLI (refuses host execution when Docker is unavailable)
.venv/bin/python score.py --help

# Scheduled/one-shot SQLite WAL online backup & restore verifier
.venv/bin/python scripts/backup_sqlite.py --help
```

---

## Docker Compose Setup

```bash
# Default: API tier only with SQLite WAL named volume (SANDBOX_ENABLED=false, no Docker socket)
docker compose up --build

# Optional: start PostgreSQL 16 (and/or Redis container) alongside the API for local testing
python3 -c "import secrets; print('POSTGRES_PASSWORD=' + secrets.token_urlsafe(24))" >> .env
docker compose --profile postgres up --build
```

> **Important caveats:**
> - `docker compose config --quiet` passed during local verification, but **no live container build or Docker daemon execution was run in this environment**.
> - The optional `redis` / `full` profile starts a Redis container only; **Member 6's Redis Streams queue adapter is not implemented**, so keep `QUEUE_BACKEND=db`.
> - [docker-compose.prod.example.yml](docker-compose.prod.example.yml) intentionally fails closed when `${DATABASE_URL}` / `${REDIS_URL}` / `${INTERNAL_SERVICE_TOKEN}` are unset and currently includes a placeholder `QUEUE_BACKEND: redis` line that must be changed to `QUEUE_BACKEND: db` (or implemented) before use.

To build the sandbox runner image on a **separate Docker-enabled worker host**:

```bash
docker build -f sandbox/Dockerfile.runner -t amongus-m6-runner:local sandbox/
```

---

## Environment Variables and Configuration

Configuration is managed via Pydantic Settings in [src/amongus_m6/core/config.py](src/amongus_m6/core/config.py) and templated in [.env.example](.env.example). Never commit `.env` or place real secrets in templates.

| Group | Variables & Defaults | Notes |
| --- | --- | --- |
| Identity & runtime | `SERVICE_NAME=amongus-m6`, `SERVICE_VERSION=0.1.0`, `APP_ENV=development`, `DEBUG=false`, `API_HOST=127.0.0.1`, `API_PORT=8000`, `API_WORKER_COUNT=1`*, `API_V1_PREFIX=/api/v1` | `APP_ENV=staging\|production` forbids `DEBUG=true`, `AUTH_MODE=mock`, and `*` CORS origins; `production` also forbids `mock` adapters |
| Logging | `LOG_LEVEL=INFO`, `LOG_FORMAT=console` (`json` default in code) | Structured `structlog` output with sensitive-key scrubbing |
| Database | `DATABASE_URL=sqlite:///./data/amongus_m6.db`, `DATABASE_SCHEMA=`, `DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`, `DB_ECHO=false` | `DATABASE_SCHEMA` applies to PostgreSQL only (e.g., `scoring`) |
| Queue | `QUEUE_BACKEND=db`, `REDIS_URL=` | Keep `db`; `redis` raises `NotImplementedError` |
| Auth & HTTP security | `AUTH_MODE=mock`, `INTERNAL_SERVICE_TOKEN=`, `JWT_SECRET_KEY=`, `JWT_ALGORITHM=HS256`, `CORS_ALLOWED_ORIGINS=[]`, `MAX_REQUEST_BODY_BYTES=6291456` | `INTERNAL_SERVICE_TOKEN` (`>= 32` chars) required in `staging`/`production` or when `AUTH_MODE=live`; `JWT_SECRET_KEY` must be `>= 32` chars when set |
| Rate limiting | `RATE_LIMIT_ENABLED=true`, `RATE_LIMIT_BACKEND=memory`*, `RATE_LIMIT_WINDOW_SECONDS=60`*, `API_RATE_LIMIT_PER_WINDOW=120`*, `UPLOAD_RATE_LIMIT_PER_WINDOW=10`* | **Startup invariant:** `RATE_LIMIT_ENABLED=true` with `RATE_LIMIT_BACKEND=memory` fails fast if `API_WORKER_COUNT > 1`; use `external_gateway` behind a shared reverse-proxy limiter |
| Sandbox & intake | `SANDBOX_ENABLED=false`, `SANDBOX_IMAGE=amongus-m6-runner:local`, `SANDBOX_MEMORY_LIMIT=256m`, `SANDBOX_CPU_LIMIT=1.0`, `SANDBOX_PIDS_LIMIT=128`, `SANDBOX_TIMEOUT_SECONDS=20`, `SANDBOX_RUNS_PER_SUBMISSION=3`, `SCORING_WORKER_COUNT=4`, `MAX_UPLOAD_BYTES=5242880`, `MAX_UNCOMPRESSED_BYTES=26214400`, `MAX_ZIP_ENTRIES=200`, `MAX_ZIP_FILE_BYTES=5242880`, `MAX_ZIP_COMPRESSION_RATIO=50`, `STAGING_DIR=./data/staging`, `MAX_QUEUE_DEPTH=500` | `SANDBOX_ENABLED=true` must only run on an isolated worker host |
| Round timing (seconds) | `HARD_STOP_OFFSET_SECONDS=1320` (`22:00`), `VOTING_OPEN_OFFSET_SECONDS=1650` (`27:30`), `VOTING_CLOSE_OFFSET_SECONDS=1740` (`29:00`) | Must satisfy `hard_stop <= voting_open < voting_close` |
| Sibling adapters | `INTEGRATION_MODE=mock`, `MEMBER_1_ADAPTER`–`MEMBER_5_ADAPTER`, `MEMBER_7_ADAPTER`, `MEMBER_8_ADAPTER` (`mock`) | Any non-`mock` value raises `NotImplementedError` until live HTTP adapters are built |
| Compose Postgres profile | `POSTGRES_DB=amongus_m6`, `POSTGRES_USER=amongus_m6`, `POSTGRES_PASSWORD=` | Used only with `docker compose --profile postgres` / `full` |

*\*Present in `Settings` ([src/amongus_m6/core/config.py](src/amongus_m6/core/config.py)); add to `.env` when overriding defaults.*

---

## API Documentation and Endpoints

Interactive Swagger UI (`/docs`), ReDoc (`/redoc`), and `/openapi.json` are enabled in non-production environments and disabled when `APP_ENV=production`. The committed snapshot [docs/openapi.json](docs/openapi.json) matches `create_app().openapi()` byte-for-byte (**`34` paths, `34` operations, `63` schemas**). Detailed request/response examples live in [docs/integration_endpoints_guide.md](docs/integration_endpoints_guide.md).

### Health & System (Public — 4 endpoints)
- `GET /health` — basic health check
- `GET /health/live` — liveness probe
- `GET /health/ready` — readiness probe (DB, queue, and enabled sandbox)
- `GET /api/v1/system/info` — non-sensitive service metadata

### Submissions & Jobs (Live — 4 endpoints; Provisional `501` — 2 endpoints)
- `POST /api/v1/submissions/upload` — upload bounded team ZIP into the durable queue (`202 Accepted`)
- `GET /api/v1/submissions/{submission_id}` — authenticated team/staff submission status
- `GET /api/v1/jobs/{job_id}` — durable scoring job status
- `POST /api/v1/submissions/{submission_id}/cancel` — cancel an unstarted queued submission
- `POST /api/v1/submissions` — **`[PROVISIONAL 501]`** metadata-only submission intake
- `POST /api/v1/reactor-checks` — **`[PROVISIONAL 501]`** on-demand Reactor fix check trigger *(underlying `ScoringIntegrationService.run_reactor_fix_check()` is implemented and tested)*

### Ledger, Scoring & Staff Admin (Live — 9 endpoints; Provisional `501` — 3 endpoints)
- `GET /api/v1/teams/{team_id}/score` — owner team or `ADMIN`/`JUDGE` exact-`Decimal` score breakdown
- `POST /api/v1/ledger/transactions` — post immutable ledger transaction (`ADMIN`, `JUDGE`, `SERVICE_INTERNAL`)
- `POST /api/v1/judge/strategy-scores` — award strategy points (`max 10.00`/game; `ADMIN`/`JUDGE`)
- `POST /api/v1/judge/overrides/tests` — flaky-test override with mandatory reason (`ADMIN`/`JUDGE`)
- `POST /api/v1/admin/ledger/role-leak-void` — compensating role-leak void (`ADMIN` only)
- `GET /api/v1/admin/audit-events` — append-only hash-chained audit trail (`ADMIN`/`JUDGE`)
- `GET /api/v1/admin/queue/metrics` — queue depth, lane counts, and backpressure utilization (`ADMIN`/`JUDGE`/zone `MODERATOR`)
- `POST /api/v1/admin/votes/import-forms-csv` — Google Forms fallback CSV import (`ADMIN`/`JUDGE`/zone `MODERATOR`)
- `GET /api/v1/admin/votes/export.csv` — Google Sheets-compatible CSV tally export (`ADMIN`/`JUDGE`/zone `MODERATOR`)
- `POST /api/v1/internal/rounds/start` — **`[PROVISIONAL 501]`** Member 2 round-start trigger
- `POST /api/v1/internal/rounds/{round_id}/end` — **`[PROVISIONAL 501]`** Member 2 hard-stop/tally trigger
- `POST /api/v1/internal/sabotages` — **`[PROVISIONAL 501]`** Member 3 sabotage event ingest

### Voting & Ejection (Live — 4 endpoints)
- `POST /api/v1/rounds/{round_id}/ballots` — cast active-team ballot within server UTC `[27:30, 29:00)`
- `POST /api/v1/rounds/{round_id}/tally` — tally zone ballots and create pending ejection
- `GET /api/v1/rounds/{round_id}/vote-result` — fetch zone vote tally (`ADMIN`/`JUDGE`/zone `MODERATOR`)
- `POST /api/v1/moderator/rounds/{round_id}/ejection/confirm` — confirm or reject ejection (`ADMIN`/zone `MODERATOR`)

### Leaderboards, Prizes, Certificates & Tie-Breaks (Live — 8 endpoints)
- `GET /api/v1/leaderboards/teams` — public anti-spoiler team leaderboard (paginated, zero `role` fields)
- `GET /api/v1/leaderboards/zones` — public zone leaderboard (`sum` or `average`, paginated)
- `GET /api/v1/leaderboards/teams/revealed` — finale revealed leaderboard with roles (`ADMIN`/`JUDGE`)
- `GET /api/v1/prizes` — post-round-5 prize evaluation (`ADMIN`/`JUDGE`)
- `GET /api/v1/prizes/export.csv` — formula-safe prizes CSV + `X-Calculation-SHA256` (`ADMIN`/`JUDGE`)
- `GET /api/v1/certificates` — `TOP_TEAM_IN_ZONE` & `BEST_DETECTIVE` list (`ADMIN`/`JUDGE`)
- `GET /api/v1/certificates/export.csv` — formula-safe certificates CSV + `X-Calculation-SHA256` (`ADMIN`/`JUDGE`)
- `POST /api/v1/judge/tie-breaks/resolve` — persist immutable judge tie-break ruling (`ADMIN`/`JUDGE`)

---

## Testing and Quality Checks

Run the full verification suite locally:

```bash
.venv/bin/ruff format --check src tests score.py sandbox/harness scripts migrations/versions/0003_tie_break_rulings.py migrations/versions/0004_tie_break_append_only_triggers.py
.venv/bin/ruff check src tests score.py sandbox/harness scripts migrations/versions/0003_tie_break_rulings.py migrations/versions/0004_tie_break_append_only_triggers.py
.venv/bin/mypy
.venv/bin/mypy score.py
.venv/bin/mypy scripts/backup_sqlite.py
.venv/bin/bandit -c pyproject.toml -r src score.py sandbox/harness scripts
.venv/bin/pytest --cov=amongus_m6 --cov-report=term-missing:skip-covered
```

*(Note: `make check` runs the core `src`/`tests` subset only; the commands above cover `score.py`, `sandbox/harness`, `scripts`, and migrations `0003`–`0004` as well. Pre-existing `ruff` notices remain in historical migrations `0001_initial_schema.py` and `0002_job_backoff_column.py`, which were intentionally left unchanged.)*

### Verified Local Results

> **Report reconciliation:** The repository contains both the earlier **Final Delivery Audit** snapshot ([FINAL_DELIVERY_AUDIT.md](FINAL_DELIVERY_AUDIT.md): `212 passed, 4 skipped`, `90.35%` branch coverage, `13,215` LOC scanned) and the newer **Remediation (`0.16.1`)** verification report ([TEST_RESULTS.md](TEST_RESULTS.md): **`222 passed, 4 skipped`**, **`90.72%`** branch coverage, `13,962` LOC scanned). All figures below reflect local/offline runs on Python `3.12.16` (Linux, Intel Core i7-7700HQ, `15 GiB` RAM, SATA SSD).

| Check | Result (Latest Remediation Run — `TEST_RESULTS.md`) | Earlier Audit Baseline (`FINAL_DELIVERY_AUDIT.md`) |
| --- | --- | --- |
| `pytest --cov=amongus_m6` | **`222 passed, 4 skipped`** (`15.48 s`, `filterwarnings = ["error"]`) | `212 passed, 4 skipped` (`14.56 s`) |
| Branch coverage | **`90.72%`** (threshold `>= 80%`) | `90.35%` |
| Skipped tests | `4` live Docker probes in `tests/security/test_docker_sandbox_live.py` (no Docker daemon) | Same `4` skipped |
| `ruff format --check` & `ruff check` | **PASS** (`133` files formatted, `0` errors) | **PASS** (`126` files) |
| `mypy --strict` | **PASS** (`87` source files + `score.py` + `scripts/backup_sqlite.py`) | **PASS** (`85` source files + `score.py`) |
| `bandit` | **PASS** (`0` Low/Medium/High across `13,962` LOC; `9` scoped `#nosec` markers) | **PASS** (`0` findings across `13,215` LOC) |
| OpenAPI snapshot parity | **PASS** (`34` paths, `34` operations, `63` schemas match byte-for-byte) | **PASS** (identical) |
| SQLite migrations | **PASS** (`0001`–`0004` upgrade/downgrade/upgrade + `tie_break_rulings` triggers) | **PASS** (`0001`–`0003`) |
| PostgreSQL offline DDL (`upgrade head --sql`) | **PASS** (`12,916` bytes, `11` tables, `3` append-only trigger functions) | **PASS** (`12,271` bytes, `2` triggers) |

Live Docker container tests (to run only on a Docker-enabled isolated worker host):

```bash
.venv/bin/pytest -m docker tests/security/test_docker_sandbox_live.py
```

---

## Performance Test Results

> **Synthetic & local benchmark notice:** All numbers below were collected with [load_tests/run_benchmark.py](load_tests/run_benchmark.py) against a **single-process `uvicorn` server (`1` worker) on SQLite WAL (`PRAGMA synchronous=FULL`)** using `75` seeded teams, `150` tokens, `600` baseline ledger rows, and synthetic `50 ms` think time (`40%` leaderboard, `10%` zone leaderboard, `20%` own score, `10%` ZIP upload, `10%` queue metrics, `10%` audit events). Raw data is stored in [load_tests/latest_results.json](load_tests/latest_results.json) (captured `2026-12-28T04:27:51Z`). **These results do NOT prove live 150-user production readiness** and were **not** re-run after Remediation `0.16.1` added persisted tie-break metric reads on leaderboard/prize routes.

| Stage | Total Reqs | RPS | Unexpected `5xx` | Status Counts | p50 | p95 | p99 | CPU (1-core eq.) | Peak RSS |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `users_25` | 1,738 | 285.67 | `0` | `200`: 1,564, `202`: 174 | 27.83 ms | 100.19 ms | 130.30 ms | 100.10% | 100.69 MB |
| `users_50` | 1,338 | 214.33 | `0` | `200`: 1,200, `202`: 138 | 112.18 ms | 482.64 ms | 693.61 ms | 78.81% | 104.02 MB |
| `users_100` | 622 | 98.52 | `0` | `200`: 558, `202`: 64 | 486.78 ms | 3,164.05 ms | 4,503.66 ms | 36.90% | 105.02 MB |
| `users_150` | 1,011 | 113.02 | `0` | `200`: 911, `202`: 100 | 596.48 ms | **4,567.44 ms** (~`4.57 s`) | 5,760.79 ms | 45.61% | 109.39 MB |
| `users_150_burst` (+75 uploads + 75 ballots) | 772 | 82.71 | `0` | `200`: 563, `201`: 75, `202`: 24, `429`: 110 | 1,315.20 ms | **6,025.18 ms** (~`6.03 s`) | 7,424.83 ms | 35.03% | 109.89 MB |

*The `110` HTTP `429` responses in `users_150_burst` are intentional backpressure once the durable queue reached `max_queue_depth=500`. All `75/75` simultaneous ballots returned `201 Created`.*

Worker, restart, and recovery scenarios from the same run:
- **Server restart with queued jobs:** `active_depth_before=500`, `active_depth_after=500` (zero lost jobs).
- **`12` submissions (`4` workers, *SIMULATED* `3 × 1.5 s = 4.5 s/sub`):** **`13.61 s`** (`0` duplicates, `12` ledger transactions, `99.23%` theoretical utilization). **Not executed with live Docker containers.**
- **Worker restart / expired-lease recovery:** `2` expired leases reclaimed, `4/4` recovered jobs processed, `0` duplicates.

*(Earlier Phase 15 optimization iterations, including the Run 4 baseline `p95=5.15 s / 6.31 s`, are documented in [docs/performance_report.md](docs/performance_report.md). Locust is not installed locally; [load_tests/locustfile.py](load_tests/locustfile.py) is ready to run on target event infrastructure.)*

---

## Security and Sandbox Limitations

Controls implemented and verified statically or via unit/security tests (see [docs/security.md](docs/security.md)):
- **Defense-in-depth intake:** Streaming body-size caps, strict ZIP & USB validation (traversal, symlink, FIFO, setuid, dotfile, encrypted-entry, ratio/bomb, and allowlist enforcement), unextracted `0700`/`0600` staging.
- **Hardened sandbox design:** Non-root `65534:65534`, `--network=none`, `--ipc=none`, `--read-only`, `--cap-drop=ALL`, `no-new-privileges`, allowlist seccomp profile (`sandbox/security/seccomp-sandbox.json`), `256 MB` RAM / `1 CPU` / `128 PIDs` / `20 s` timeout, tmpfs `noexec,nosuid,nodev`, zero host bind mounts, stripped CLI env, nonce-framed JSON result verification.
- **Application & data integrity:** RBAC across all `22` protected live routes (automated `401` audit), log secret scrubbing, defensive HTTP headers, OWASP CSV formula neutralization, hash-chained audit trail (`AuditService.verify_chain()` verifies full history), and DB-level append-only triggers.

> **Security limitations:**
> - **Docker alone is not a complete security boundary.** Containers share the host Linux kernel and do not eliminate kernel-escape risk. Co-locating untrusted execution with the API/DB host is unsafe.
> - **Live Docker isolation is unverified** in this environment (`4` tests in `tests/security/test_docker_sandbox_live.py` skipped).
> - **Rate limiting is in-memory and per-process.** Multi-worker deployments require an external shared gateway limiter (`RATE_LIMIT_BACKEND=external_gateway`).

---

## Database and Queue Architecture

- **SQLite WAL (local / dev / single-host fallback):** Configured with `PRAGMA journal_mode=WAL`, `synchronous=FULL`, `foreign_keys=ON`, `busy_timeout=5000`, lock-free reads, and serialized short `BEGIN IMMEDIATE` writes. Suitable for local development, tests, and small rehearsals — **not** the recommended production concurrency backend for `150` concurrent connections with upload bursts (measured `p95 = 4.57–6.03 s` due to `fsync` serialization).
- **PostgreSQL 16+ (recommended for live events):** `psycopg` v3 dialect support, optional `DATABASE_SCHEMA` namespace (e.g., `scoring`), exact `NUMERIC(12, 2)` points columns, and MVCC writes. **Live PostgreSQL 16 multi-worker testing remains pending** (only offline DDL compilation has been verified).
- **Migrations (`migrations/versions/0001`–`0004`):** `10` application tables (`submissions`, `submission_jobs`, `test_results`, `score_transactions`, `ballots`, `vote_results`, `ejections`, `audit_events`, `idempotency_keys`, `tie_break_rulings`) plus `alembic_version`, with append-only triggers on `score_transactions`, `audit_events`, and `tie_break_rulings`.
- **Queue architecture:** `DbQueueAdapter` (`src/amongus_m6/queue/db_queue.py`) persists authoritative lease-backed jobs in `submission_jobs`, using `FOR UPDATE SKIP LOCKED` on PostgreSQL for **both** `claim_next_job()` and `recover_expired_leases()`. **Redis Streams is not implemented** (`QUEUE_BACKEND=redis` raises `NotImplementedError`); per [docs/architecture.md](docs/architecture.md), PostgreSQL is adequate for 75 teams / 150 connections / 4–8 workers.
- **Backups:** Online WAL-safe snapshots with SHA-256 sidecars, `PRAGMA integrity_check`, atomic `0600` writes, retention pruning, mirror copy, and audit-chain restore verification live in [src/amongus_m6/db/backup.py](src/amongus_m6/db/backup.py) and [scripts/backup_sqlite.py](scripts/backup_sqlite.py), with systemd templates in [scripts/amongus-backup.service](scripts/amongus-backup.service) and [scripts/amongus-backup.timer](scripts/amongus-backup.timer).

---

## Integration Status

All sibling module integrations use replaceable `typing.Protocol` ports (`src/amongus_m6/integrations/ports/`) backed by deterministic in-memory mocks (`src/amongus_m6/integrations/mocks/`). `src/amongus_m6/integrations/http/` has no live adapters yet.

| Sibling Member | Status | Required Contracts / Key Pending Items |
| --- | --- | --- |
| **Member 1** (Platform, Auth, DB, Teams) | **Mock-only** | Live session/JWT verification, team/zone/role directory, shared-DB vs separate-DB decision, audit sink contract |
| **Member 2** (Round Engine & Clock) | **Mock-only** | Round schedule/chaos flags, `22:00`/`29:00` webhook specs (`501` stubs), confirmed-ejection callback, Reactor stacking rule |
| **Member 3** (Sabotage & Impostor) | **Mock-only** | `sabotage_events` contract (`501` stub), Red Herring confirmation, structured `total_survival_share` data |
| **Member 4** (`ship` CLI & Deployment) | **Mock-only** | Upload format & `Idempotency-Key` contract, `22:00` submit jitter (`0–10 s`), hardened event host & backup timer deployment |
| **Member 5** (Orbit Mart & Tests) | **Mock-only** | Frozen R1–R5 `TestManifest` + SHA-256, authoritative `BugMetadata`, pristine test bundles, baseline archive/warnings for `RuffLintChecker` |
| **Member 7** (Team Portal) | **Mock-only** | DTO/pagination sign-off, explicit `CORS_ALLOWED_ORIGINS`, anti-spoiler UI verification |
| **Member 8** (Projector, Moderator, Admin) | **Mock-only** | Console DTO sign-off, Google Sheets template check, finale reveal rehearsal, committee prize amounts |

Full peer-by-peer checklists live in [INTEGRATION_PENDING.md](INTEGRATION_PENDING.md).

---

## Known Limitations

- Live Docker sandbox runtime isolation has **not** been tested against a live Docker daemon.
- PostgreSQL 16 multi-worker (`API_WORKER_COUNT > 1`) concurrency and `FOR UPDATE SKIP LOCKED` execution have **not** been tested against a live PostgreSQL server.
- Redis Streams queue adapter is **not implemented** (intentional; PostgreSQL durable lease queue selected).
- SQLite WAL is suited for local development/testing and single-laptop fallbacks, **not** recommended as the production concurrency backend for `150` users + burst uploads.
- Built-in rate limiting is **in-memory and per-process**; `Settings` blocks `API_WORKER_COUNT > 1` unless `RATE_LIMIT_BACKEND=external_gateway` is set.
- All sibling integrations (Members 1–5, 7, 8) are **mock-based**; five provisional HTTP endpoints return `501 Not Implemented`.
- `total_survival_share` is not yet persisted structurally (defaults to `Decimal("0.000000")` on live HTTP leaderboard/prize endpoints until Member 3 supplies structured per-sabotage share data).
- `RuffLintChecker` is implemented and locally tested, but **Member 5's baseline archive / warning counts** are not yet connected for starter-repo warning diffing.
- `12` specification ambiguities remain open in [docs/ambiguities.md](docs/ambiguities.md), including unspecified prize amounts/currency for `S >= 60%` and `20% <= S < 60%` (returned as `None`).
- Post-remediation performance has not been re-benchmarked, and Locust has not been executed locally.
- [docker-compose.prod.example.yml](docker-compose.prod.example.yml) contains a stale `QUEUE_BACKEND: redis` example line that must be updated to `db` (or matched to a future adapter) before production use.

---

## Deployment Requirements

Before any live event, provision and verify:
- **Host separation:** Dedicated control-plane host (API + PostgreSQL, no Docker socket) separated from an ephemeral Linux **sandbox worker host** (rootless Docker or ideally gVisor `runsc` / Kata microVMs, AppArmor/SELinux enforcing, outbound egress firewall).
- **Database:** PostgreSQL 16+ with `migrations` applied (`alembic upgrade head`), tuned connection pooling, and automated backups (`pg_basebackup` or verified `60 s` SQLite snapshots if running LAN fallback).
- **API & rate limiting:** Set `APP_ENV=production`, `AUTH_MODE=live`, `INTEGRATION_MODE=live`, `INTERNAL_SERVICE_TOKEN` (`>= 32` chars), explicit `CORS_ALLOWED_ORIGINS`, `QUEUE_BACKEND=db`, and deploy an external shared rate limiter (Nginx/Caddy/Envoy) with `RATE_LIMIT_BACKEND=external_gateway` when running `API_WORKER_COUNT > 1`.
- **Target hardware guidance (from [docs/performance_report.md](docs/performance_report.md)):** 4–8 vCPU / 16 GB RAM / NVMe SSD for API + PostgreSQL; separate 4–8 vCPU / 16 GB RAM / 100 GB SSD worker host for `4–8` concurrent `256m / 1 CPU` containers; identical spare laptop for `< 3 min` failover.

---

## Event-Day Readiness Checklist

### Completed — Independent Implementation
- Modular FastAPI backend (`34` paths/operations, `63` schemas) and DI container with mock sibling adapters.
- Hardened ZIP/USB intake, unextracted staging, Docker runner/harness/seccomp assets, `4`-worker pool, and `3`-run median-of-three integration.
- Pure exact-`Decimal` scoring engine (Crewmate, Detective, Ghost, Impostor, Double Time) and locally tested static `RuffLintChecker`.
- Centralized immutable points ledger, `550`-event hash-chained audit verification, and DB append-only triggers (`0001`–`0004`).
- Voting, `1/3` integer quorum, Skip/tie rules, bonus posting, and two-step moderator confirmation.
- Leaderboards (anti-spoiler & revealed), persisted tie-break metrics (`total_survival_share` pending Member 3), judge tie-break rulings, prize/certificate evaluation, and formula-safe CSV exports.
- Staff admin APIs, `score.py` USB fallback CLI, Google Forms/Sheets CSV workflows, online SQLite backup CLI + systemd timer templates, DR/security docs, and synthetic benchmark harness.
- Local verification passing (`222 passed, 4 skipped`, `90.72%` branch coverage, Ruff/MyPy/Bandit clean, OpenAPI snapshot matched).

### Pending — Technical Validation
- Live Docker sandbox testing (`pytest -m docker` on `sandbox/Dockerfile.runner`).
- Hardened Linux worker validation (rootless Docker / gVisor `runsc` or Kata, AppArmor, egress firewall, real `12`-submission timing `< 3 min`).
- PostgreSQL 16 multi-worker testing (`alembic upgrade head`, concurrent `SKIP LOCKED` workers and reapers).
- Production-grade shared rate limiting (`RATE_LIMIT_BACKEND=external_gateway` behind reverse proxy/edge).
- Performance optimization and re-benchmarking (`load_tests/locustfile.py` + `run_benchmark.py`) post-remediation on PostgreSQL 16 and target hardware.
- Live 60-second backup scheduling (`scripts/amongus-backup.timer` or `pg_basebackup`) and `< 3 min` standby recovery verification.

### Pending — Cross-Member Integration
- **Member 1:** Live auth/session verification, team/zone/role directory, DB ownership decision, audit sink contract.
- **Member 2:** Round/chaos webhook payloads (`501` stubs), `22:00`/`29:00` triggers, confirmed-ejection callback, Reactor stacking confirmation.
- **Member 3:** `sabotage_events` ingest contract (`501` stub), Red Herring confirmation, structured `total_survival_share` data feed.
- **Member 4:** `ship` CLI multipart/`Idempotency-Key` contract, `22:00` auto-submit jitter, event host provisioning & backup deployment.
- **Member 5:** Frozen R1–R5 `TestManifest` + SHA-256, authoritative `BugMetadata`, pristine test bundles, lint baseline archive/warnings.
- **Member 7:** Team portal DTO/pagination confirmation, `CORS_ALLOWED_ORIGINS`, anti-spoiler checks.
- **Member 8:** Projector/Moderator/Admin console DTO confirmation, Google Sheets CSV template check, finale reveal flow.

### Pending — Event Readiness
- Committee approval of all `12` open items in [docs/ambiguities.md](docs/ambiguities.md) (especially prize amounts/currency for `S >= 60%` and `20% <= S < 60%`, Reactor stacking, survival-share denominator, and "best Detective" rule).
- Full eight-member end-to-end integration testing across Rounds 1–5.
- Production deployment validation (secrets, TLS, monitoring, `docker-compose.prod.example.yml` `QUEUE_BACKEND` fix).
- Live event-day dress rehearsal, offline `score.py` laptop check, and failover drill.

---

## Documentation References

- **Audit & Status Reports:** [FINAL_DELIVERY_AUDIT.md](FINAL_DELIVERY_AUDIT.md), [TEST_RESULTS.md](TEST_RESULTS.md), [FEATURE_COMPLETION_MATRIX.md](FEATURE_COMPLETION_MATRIX.md), [REMAINING_ISSUES.md](REMAINING_ISSUES.md), [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md), [INTEGRATION_PENDING.md](INTEGRATION_PENDING.md), [CHANGELOG.md](CHANGELOG.md)
- **Architecture & Operations:** [docs/architecture.md](docs/architecture.md), [docs/security.md](docs/security.md), [docs/disaster_recovery.md](docs/disaster_recovery.md), [docs/performance_report.md](docs/performance_report.md), [docs/ambiguities.md](docs/ambiguities.md)
- **API & Integration Contracts:** [docs/openapi.json](docs/openapi.json), [docs/integration_contracts.md](docs/integration_contracts.md), [docs/integration_endpoints_guide.md](docs/integration_endpoints_guide.md), [docs/member7_portal_contract.md](docs/member7_portal_contract.md), [docs/member8_admin_contract.md](docs/member8_admin_contract.md)
- **Component Guides:** [sandbox/README.md](sandbox/README.md), [scripts/README.md](scripts/README.md)
