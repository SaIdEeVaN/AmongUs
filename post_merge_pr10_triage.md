# Post-Merge Verification & Error Triage (PR #10 — `main` @ `59367ee`)

*Date: 2027-01-01 | Saved on standalone `to-do-list` branch (excluded from `main`'s auto-sync).*

---

## Executive Summary

- **Code & backend on `main` (`59367ee`):** **Healthy.** All local pytest suites (`56/56`), portal unit tests (`9/9`), `npm run build`, live local demo server, and direct Railway backend checks passed.
- **Critical production issue found on Vercel:** `https://amongus-titanium.vercel.app` is returning **`HTTP 404`** on `/api/health`, `/api/ready`, and SPA routes like `/lobby`, and is serving the parked root `src/` prototype instead of `portal/`.
- **CI run `53109291987` on `main` (`59367ee`):** `3/10` passed so far, `7` still in progress, `0` failed. (`PR #10` run `53106989092` already passed `10/10`.)

---

## Triaged Issues

### P0 — Critical: Vercel Live Site Returns 404 on `/api/*` and SPA Routes
- **Where:** `https://amongus-titanium.vercel.app`
- **Observed:**
  - `GET /` → `HTTP 200`, serves `<title>AMONG US — Code. Confuse. Detect. Dominate.</title>` (`index-BR1Mr8Q4.js` / `index-CmKl0FlY.css`) — the **parked root `src/` prototype**, not `portal/` (`<title>Among Us Live</title>`).
  - `GET /api/health` → **`HTTP 404 NOT_FOUND`**
  - `GET /api/ready` → **`HTTP 404 NOT_FOUND`**
  - `GET /lobby` → **`HTTP 404 NOT_FOUND`** (SPA deep links/refresh fail)
- **Root cause:** Vercel project settings were previously changed to `Root Directory: ./`, `Build Command: npm run prototype:build`, `Output Directory: dist`. That skips `portal/vercel.json`, which defines:
  - `/api/:path*` proxy rewrite → `https://amongus-server-production.up.railway.app/api/:path*`
  - SPA fallback rewrite for client-side routes (`/lobby`, `/admin`, etc.)
- **Note:** Railway itself is **healthy** when called directly:
  - `https://amongus-server-production.up.railway.app/api/health` → `HTTP 200` (`ok: true`, `status: finished`, `round: 5`, `teams: 70`, `runner: lite`)
  - `https://amongus-server-production.up.railway.app/api/ready` → `HTTP 200` (`ready: true`, `journal_mode: wal`, `synchronous: 1`, `foreign_keys: true`)
- **Recommended fix:**
  1. **Switch Vercel back to `portal/`** *(recommended)*:
     - Root Directory: `portal`
     - Build Command: `npm run build`
     - Output Directory: `dist`
     - Redeploy `main` → immediately restores `portal/`, `/api/*` Railway proxy, and SPA route fallbacks.
  2. **Alternative** *(only if intentionally keeping root `src/` prototype on Vercel)*: add a root `vercel.json` with a catch-all SPA rewrite (note: root `src/` is a parked prototype and is not wired to Railway's `/api/*` contract).

---

### P2 — Low/Medium: `member6/tests/` Not Executed in CI or This VM
- **Observed:** Root `pyproject.toml` sets `testpaths = ["server/tests"]`, so GitHub Actions does not execute `member6/tests/`. This VM also cannot install `member6`'s deps due to PyPI DNS resolution being blocked here.
- **Impact:** Changes inside `member6/` are not automatically verified by CI.
- **Recommended fix:** Run `pytest` inside `member6/` on a machine with internet/cached deps (and fix any Windows-only failures if teammates use Windows), or archive `member6/` once no further pieces need porting to `server/amongus/`.

---

### P3 — Low: Non-Blocking Test Deprecation Warning
- **Observed:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` during `pytest`.
- **Impact:** None right now — purely a future compatibility warning.
- **Recommended fix:** Revisit when upgrading FastAPI/Starlette/pytest dependencies.

---

### Info — Branch Cleanup / Diverged Local Note
- **Branches on `origin`:** `main` is at `59367ee`. Once CI run `53109291987` completes green, `Sync branches with main` will sync `Gopyraj-member4`, `Priyadharshini`, `dhayanithi`, `mithun`, `mohnish-failover-bug-fix`, `mohnish-feature`, and `shyam`, while skipping `to-do-list` (`74279c7`).
- **Two frontend directories still exist:** `portal/` (real live app + Railway proxy) and root `src/` (parked prototype). Keep contributors aligned on one folder.

---

## Verification Matrix (All Run on `origin/main` @ `59367ee`)

| Check | Result | Details |
| --- | --- | --- |
| PR #10 merged cleanly | **PASS** | Merged at `59367ee` (`ops/failover.py` +7 / −2) |
| PR #10 CI (`53106989092`) | **PASS** | `10/10` checks passed |
| `main` CI (`53109291987`) | **IN PROGRESS** | `3/10` passed, `7` running, `0` failed at check time |
| `pytest` (ops, audit, recovery, static, guard) | **PASS** | `56 passed, 1 warning in 12.36s` |
| `portal` unit tests (`queue` + `drafts`) | **PASS** | `9/9 passed` |
| `npm run build` (root → `portal/`) | **PASS** | Built cleanly in `6.17s` (`index-C4Y5yXik.css`, `index-ZnTa6n7K.js`) |
| Live local demo server (`:8321`) | **PASS** | `/api/health` 200, `/api/ready` 200 (`wal`), `/` `<title>Among Us Live</title>`, `/lobby` 200 |
| Railway direct (`/api/health`, `/api/ready`) | **PASS** | Both `HTTP 200`, `ready: true` |
| Vercel live (`/`, `/lobby`, `/api/health`, `/api/ready`) | **FAIL (P0)** | `/` serves prototype; `/lobby`, `/api/health`, `/api/ready` all return **`HTTP 404`** |
| `to-do-list` excluded from auto-sync | **PASS** | Untouched at `74279c7` before saving this report |
