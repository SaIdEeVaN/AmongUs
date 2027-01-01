# Migration Plan: Making `src/` (Shyam's Frontend) the Sole Frontend

*Date: 2027-01-01 | Saved on standalone `to-do-list` branch (excluded from `main`'s auto-sync).*

> **Core rule:** Keep `portal/` intact as the proven safety net until `src/` passes every live backend, Docker sandbox, 5-round browser runner, and 170-player load test. Delete `portal/` **last**.

---

## Current Baseline (`main` @ `8ee5a56`)
- **Vercel production** (`https://amongus-titanium.vercel.app/`): **Live on Shyam's `src/` frontend** (`dpl_DopgWd1okvZwLqXysgVdyA2VB6mV`).
  - `Root Directory: ./`, `Build Command: npm run prototype:build`, `Output Directory: dist`
  - Root `vercel.json` proxies `/api/:path*` → `https://amongus-server-production.up.railway.app/api/:path*` and rewrites SPA routes (`/(.*)`) → `/index.html`.
  - `/`, `/lobby`, `/register`, `/api/health`, and `/assets/videos/intro.mp4` all return **`HTTP 200`**.
- **Safety net intact:** `portal/` remains untouched in `main` so GitHub CI (10/10), `deploy/Dockerfile`, and `server/amongus/main.py` (`AMONGUS_UI`) continue to work normally.
- **Note:** PR #13 (`8873a0d`) merged cleanly without deleting the `shyam` branch.

---

## Phased Small-PR Roadmap

### Phase 0 — Coordinate Ownership (Before Coding)
- Confirm who owns which files inside `src/` (Shyam + Priyadharshini) so parallel PRs don't conflict heavily when `sync-branches.yml` runs.
- Wait for Shyam's remaining ~10% visual polish PR to land cleanly in `src/` (or branch Phase 1 from `main` right after).
- Add `.gitattributes` rules (`*.js`/`*.css`/`*.html` → `eol=lf`) if committing built `dist/` later, preventing Windows CRLF vs. Linux LF CI churn.

### Phase 1 — Unified `/api/*` Client + Auth, Register & Lobby Parity
- Replace `src/services/apiClient.ts` (currently expects `VITE_API_BASE_URL`, `/auth/*`, `/events/active`, and `{ success, data, error }`) with the real `server/amongus/api.py` contract (relative `/api/*`, `{ ok, ... }`, matching `portal/src/api.js`).
- Remove the hard dependency on `VITE_API_BASE_URL` so same-origin FastAPI, offline LAN, and Vercel proxy all work seamlessly.
- Wire live state polling/WebSocket sync (`version` change nudges, clock offset from `now`, paused-clock handling).
- Verify: `RegisterPage`, `LoginPage`, `LobbyPage`, and role reveal screens end-to-end against a running local `python -m amongus` server.

### Phase 2 — Projector & Staff/Moderator Screens
- Port **`Projector.jsx`** into `src/` (matching finale replay timing constants in `server/amongus/views.py`).
- Port **`Mod.jsx`**, **`Staff.jsx`**, **`Inbox.jsx`**, **`Evidence.jsx`**, and **`Uploads.jsx`** (wildcard approval queue, emergency reports, staff controls, upload logs).
- Port supporting screens if needed for the live event (`Board`, `Report`, `Result`, `ShipMap`, `Practice`, `Lab`, `Preflight`).

### Phase 3 — Mission Console & In-Browser Test Runner
- Port `portal/src/mission/` (`worker.js`, `runner.py`, `runner.js`, `results.js`, `drafts.js`, `queue.js`, `diff.js`, `workspace.js`, `clike.js`) and `Mission.jsx` into `src/` styled with Shyam's design system.
- Confirm server-side enforcement works cleanly in the UI:
  - Comms Down `HTTP 409` + `retry_in` countdown
  - Paused-clock reactor check `HTTP 409`
  - Unsaved draft survival on reload (`drafts.js`)
  - Compile-queue retry/discard handling (`queue.js`)

### Phase 4 — Tests & Performance Parity
- Port/repoint the E2E suite to run against `src/` build (`dist/`):
  - `queue.test.mjs` & `drafts.test.mjs`
  - `smoke.mjs` (registration, sign-in, all screens, phone width)
  - `runner.mjs` (in-browser runner agrees with scorer across all 5 rounds)
  - `mission.mjs` (edit code, sabotage lands, submit, Docker sandbox scores it)
- Test `public/assets/videos/` (~6 MB total: `hero-background.mp4`, `intro.mp4`) and audio on low-spec lab machines and mobile browsers (autoplay/mute/reduced-motion + offline LAN caching).
- Confirm zero external CDN dependencies (bundled `@fontsource` fonts already verified in `package.json`).

### Phase 5 — Final Cutover & Deleting `portal/`
Only after Phases 1–4 are green on `main`:
1. Update root `package.json` scripts (`dev` → `vite`, `build` → `tsc -b && vite build`, `preview` → `vite preview`).
2. Update `deploy/Dockerfile` to copy/build root `dist/` and set `ENV AMONGUS_UI=/app/dist`.
3. Update `server/amongus/main.py` default UI path from `REPO / "portal" / "dist"` to `REPO / "dist"`.
4. Update `.github/workflows/ci.yml` (`portal build`, `browser smoke test`, `docker sandbox`) to target root `src/` / `dist/` *(commit manually on GitHub since the connected token lacks `workflow` scope)*.
5. Remove `portal/` in a final clean PR once all 10 CI jobs pass on `src/`.

---

## Quick Verification Checklist Before Deleting `portal/`
- [ ] All 10 CI checks pass against `src/` (`server tests 3.11/3.12`, `docker sandbox`, 4 content packs, frontend build, 170-player load smoke, browser smoke)
- [ ] Docker image builds and serves `src/` (`AMONGUS_UI=/app/dist`)
- [ ] Offline LAN laptop test passes with zero internet
- [ ] Projector finale timing matches `server/amongus/views.py`
- [ ] Windows service + backup/recovery + network/HTTPS prerequisites (see `next_steps_roadmap.md` and `prerequisites.md`) completed
