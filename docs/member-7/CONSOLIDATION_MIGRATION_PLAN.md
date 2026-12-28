# AMONG US — Single Frontend Consolidation & Migration Plan

**Author:** Member 7 — Team Portal Frontend  
**Date:** 2026-12-27  
**Branch:** `shyam` (zero deletions performed; `portal/` preserved until all migration & verification gates pass)  
**Target Architecture:** **One Frontend (`src/`, React 18 + Vite 6 + TypeScript) + One Authoritative Backend (`server/amongus/`, Python FastAPI + SQLite WAL)**

---

## 1. Executive Comparison: Root `src/` vs. `portal/src/`

| Dimension | Root Frontend (`src/`, Target Single Frontend) | Legacy Portal (`portal/src/`, Source of Production Logic) | Consolidation Outcome |
| --- | --- | --- | --- |
| **Stack & Tooling** | React `18.3.1`, Vite `6.0.1`, TypeScript `~5.6.2`, Tailwind v4, Framer Motion `11.11`, Lucide `0.454`, React Router v6 | React `19.0.0`, Vite `7.3.8`, JSX (untyped), Tailwind v4, custom `router.jsx`, inline SVG `ui.jsx` | Retain `src/` TS + React 18 + Framer Motion + React Router v6 |
| **Visual Identity & Assets** | **Approved** 13-screen design, 8 high-res PNG backgrounds (`1.8–2.4 MB` each in `public/assets/backgrounds/`), `CrewmateSprite.tsx`, `HudPanel`, `TacticalButton`, `StatusBadge`, `AirlockTransition`, `StarfieldLayer`, `ConfettiOverlay` | Procedural SVG scenes (`art.jsx`), compact SVG crew (`crew.jsx`), `hull` panels + **newly redesigned metallic chamfered navbar** (`navChrome.jsx`, `shell.jsx`, `navigation.css`) | **Keep** `src/` visual identity & convert 8 PNGs to WebP; **port** the new metallic spaceship navbar from `portal/src/` into `src/` |
| **Fonts (Offline LAN)** | Google Fonts CDN in `index.html` (**fails offline**) | Local `@fontsource/bangers`, `@fontsource-variable/fredoka`, `@fontsource-variable/nunito`, `@fontsource/jetbrains-mono` | **Migrate** `@fontsource` offline bundles into root `package.json` & remove CDN tags |
| **Audio** | `src/utils/soundEngine.ts` + `SoundContext.tsx` (WebAudio synth) | `portal/src/audio.js` (WebAudio synth, muted by default, `localStorage` pref) | **Keep** `soundEngine.ts` + align default mute policy for 200+ laptops |
| **Backend Integration** | `apiClient.ts` talks to `/api/v1` (Node/Prisma) & `GameContext` runs demo `localStorage` mocks | Full integration with `server/amongus/` (`/api/health`, `/api/login`, `/api/register`, `/api/state`, `/api/lobby`, `/api/role/*`, `/api/tools/*`, `/api/vote`, `/api/whisper`, `/api/board`, `/api/workspace/*`, `/api/mod/*`, `/api/admin/*`) | **Migrate** all FastAPI API wrappers + TS types into `src/services/` |
| **WebSocket & Clock Sync** | **Missing** in `src/` (only stub `socketUrl` in `runtimeMode.ts`) | Native `/ws` nudge listener (`{"t":"v"}`), backoff reconnect, `noteServerTime()`, `roundTime()`, 120–620 ms jitter refetch in `useLive` | **Migrate** `api.js` live hooks (`useLive`, `useNow`, `noteServerTime`, `roundTime`, `/ws`) into `src/services/` |
| **Browser Coding IDE & Pyodide** | `@monaco-editor/react` (uses `cdn.jsdelivr.net` by default -> **fails offline!**) + regex mock `checkFix` | CodeMirror 6 lazy chunk (`Editor.jsx`, `clike.js`) + offline Pyodide Web Worker (`worker.js`, `runner.py`, `results.js`, `queue.js`, `workspace.js`, `portal/public/runtime/`) | **Migrate** `portal/public/runtime/` to `public/runtime/` & port live workspace hooks (`workspace.js` + offline editor) |
| **Member 8 Staff Consoles** | `AdminDashboardPage.tsx` (mock demo state only; missing Mod & Projector) | `Admin.jsx` (Admin/MC/Judge + CSV/cards), `Mod.jsx` (Zone Mod queue), `Projector.jsx` (1920×1080 display + Finale RevealWall/Replay), `Staff.jsx` | **Migrate** Member 8 consoles cleanly into `src/pages/staff/` under `/admin`, `/mod`, `/projector` (guarded from Team Portal) |
| **Showcase / Preview Tour** | `DemoControlBar.tsx` + `GameContext.tsx` (13 screens on `localStorage`) | `preview.js` + `fixtures.js` (`VITE_PREVIEW` / `health.demo` tour) | **Preserve** `DemoControlBar` strictly gated behind Showcase/Demo mode; zero mock/demo leaks in production |

---

## 2. Detailed Migration Inventory (Exclusive `portal/` Features -> `src/`)

### A. Navigation Bar Work (Preserve First!)
- `portal/src/navChrome.jsx` (`NavBrandMascot`, `NavIcon`, `SpaceshipHullAccents`) -> `src/components/layout/NavChrome.tsx`
- `portal/src/shell.jsx` (`TopBar` chamfered structure, active red illuminated border, mobile `#page-menu` drawer, `BottomNav`, `ScreenTour`) -> integrate into `src/components/layout/Navbar.tsx` (keeping Demo Control access only when in showcase mode)
- `portal/src/navigation.css` -> integrate scoped `.nav-header-wrap` / `.nav-chassis` / `.bar-link` styles into `src/styles/navbar.css`

### B. Core Live Engine, Session, WebSocket & Timers (`portal/src/api.js`)
- Bearer session storage (`amongus.team`, `amongus.staff`) with `useSyncExternalStore` + `storage` cross-tab invalidation + server `POST /api/logout` revocation + offline confirmation warning
- Native `/ws` nudge client + exponential backoff (`1s..15s` with jitter) + `useLive(path, opts)` coalesced fetcher with `120–620 ms` jitter
- Server clock offset (`noteServerTime`, `serverNow`, `roundTime`, `mmss`) replacing local `setInterval` timers in `src/context/GameContext.tsx`
- `ErrorBoundary.jsx` -> `src/components/ui/ErrorBoundary.tsx`

### C. Team Portal Flows & Rules (`portal/src/`)
1. **Landing & Public Health (`Landing.jsx`):** Poll `/api/health` (`demo`, `registration`, `start_at`, free-tier `waking` banner); preserve root `LandingPage.tsx` hero/visuals.
2. **Registration (`Register.jsx`):** Add required **Skill Tier** (`beginner` | `intermediate` | `advanced`), optional event invitation code (`health.registration_code`), registration-closed guard, fair-play checkbox, and one-time PIN reveal card -> `/api/register`. Preserve `corridor.png` background & `HudPanel`.
3. **Team Authentication (`Site.jsx` TeamLogin + `ui.jsx` Login):** Team Code + numeric PIN with Show/Hide toggle, `401` / `429 Retry-After` handling -> `/api/login`.
4. **Waiting Lobby (`Lobby.jsx`):** Live `/api/lobby` zone roster (`ship doctor` ready indicators), moderator name, scheduled-start countdown, **no role leakage**; keep `lobby.png` background & `CrewmateSprite`.
5. **Confidential Role Reveal & Auto-Hide (`Role.jsx` + `ui.jsx` `useHold`):**
   - Replace auto-revealing 750ms curtain in `CrewmateRevealPage.tsx` / `ImpostorRevealPage.tsx` with gated **`HoldButton` (`700ms`) -> `"SHHH..."` -> Splash**.
   - Role stored **exclusively in React component memory** (auto-clears after `12s` idle or `Hide now`). Never write roles to `localStorage`.
   - Render Impostor **Private Ally card** (`info.ally`).
6. **Impostor Dashboard (`play.jsx` `Sabotage`):**
   - Integrate into `SabotagePage.tsx` / private Role deck: tiered sabotage menu (`minor`/`major`/`critical` + heat + pts + lock state), Budget (`used/total`), Cooldown countdown, 7-segment Heat meter, drop windows (`[240, 540, 840]`), Red Herrings, Vent checkbox, Wildcard unified-diff modal (`/api/role/wildcard`), Last Stand (`/api/role/sabotage`), Smear Tip (`/api/role/smear`), Back Channel (`/api/role/backchannel`, 3 msgs/round), Queued patches list.
7. **Crewmate, Detective, Ghost & Tools (`play.jsx` `Detective`, `ToolsTab`, `ReactorBanner`, `Whisper`):**
   - **Detective:** Module picker (Orbit Mart: `accounts`, `inventory`, `shipping`, `billing`, `reports`) + private YES/NO response -> `/api/role/detective`.
   - **Ship Scan:** Once/round module-health scan (`/api/tools/scan`) upgrading into premium 5-module isometric Ship Map.
   - **Hint Token (`-5 pts`, `/api/tools/hint`), Revert Token (`/api/tools/revert` + `ship revert` CLI guide), Emergency Buzzer (`/api/tools/buzzer` + huddle banner), Raise Dispute (`/api/dispute`).**
   - **Reactor Meltdown:** `ReactorBanner` + zone alert + `ship reactor` / `/api/workspace/reactor` check.
   - **Ghost Mode:** 50% organic fix points explanation, blocked voting/sabotage/patches, 10-word Ghost Whisper composer (`/api/whisper`).
8. **Mission Workspace / `ship` CLI (`Mission.jsx`, `portal/src/mission/*`):**
   - Support **both** laptop workflow (`ShipPanel` status via `ship doctor/start/watch/test/upload` + copyable commands) and browser coding workflow (`workspace.js` autosave + `409` patch conflict modal + Pyodide Web Worker offline pytest + C-family server compile queue `queue.js` + `PatchAlert` inline diffs + `DropTimeline` + `Chaos` card enforcement such as `comms_down`).
9. **Clues, Voting, Result & Leaderboard (`Clues.jsx`, `Voting.jsx`, `Result.jsx`, `Board.jsx`):**
   - **Clues:** Server-approved clue + screened Ghost `whisper` notes + unverified `smear` tips + past round history.
   - **Voting (`>= 1/3` valid votes, NOT `> 50%`!):** Candidate cards + Ghost non-voting cards + `Skip` + optional Module & Drop-Window Evidence (`+5 pts`) + sticky editable Ballot Receipt until `lockAt`.
   - **Result:** Airlock sequence + `ejected` / `tie` / `floor` / `skip` / `no_votes` + pending moderator confirmation.
   - **Leaderboard:** Searchable/zone-filterable table with **strict role hiding** while `revealed === false`, revealing Roles/Fixes/Sabotage/Votes & `₹10,000` prize bands only after MC finale (`board.revealed === true`), plus Find My Team jump.

### D. Member 8 Consoles & Lab (`portal/src/Admin.jsx`, `Mod.jsx`, `Projector.jsx`, `Staff.jsx`, `Lab.jsx`)
- **Admin/MC/Judge (`Admin.jsx`):** Round control (`start`, `pause`, `resume`, `scale`, `skip`), MC stage (`reveal`, `chaos`, `finale`, `notice`), Registration toggle & schedule, CSV import / team remove, Zone/Role preview & seal (`assign_roles`), `TeamPin` masked toggle, Compiler queue monitor, Snapshot/Restore, Flagged submissions, Prize preview, Score adjustments, Test overrides, Dispute rulings, Audit log viewer, Private CSV exports (`totals`, `scores`, `votes`, `audit`, `roles`, `registrations` via Blob URL), Printable Team Cards/Ballots.
- **Zone Moderator (`Mod.jsx`):** Zone selector (Admin), Buzzer alert, Live roster (with laptop `doctor_ok` & browser tag), Clue Draft Approve/Reroll, Ejection Confirm/Cancel, Wildcard Diff Approve/Reject, Patch Conflict resolution, Sabotage Author Log, Ghost Whisper screening (`publish`/`reject`), Back-Channel audit, Dispute creation.
- **Projector (`Projector.jsx`):** 1920×1080 auto-scaled stage with Phase Pill, Countdown/Milestones, Drop Clock, Reactor Meltdown wall alarm, Chaos card, Leaderboard, Zone leaders, and Finale 3-stage show (`RevealWall` dense/expanded grid, `Replay` 5-round zone feed, `Results` 3-place podium & survival share).

---

## 3. Dependency Analysis

| Package / Asset | Exists in Root `package.json`? | Exists in `portal/`? | Action Required for Offline Consolidated Build |
| --- | --- | --- | --- |
| `@fontsource/bangers`, `@fontsource-variable/fredoka`, `@fontsource-variable/nunito`, `@fontsource/jetbrains-mono` | **NO** (`index.html` uses Google Fonts CDN!) | **YES** (`portal/package.json`) | Install exact Fontsource packages into root `package.json` & import in `src/main.tsx`; remove Google Fonts `<link>` tags from `index.html` |
| `public/runtime/` (Pyodide 3.14 + `pytest` wheels ~14.7 MB) | **NO** | **YES** (`portal/public/runtime/`) | Copy `portal/public/runtime/` to root `public/runtime/` (keeps offline in-browser Python testing working) |
| **WebSocket client** | **No extra npm pkg needed** | Native `WebSocket` (`api.js`) | Use native browser `WebSocket` against FastAPI `/ws` (do **not** install `socket.io-client`) |
| **Code Editor (`@monaco-editor/react` vs `@codemirror/*`)** | `@monaco-editor/react ^4.6.0` (loads CDN by default!) | `@codemirror/*` (`Editor.jsx`, ~387 KB lazy-loaded, offline-ready) | **Critical Catch:** Unconfigured `@monaco-editor/react` requests `cdn.jsdelivr.net`. Recommend importing `@codemirror/*` from `portal/` for the offline Live Mission Editor (with `PATCH` line badges & `goTo` line flash) OR explicitly configuring local `monaco-editor` workers (larger ~5+ MB footprint) — keep Monaco only if offline-bundled cleanly |
| `framer-motion`, `lucide-react`, `react-router-dom`, `tailwindcss v4` | **YES** | Tailwind v4 only | Reuse root dependencies; no unnecessary new packages |

---

## 4. Files to Preserve, Migrate & Propose for Removal

### Files to Preserve
- **Visual Brand & Components (`src/`):** `src/index.css`, `src/styles/tokens.css`, `src/assets/backgrounds/SpaceshipBridgeBackground.tsx`, `src/assets/characters/CrewmateSprite.tsx`, `src/assets/icons/AmongUsBrandMark.tsx`, `src/components/ui/{HudPanel,TacticalButton,StatusBadge,SectionHeader,GameTaskBar}.tsx`, `src/components/game/{AirlockTransition,ConfettiOverlay,FloatingAstronauts,StarfieldLayer}.tsx`, `src/context/{SoundContext,ToastContext}.tsx`, `src/utils/{soundEngine,formatters}.ts`, all 13 `src/pages/*.tsx` visual layouts (plus `public/assets/backgrounds/*.png` + WebP conversions).
- **Preserve Navbar Work (`portal/src/` -> `src/`):** `portal/src/navChrome.jsx`, `portal/src/shell.jsx`, `portal/src/navigation.css`.
- **Authoritative Backend & Tooling:** Entire `server/amongus/`, `server/tests/`, `ship/`, `challenge/`, `pack/`, `sim/`, `docs/{DECISIONS,RUNBOOK}.md`.
- **Legacy Preservation:** `server/src/` (keep untouched per Member boundaries) & `src/context/GameContext.tsx` + `src/components/layout/DemoControlBar.tsx` + `src/data/mockGameData.ts` (isolated cleanly under showcase/demo mode).

### Files to Migrate (`portal/` -> root)
- `portal/public/runtime/*` -> `public/runtime/*`
- `portal/public/art/*.webp` (fallback / supplementary backdrops if needed alongside root backgrounds) -> `public/art/`
- `portal/src/navChrome.jsx`, `shell.jsx`, `navigation.css` -> `src/components/layout/{NavChrome.tsx,Navbar.tsx}` + `src/styles/navbar.css`
- `portal/src/api.js`, `preview.js`, `fixtures.js`, `ErrorBoundary.jsx` -> `src/services/{liveApi.ts,wsClient.ts,clock.ts,previewTour.ts,previewFixtures.ts}` + `src/components/ui/ErrorBoundary.tsx`
- `portal/src/play.jsx`, `Role.jsx`, `Mission.jsx`, `Clues.jsx`, `Voting.jsx`, `Result.jsx`, `Board.jsx`, `Lobby.jsx`, `Register.jsx`, `Landing.jsx` logic -> typed hooks & integrated into root `src/pages/*.tsx` (plus new `src/components/mission/` & `src/pages/staff/{AdminPage,ModPage,ProjectorPage,StaffGate}.tsx`)
- `portal/src/mission/*` -> `src/mission/*` (`workspace.ts`, `runner.ts`, `worker.js`, `runner.py`, `results.ts`, `queue.ts`, `clike.ts`, `Editor.tsx`, `parts.tsx`)
- `portal/e2e/{smoke.mjs,runner.mjs,mission.mjs,pack_bundles.py,queue.test.mjs}` -> root `e2e/`

### Files Proposed for Removal (ONLY After Full Migration & Explicit Approval)
- `portal/` (entire redundant app, `portal/package.json`, `portal/node_modules`, `portal/dist/`, `portal/src/`, `portal/e2e/` once moved)

---

## 5. Backend, Build & Deployment Changes Required (Minimal)

1. **`server/amongus/main.py` (line 83):** Change default static directory `dist = Path(config.env("UI", REPO / "portal" / "dist"))` -> `REPO / "dist"`. (`AMONGUS_UI` env override allows zero-downtime side-by-side testing before switching default!)
2. **`server/amongus/api.py` (line 530):** Update fallback help text (`npm run build` at repo root instead of `portal`).
3. **`vite.config.ts` (root):** Add `server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000', '/ws': { target: 'ws://127.0.0.1:8000', ws: true } } }` matching `portal/vite.config.js`, keep `build.outDir: 'dist'`.
4. **`deploy/Dockerfile`, `Makefile`, `.github/workflows/ci.yml`, `vercel.json`:** Point `ui` build & `COPY dist ./dist` & `AMONGUS_UI=/app/dist` & Playwright E2E scripts to the consolidated root build instead of `cd portal`.
5. **`.gitignore` Cleanup Required Before Commit:** Root `.gitignore` currently has unresolved `<<<<<<< HEAD` / `>>>>>>> deb2a05` markers and ignores `dist/` (which hides committed `dist/` if FastAPI relies on a checked-in `dist/` bundle for air-gapped LAN servers). Align `.gitignore` cleanly with user/team approval.

---

## 6. Member 8 Impact Assessment & Coordination
- **Impact Level: HIGH (Must Coordinate Before Deleting `portal/`).**
- Member 8's live production consoles (`/admin`, `/mod`, `/projector`) **only** exist in `portal/src/` today (`Admin.jsx`, `Mod.jsx`, `Projector.jsx`, `Staff.jsx`). Root `src/pages/AdminDashboardPage.tsx` uses local demo mocks and does NOT connect to FastAPI `/api/admin/*`, `/api/mod/*`, `/api/projector`, or `/api/staff/login`.
- **Plan:** Port Member 8's `Admin.jsx`, `Mod.jsx`, `Projector.jsx`, and `Staff.jsx` intact into `src/pages/staff/` cleanly isolated from team routes (`TopBar` / `.nav-chassis` never wraps `/admin`, `/mod`, `/projector`), keeping Member 8's `.staff-console`, CSV/print-card popups, Pin masking, Projector `1920×1080` scaling Stage, and API contracts identical. Request Member 8 sign-off on `e2e/smoke.mjs` Staff + Projector assertions prior to removing `portal/`.

---

## 7. Concurrency Analysis (Target: 200–300 Concurrent Users)
- **Baseline Proven Evidence (`README.md` / `CLAUDE.md`):** FastAPI server has been tested via `sim/portal_load.py` at **177 concurrent connections** (4 ms median / 17–60 ms p95) and **566 screens** (`2.8 s` p95 with `AMONGUS_NUDGE_GAP=1.5` + `ViewCache=1s`). **No local 200–300 load run has been verified yet on this Windows host or on the consolidated `src/` bundle.**
- **Mandatory Consolidated Design Rules Before Load Testing 200–300 Users:**
  1. **Preserve Client Jitter (`120–620 ms`) & `useLive` Coalescing:** Port `useLive` verbatim from `portal/src/api.js` so 300 clients do not stampede `/api/state` on the same millisecond.
  2. **Eliminate 2 MB Background PNGs:** Convert the 8 PNGs in `public/assets/backgrounds/` (~16.7 MB total) to compressed `.webp` (~80–120 KB each) and remove duplicate copies from `src/assets/backgrounds/` (keeping lossless `.png` archive outside `dist/`).
  3. **Code Splitting & Offline Editor:** Lazy-load Monaco/CodeMirror + Admin/Mod/Projector + Pyodide so first paint on `/`, `/lobby`, and `/voting` stays tiny (`< 200 KB` gzipped JS initial payload).
  4. **Check LAN NAT Guard Limits (`server/amongus/guard.py`):** If 300 concurrent users sit behind one campus NAT gateway (single IP), default `AMONGUS_WS_PER_IP=250` (`guard.py` line 62) will reject socket #251+ with WS close `1008`, and `AMONGUS_IP_RATE=250` / `IP_BURST=500` must be sized + tested using `sim/portal_load.py --teams 150 --per-team 2` before making any capacity claim.

---

## 8. Estimated Migration Complexity & Phased Execution Plan

- **Estimated Complexity:** **Medium–High (~4–6 focused engineering stages)** across frontend TS porting, offline editor/font/Pyodide bundling, Member 8 staff console preservation, and FastAPI/CI/E2E verification.
- **Recommended Safe Migration Order (After Approval):**
  - **Stage M1 — Offline Core & Proxy Foundation:** Bundle `@fontsource` fonts + `public/runtime/` Pyodide into root, convert 8 PNG backgrounds to optimized WebP, configure Vite `/api` + `/ws` proxy, resolve offline editor strategy (CodeMirror 6 vs bundled Monaco), add `ErrorBoundary` & `useLive` / `/ws` / clock sync hooks in `src/services/`.
  - **Stage M2 — Navbar Preservation & App Shell:** Port `portal/src/{navChrome.jsx, shell.jsx, navigation.css}` into `src/components/layout/Navbar.tsx` + `src/styles/navbar.css` cleanly inside the root architecture; isolate showcase `DemoControlBar`.
  - **Stage M3 — Team Live Routes Integration:** Wire Auth/Registration (`Skill Tier`, Team Code + PIN), Lobby, Hold-to-Reveal & Memory-Only Role + Ally, Crewmate/Detective/Ghost tools & Whisper, Impostor Sabotage Deck + Back Channel, Clues, Evidence Voting (`>= 1/3`), Result, Leaderboard, and Mission workspace (`ship` CLI + browser runner) inside root `src/pages/*.tsx` while preserving the approved `src/` UI.
  - **Stage M4 — Member 8 Staff Consoles & Lab Routes:** Port `Admin`, `Mod`, `Projector`, `StaffGate`, and `Lab` cleanly into `src/pages/staff/` and mount routes `/admin`, `/mod`, `/projector`, `/lab`.
  - **Stage M5 — Verification Against FastAPI & Load Tests:** Point `AMONGUS_UI=./dist` (keeping `portal/` intact as fallback!), run `vite build`, `e2e/runner.mjs`, `e2e/smoke.mjs`, `e2e/mission.mjs`, `pytest server/tests/test_static.py`, offline Playwright audit (`0` external requests), and `sim/portal_load.py` at 200–300 connections.
  - **Stage M6 — Safe Removal Approval:** Only after Stage M5 passes cleanly and explicit approval is given, switch `server/amongus/main.py` default to `REPO / "dist"`, update `Makefile`/`Dockerfile`/`ci.yml`, and remove `portal/`.

