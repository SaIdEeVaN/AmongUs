# Architecture — Among Us Live (Member 6)

## System Shape
Member 6 is designed as a **modular monolith with a decoupled worker plane** using Clean / Hexagonal Architecture (Ports & Adapters):

1. **Domain (`src/amongus_m6/domain/`)** — Pure Python rules (zero FastAPI, SQLAlchemy, or Docker imports). Reused by both the server and the offline `score.py` fallback CLI. *(Populated in Phases 2–5.)*
2. **Services (`src/amongus_m6/services/`)** — Use-case orchestration, transaction boundaries, idempotency, and audit logging. *(Populated in Phases 2–5.)*
3. **Ports & Adapters (`repositories/`, `queue/`, `sandbox/`, `integrations/`)** — Structural `typing.Protocol` interfaces enabling independent replacement of mocks with live implementations (PostgreSQL, Redis Streams, Docker runner, sibling member APIs).
4. **API Tier (`src/amongus_m6/api/`)** — Versioned FastAPI REST layer, strict Pydantic v2 schemas, RFC 7807 error responses, security headers, and health/readiness probes. Never runs untrusted code.
5. **Worker Plane (`src/amongus_m6/workers/`)** — Configurable scoring worker pool (4 workers initially) draining durable jobs via leases and running hardened Docker containers. *(Populated in Phase 2.)*

## Capacity Model
Target live-event load: **150 concurrent participant connections**, **up to 75 teams**, **4 configurable scoring workers initially**, and the team allocation benchmark of **12 submissions scored in under 3 minutes**.

- Concurrent HTTP connections and simultaneous sandbox executions are strictly decoupled.
- Uploads persist atomically to the durable `scoring_jobs` queue and return `202 Accepted` immediately (Phase 2).
- Database remains authoritative for job durability (SQLite WAL locally/small rehearsals; PostgreSQL with `SKIP LOCKED` recommended for live 150-connection traffic). Redis Streams acts purely as an optional low-latency wake-up signal when scaling horizontally.
- Throughput check: with 4 workers and 3 runs × 20 s max timeout (`60 s` worst-case + ~4 s overhead), worst-case full-timeout 75-team drain is ~20 min; typical 3 s runs (`~13 s` total per submission) drain 12 submissions in ~40 s (well under the 3-minute target) and 75 submissions in ~4.1 min.

## Database Strategy
- **SQLite WAL** (`PRAGMA journal_mode=WAL`, `synchronous=FULL`, `foreign_keys=ON`, `busy_timeout=5000`) for local dev, automated tests, single-laptop fallbacks, and compatibility with Member 1's SQLite schema.
- **PostgreSQL 16+** (`psycopg` v3, optional `DATABASE_SCHEMA=scoring`) for multi-writer live-event concurrency.
- Alembic manages all schema evolution once domain tables land in Phases 2–4; no implicit `create_all()` in production.

## Queue Architecture Decision (PostgreSQL vs Redis Streams)
The **PostgreSQL-backed durable lease queue (`submission_jobs` + `FOR UPDATE SKIP LOCKED`)** is adequate and intentionally selected for this event's deployment topology (up to 75 teams, 150 concurrent HTTP connections, 4–8 scoring workers, ~1–15 jobs/s peak burst).

- Both `claim_next_job()` and `recover_expired_leases()` use `FOR UPDATE SKIP LOCKED` on PostgreSQL so multiple worker and reaper processes cannot double-claim or double-recover jobs.
- On SQLite, single-writer `BEGIN IMMEDIATE` serialization plus an in-process `RLock` protects single-host local/fallback deployments.
- Keeping job durability and ledger/audit commits inside one ACID database avoids dual-write drift between a broker and PostgreSQL.
- **Redis Streams is intentionally NOT implemented** merely for appearance; introduce Redis only if future scaling exceeds ~100 jobs/s sustained or requires sub-50 ms push wake-up across dozens of worker hosts.

## Rate-Limiting Deployment Constraint
The built-in `RateLimitMiddleware` stores sliding-window counters in process memory. `Settings` enforces this restriction at startup: `RATE_LIMIT_ENABLED=true` with `RATE_LIMIT_BACKEND=memory` fails fast if `API_WORKER_COUNT > 1`. Multi-worker deployments must set `RATE_LIMIT_BACKEND=external_gateway` and enforce shared rate limits at the reverse proxy/edge (e.g., Nginx, Caddy, or Envoy).

## Completion Status (Phase 16 + Remediation)
All six Member 6 modules, persistent SQLAlchemy/Alembic storage (SQLite WAL & PostgreSQL SQL), hardened Docker sandbox runner, 4-worker queue pool, pure scoring/voting/ranking/prize engines, centralized hash-chained ledger, staff RBAC APIs, manual fallbacks (`score.py`, Google Forms/Sheets), backup utility, security controls, and load-test suite are implemented and verified against mock adapters for Members 1–5, 7, and 8. See [../INTEGRATION_PENDING.md](../INTEGRATION_PENDING.md) and [integration_endpoints_guide.md](integration_endpoints_guide.md).
