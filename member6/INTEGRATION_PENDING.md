# INTEGRATION_PENDING — Among Us Live (Member 6)

> **Current status:** Member 6 (`amongus-m6`) is **independently complete using mock adapters** for all sibling modules (`src/amongus_m6/integrations/mocks/`). **No actual cross-member integration has been performed yet**, and this repository **does NOT claim 8-member integration or live production readiness** until the items below are completed and verified on target event hardware with a live Docker daemon.

---

## Member 1 — Platform Core, Data, Access & Crewmate Tools
- **Required files / artifacts from Member 1:**
  - Live authentication/session verification API contract (JWT / opaque token format, principal claims, key rotation)
  - Team/participant/zone/role directory export or HTTP endpoint (`list_event_teams`, `list_zone_teams`, `get_team`, `list_team_participants`)
  - Shared-DB vs separate-DB decision & schema ownership confirmation (see [docs/ambiguities.md](docs/ambiguities.md#L29))
  - Append-only audit log sink contract (confirm whether Member 1 consumes Member 6's `audit_events` table or exposes an HTTP sink)
- **Expected API contracts:**
  - Member 6 port: `IdentityAndTeamPort` (`src/amongus_m6/integrations/ports/__init__.py`)
  - Member 1 calls Member 6: `POST /api/v1/ledger/transactions` for Hint Token (`-5.00`), Moderator free hint (`0.00`), and Cheating sanction (`-20.00`)
- **Database dependencies:** Decide single SQLite WAL / PostgreSQL `scoring` schema vs separate DB with opaque string IDs (`event_id`, `team_id`, `zone_id`, `round_id`).
- **Events & callbacks:** Role/status transitions (`active` → `ejected`/`ghost`/`disqualified`) must sync before voting, scoring, and prize evaluation.
- **Remaining tasks:** Build `integrations/http/member1_adapter.py`, configure live `SERVICE_INTERNAL` token (`>= 32` chars), verify RBAC claims end-to-end.

## Member 2 — Round Engine, Real-time Clock & Live Events
- **Required files / artifacts from Member 2:**
  - Round schedule & chaos-card payload spec (`GameRound`, `is_double_time`, `reactor_enabled`, `cascade_allowed`, `last_stand_active`)
  - Exact webhook specs for `22:00` hard-stop scoring trigger & `29:00` vote-tally trigger
  - Confirmed-ejection callback URL, auth header, retry policy, and idempotency format
  - Reactor Meltdown resolution call spec (`-10.00` unfixed / `+10.00` first-3 bonus vs Module 2 `+15/+5` stacking rule — ambiguity #6)
- **Expected API contracts:**
  - Member 6 port: `RoundLifecyclePort`
  - Provisional webhooks (currently `501`): `POST /api/v1/internal/rounds/start`, `POST /api/v1/internal/rounds/{round_id}/end`, `POST /api/v1/reactor-checks`
  - Member 2 calls Member 6: `POST /api/v1/rounds/{round_id}/tally`, `POST /api/v1/ledger/transactions`
- **Database dependencies:** Authoritative server UTC round timestamps synchronized across clients.
- **Events & callbacks:** Outbound `RoundLifecyclePort.notify_ejection_confirmed(ejection)` fires strictly post-commit after Moderator confirms ejection.
- **Remaining tasks:** Wire `POST /api/v1/internal/rounds/*` and `POST /api/v1/reactor-checks` once Member 2 freezes payload shapes; build `integrations/http/member2_adapter.py`.

## Member 3 — Sabotage Pipeline, Impostor Mechanics & Clue Engine
- **Required files / artifacts from Member 3:**
  - `sabotage_events` schema (confirm `tier`, `heat`, `change_type`, `drop_window`, `hidden_test_ids`, `is_cascade`, `cascade_pair_id`, `is_red_herring`, `is_reactor`, `is_last_stand`)
  - Confirmation that `Red Herring` contributes `0` points and is excluded from `+5` evidence bonus matching (ambiguity #8)
- **Expected API contracts:**
  - Member 6 port: `SabotageEventsPort`
  - Provisional webhook (currently `501`): `POST /api/v1/internal/sabotages`
  - Member 3 calls Member 6: `POST /api/v1/ledger/transactions` for Smear Tip (`-15.00`)
- **Database dependencies:** Sabotage rows readable prior to round-end scoring and vote bonus calculation.
- **Events & callbacks:** Sabotage dropped events must be persisted before `22:00` hard-stop scoring and `29:00` tally.
- **Remaining tasks:** Wire `POST /api/v1/internal/sabotages` and build `integrations/http/member3_adapter.py`.

## Member 4 — `ship` CLI, Laptop Image, Deployment & Resilience
- **Required files / artifacts from Member 4:**
  - Final `ship` CLI upload format (`manifest_version`, multipart field names, `Idempotency-Key` generation, retry backoff on `429 Retry-After`)
  - `22:00` auto-submit jitter plan (`0–10 s` randomized spread recommended per [docs/performance_report.md](docs/performance_report.md))
  - Target Linux event host specs, Docker daemon/gVisor setup, systemd/NSSM units, and 60 s backup timer invoking `amongus_m6.db.backup.backup_sqlite_database()`
- **Expected API contracts:**
  - Member 6 port: `SubmissionPackagePort`
  - Live endpoint: `POST /api/v1/submissions/upload` (`202 Accepted` + `status_url`), `GET /api/v1/jobs/{job_id}`
  - Provisional metadata-only stub: `POST /api/v1/submissions` (`501`)
- **Database dependencies:** Shared backup destination / USB stick for `*.db` + `*.sha256` snapshots (`./data/staging` must be backed up alongside DB).
- **Events & callbacks:** Client retries on `429`/`503` using same `Idempotency-Key`; polls `status_url`.
- **Remaining tasks:** Run live `pytest -m docker` and `load_tests/locustfile.py` against the actual event host; confirm offline `score.py` on judge Docker laptop.

## Member 5 — Challenge Content (Orbit Mart Releases, Tests & Patch Catalogue)
- **Required files / artifacts from Member 5:**
  - Final R1–R5 `TestManifest` JSON files (`allowlist_paths`, `visible_test_ids`, `hidden_test_ids`, `double_time_test_id`, `lint_baseline_sha256`, manifest `sha256`)
  - Authoritative `BugMetadata` for every organic/sabotage/reactor/cascade/red-herring bug (severity `1–3`, **never inferred from test names**)
  - Pristine hidden test `.py` bundles for R1–R5 + Reactor tests + offline wheel list matching `sandbox/Dockerfile.runner`
  - Confirmed lint tool & baseline warning count (`ruff` recommended — ambiguity #11)
- **Expected API contracts:** Member 6 port `TestManifestPort` + `PristineTestBundleProvider` (`src/amongus_m6/services/scoring_integration.py`).
- **Database dependencies:** None (immutable versioned content files verified by SHA-256).
- **Events & callbacks:** Manifest freeze checksum verified prior to mock round 1.
- **Remaining tasks:** Replace mock `TestManifestAdapter` & `FakeBundleProvider` with filesystem/HTTP loader reading Member 5's frozen pack manifest.

## Member 7 — Team Portal (React + Vite + Tailwind)
- **Required files / artifacts from Member 7:**
  - Confirmed REST DTO field names & pagination shape (compare against [docs/member7_portal_contract.md](docs/member7_portal_contract.md) and [docs/integration_endpoints_guide.md](docs/integration_endpoints_guide.md))
  - CORS origin allowlist for staging/production (`CORS_ALLOWED_ORIGINS` — wildcard `*` forbidden)
- **Expected API contracts (all LIVE, anti-spoiler):**
  - `POST /api/v1/submissions/upload`, `GET /api/v1/submissions/{id}`, `GET /api/v1/jobs/{id}`, `POST /api/v1/submissions/{id}/cancel`
  - `GET /api/v1/teams/{team_id}/score?event_id=...`
  - `POST /api/v1/rounds/{round_id}/ballots`
  - `GET /api/v1/leaderboards/teams`, `GET /api/v1/leaderboards/zones`
- **Database dependencies:** None (API consumer only).
- **Events & callbacks:** Handle RFC 7807 `application/problem+json` errors and `429 Retry-After`; verify zero secret role fields render pre-finale.
- **Remaining tasks:** Frontend integration testing + Playwright/role-leak check against Member 6 staging server.

## Member 8 — Projector, Moderator Console & Admin Console
- **Required files / artifacts from Member 8:**
  - Confirmed DTOs against [docs/member8_admin_contract.md](docs/member8_admin_contract.md) and [docs/integration_endpoints_guide.md](docs/integration_endpoints_guide.md)
  - Exact prize amounts/currency for `S >= 60%` and `20% <= S < 60%` brackets before finale reveal (ambiguity #10)
- **Expected API contracts (all LIVE, RBAC-enforced):**
  - Projector: `GET /api/v1/leaderboards/teams`, `GET /api/v1/leaderboards/zones` (zero roles pre-finale)
  - Moderator: `POST /api/v1/rounds/{round_id}/tally`, `GET /api/v1/rounds/{round_id}/vote-result`, `POST /api/v1/moderator/rounds/{round_id}/ejection/confirm`, `GET/POST /api/v1/admin/votes/*` (zone-scoped)
  - Admin/Judge: `GET /api/v1/leaderboards/teams/revealed`, `GET /api/v1/prizes`, `GET /api/v1/prizes/export.csv`, `GET /api/v1/certificates`, `GET /api/v1/certificates/export.csv`, `POST /api/v1/judge/tie-breaks/resolve`, `POST /api/v1/ledger/transactions`, `POST /api/v1/judge/strategy-scores`, `POST /api/v1/judge/overrides/tests`, `POST /api/v1/admin/ledger/role-leak-void` (`ADMIN` only), `GET /api/v1/admin/audit-events`, `GET /api/v1/admin/queue/metrics`
- **Database dependencies:** None (API consumer only).
- **Events & callbacks:** Judges review `PENDING_JUDGE` tie flags and submit rulings via `/api/v1/judge/tie-breaks/resolve`.
- **Remaining tasks:** Confirm CSV import/export templates in Google Sheets; rehearse finale reveal flow on projector.

---

## Remaining Open Specification & Deployment Items
1. Resolve all 12 committee items tracked in [docs/ambiguities.md](docs/ambiguities.md) (especially prize amounts for `S >= 60%` / `20% <= S < 60%`, currency, Reactor `+10` vs `+15/+5`, survival-share denominator, and "best Detective" rule).
2. Build `sandbox/Dockerfile.runner` and run `pytest -m docker` on a Docker-enabled worker host (gVisor `runsc` / Kata recommended per [docs/security.md](docs/security.md)).
3. Run PostgreSQL 16 + `uvicorn --workers 4` + Redis rate limiting and re-benchmark `load_tests/locustfile.py` against target event hardware ([docs/performance_report.md](docs/performance_report.md)).
4. Supply live `metrics_by_team` (R5 hidden tests passed, rounds survived, total survival share, final submission timestamp) from persisted scoring history into HTTP leaderboard/prize routes when agreed with Member 1/2/5.
5. Rehearse `< 3 min` standby failover using [docs/disaster_recovery.md](docs/disaster_recovery.md).
