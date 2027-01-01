# Next Steps Roadmap — AmongUs Live

*Last updated: 2027-01-01 (after merging PR #12 `d5b8fcb` and PR #11 `15e5be4`)*

## Current `main` Status (`15e5be4`)
- **PR #12 (`d5b8fcb`)** — Comms Down server enforcement, paused-clock reactor check, distinct-team reactor count, overlapping buzzer huddle fix, and LF `portal/dist` rebuild.
- **PR #11 (`15e5be4`)** — Tightened `last_stand.available` eligibility checks, strict `+++ b/` diff header validation in `vet.py`, and regression tests.
- **CI (`53140051794`):** **10/10 passed** (including full `pytest` on Python 3.11 & 3.12, `docker sandbox`, all 4 content packs, `portal build`, 170-player load smoke, and browser smoke).
- **Auto-sync (`53140678493`):** **Succeeded** — all member branches synced (`shyam` at `2ddde4c`, others at `15e5be4`); `to-do-list` excluded and untouched.
- **Live E2E verification:** Vercel production (`dpl_GBdZy6Yo47PPm72gBEcT1MTF9QtE`) and direct Railway backend returned **`HTTP 200`** on `/`, `/lobby`, `/api/health`, `/api/ready` (`wal`), and `/api/projector`. Fresh local demo server (`:8322`) also returned **`HTTP 200`** on all 5 routes. Local `pytest` passed **218/218** targeted suite tests and `portal` unit tests passed **9/9**.
- **Issues found:** None blocking on `main`. *(Note: the earlier P0 Vercel 404 from PR #10 triage was resolved by restoring `Root Directory: portal`, `Build Command: npm run build`, `Output Directory: dist`.)*

---

## Remaining Implementation Checklist (To Do)

1. **Windows service security** — dedicated service account and correct folder permissions.
2. **Docker sandbox access** — ensure untrusted submitted code runs in isolation (`AMONGUS_RUNNER=docker` / `-Runner docker`).
3. **Secrets protection** — verify permission failures stop startup.
4. **Backup and recovery** — verify automated backups and restore procedures.
5. **Network security** — firewall, HTTPS, and restricted admin access.
6. **Deployment testing** — test service installation, restart, and recovery on the actual event server.
7. **Final regression** — full test suite and deployment checks.

---

## 1. Pick One Frontend Source of Truth
- **Current state:** `portal/` is the live app deployed on Vercel, served by FastAPI, and verified by CI. Shyam's earlier unmerged UI work (`61afca7`) lives in the parked root `src/` prototype.
- **Action:** Coordinate Shyam and Priyadharshini on `portal/` (porting any needed pieces from root `src/` without losing their progress), and keep Vercel set to `Root Directory: portal`, `Build Command: npm run build`, `Output Directory: dist`.

## 2. Remaining `member6/` Follow-ups
- Keep `server/amongus/` as the single authoritative live backend.
- **Already ported (PR #8, `cfab548`):** tamper-evident SHA-256 hash chain for `audit_log` + `GET /api/admin/audit/verify` in `server/amongus/db.py` and `server/amongus/api.py`.
- **Optional future ports:** `member6/scripts/backup_sqlite.py` (+ timer) or static Ruff lint check wiring.
- **Cleanup & verification:**
  - Run `pytest` inside `member6/` on an internet-connected machine (`pyproject.toml` only runs `server/tests/` in CI).
  - Archive or remove `member6/` once nothing else needs porting.

## 3. Team PR & Auto-Sync Workflow
- Every member works **only** on their named branch and opens **small, focused PRs** to `main`.
- Wait for all **10 CI checks** in `.github/workflows/ci.yml` to pass before merging.
- `.github/workflows/sync-branches.yml` automatically merges passing `main` into all other branches (except `to-do-list`) after each green push to `main`.
- On Vercel Hobby, teammate PR previews showing `BLOCKED` are expected; production deploys automatically once the owner merges to `main`.
- *(Optional)* Enable GitHub branch protection on `main` to enforce PR + CI checks automatically.

## 4. Pre-Event Readiness Checklist
- **Hosting:** Provision **one persistent Linux VM** (AWS EC2 `ap-south-1` primary or Azure VM standby) with **1 worker** and **Docker Engine** (`AMONGUS_RUNNER=docker`) per `deploy/cloud/README.md`.
- **Avoid:** Serverless, autoscaling, or multi-replica deployments (single-writer SQLite + one clock loop + one WebSocket hub).
- **Security:** Replace the public sample `pack/` with a **private** event pack, rotate staff credentials/secrets, and confirm `/api/ready` returns `HTTP 200`.
- **Rehearsal:** Run a full 170-player load test and backup/restore drill on the actual event server before event day.
- **Rules sign-off:** Finalize open prize/scoring decisions in `docs/DECISIONS.md` / `member6/docs/ambiguities.md`.
