# Next Steps Roadmap — AmongUs Live

*Last updated: 2026-12-29 (after merging PR #8 at `0d77c4a`)*

> [!IMPORTANT]
> The highest-priority decision is choosing **one frontend source of truth** (`portal/` vs. root `src/`) before more UI work lands.

## 1. Pick One Frontend
- **Current state:** Shyam's latest work (`61afca7`: intro video, homepage audio, navbar, registration battle card) lives in the **parked root `src/` prototype**, while `server/amongus/`, `portal/e2e/*`, and CI all target [`portal/`](file:///home/antigravity/SaIdEeVaN/AmongUs/portal/).
- **Action:**
  - Either port Shyam's new UI pieces into `portal/` and switch Vercel back to `portal/`, **or**
  - Explicitly keep root `src/` as a visual showcase (`npm run prototype:build`) and treat `portal/` as the live event frontend.

## 2. Decide Remaining `member6/` Follow-ups
- Keep `server/amongus/` as the single authoritative live backend.
- **Already ported (PR #8, `cfab548`):** tamper-evident SHA-256 hash chain for `audit_log` + `GET /api/admin/audit/verify` in [`db.py`](file:///home/antigravity/SaIdEeVaN/AmongUs/server/amongus/db.py) and [`api.py`](file:///home/antigravity/SaIdEeVaN/AmongUs/server/amongus/api.py#L498-L500).
- **Optional future ports:** `member6/scripts/backup_sqlite.py` (+ timer) or static Ruff lint check wiring.
- **Cleanup & verification:**
  - Run `pytest` inside `member6/` on a machine with internet/cached dependencies (and address any Windows-only failures if teammates develop on Windows).
  - Archive or remove `member6/` once nothing else needs porting so contributors aren't confused.

## 3. Team PR & Auto-Sync Workflow
- Every member works **only** on their named branch and opens **small, focused PRs** to `main`.
- Wait for all **10 CI checks** in [`ci.yml`](file:///home/antigravity/SaIdEeVaN/AmongUs/.github/workflows/ci.yml) to pass before merging.
- [`sync-branches.yml`](file:///home/antigravity/SaIdEeVaN/AmongUs/.github/workflows/sync-branches.yml) automatically merges passing `main` into all other branches after each green push to `main`.
- On Vercel Hobby, teammate PR previews showing `BLOCKED` are expected; production deploys automatically once **you** merge to `main`.
- *(Optional)* Enable GitHub branch protection on `main` if you want PR + CI enforcement turned on automatically.

## 4. Pre-Event Readiness Checklist
- **Hosting:** Provision **one persistent Linux VM** (AWS EC2, Azure VM, or GCP Compute Engine — ~4 vCPU / 8 GB RAM) with **1 worker** and **Docker Engine** (`AMONGUS_RUNNER=docker`) per [`deploy/cloud/README.md`](file:///home/antigravity/SaIdEeVaN/AmongUs/deploy/cloud/README.md).
- **Avoid:** Serverless, autoscaling, or multi-replica deployments (single-writer SQLite + one clock loop + one WebSocket hub).
- **Security:** Replace the public sample `pack/` with a **private** event pack, rotate staff credentials/secrets, and confirm `/api/ready` returns HTTP 200.
- **Rehearsal:** Run a full 170-player load test and backup/restore drill on the actual event VM before event day.
- **Rules sign-off:** Finalize open prize/scoring decisions (band prize amounts, reactor bonus stacking, etc.) in `docs/DECISIONS.md` / `member6/docs/ambiguities.md`.
