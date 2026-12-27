# AMONG US — Phase 01: Project Audit & Preservation Report

**Role:** Member 7 — Team Portal Frontend (React, Vite, Tailwind CSS)  
**Audit Date:** 2026-12-23  
**Current Branch:** `shyam` (clean working tree, tracking `origin/shyam` at `ce477f1`)  
**Scope:** Full repository inspection, demo preservation strategy, official rule compatibility, security & offline readiness, backend dependency mapping, and Phase 02 roadmap. No application source files were modified.

---

## 1. Repository & Architecture Overview

The repository currently contains **two parallel frontend/backend stacks**:

1. **Root Approved Demo Frontend (`src/`, `public/`, `index.html`, `package.json`, `vite.config.ts`) + Node/Express/Prisma/Socket.IO Foundation (`server/src/`, `server/prisma/`)**
   - **Frontend Stack:** React `^18.3.1`, Vite `^6.0.1`, TypeScript `~5.6.2`, Tailwind CSS `^4.0.0` (`@tailwindcss/vite`), Framer Motion `^11.11.0`, Lucide React `^0.454.0`, React Router DOM `^6.28.0`, Monaco Editor (`@monaco-editor/react` `^4.6.0`).
   - **Screens:** 13 routed pages (`01` Landing through `13` Admin Dashboard) in `src/pages/`.
   - **State:** `GameContext` (`src/context/GameContext.tsx`) backed by `localStorage` (`among_us_platform_demo_v1`) and mock fixtures (`src/data/mockGameData.ts`, `src/data/eventData.ts`).
   - **Audio & Transitions:** WebAudio synthesizer (`src/utils/soundEngine.ts`, `SoundContext.tsx`) + `AirlockTransition.tsx`, `StarfieldLayer.tsx`, `FloatingAstronauts.tsx`, `ConfettiOverlay.tsx`.
   - **Scaffolded Live Layer:** `src/config/runtimeMode.ts` (`VITE_APP_MODE=demo|production`) and `src/services/apiClient.ts` (7 REST helpers), not yet wired to UI pages.
   - **Node Backend (`server/src/`):** Express `^4.21.2`, TypeScript `^5.8.2`, Prisma `^6.5.0`, Socket.IO `^4.8.1`, JWT, bcryptjs, Zod. Provides `/api/v1/health`, `/auth`, `/events`, `/zones`, `/admin` and JWT-authenticated Socket.IO rooms.

2. **LAN Game Server (`server/amongus/`) + Parallel `portal/` (`portal/src/`)**
   - `server/amongus/` is a Python FastAPI + SQLite LAN server with 240+ pytest tests (`server/tests/`), `ship/ship.py` CLI, `challenge/`, and `pack/`.
   - `portal/` is a separate React 19 + Vite 7 + CodeMirror 6 frontend (`portal/src/*.jsx`) with offline `@fontsource` fonts and vendored Pyodide (`portal/public/runtime/pyodide-314.0.8/`). Note: `portal/node_modules` is not installed locally, so `portal` build fails until dependencies are installed.

---

## 2. Existing Project Inspection Summary

| Area | Current Implementation | File Paths |
| --- | --- | --- |
| **Entry Points** | `index.html` -> `src/main.tsx` -> `src/App.tsx` | `index.html`, `src/main.tsx`, `src/App.tsx` |
| **Routing** | `BrowserRouter` with 13 lazy-loaded routes (`/` to `/admin`) + `*` fallback | `src/App.tsx`, `src/data/routes.ts` |
| **Layout & Shared UI** | `Navbar`, `Footer`, `DemoControlBar`, `HudPanel`, `TacticalButton`, `StatusBadge`, `GameTaskBar`, `SectionHeader`, `SpaceshipBridgeBackground`, `CrewmateSprite` | `src/components/**`, `src/assets/**` |
| **State Management** | React Contexts: `GameContext`, `SoundContext`, `ToastContext` | `src/context/*.tsx` |
| **Auth & API** | Demo `loginParticipant` / `loginAdmin` in `GameContext`; `apiClient.ts` REST wrapper (unused by pages) | `src/context/GameContext.tsx`, `src/services/apiClient.ts` |
| **WebSocket / Socket.IO** | **None in `src/`** (`runtimeMode.ts` has `socketUrl` only; `socket.io-client` not installed) | `src/config/runtimeMode.ts` |
| **Timers** | Client-side `window.setInterval` in `GameContext` (21:32 default), `LobbyPage` (5:00), `ClueRevealPage` (3:00), `VotingPage` (5:00) | `src/context/GameContext.tsx`, `src/pages/*.tsx` |
| **Browser Coding IDE** | `@monaco-editor/react` in `GameplayPage` & `SabotagePage` with regex/string `checkFix` simulation | `src/pages/GameplayPage.tsx`, `src/pages/SabotagePage.tsx` |
| **External CDN Dependencies** | Google Fonts (`Bangers`, `Fredoka`, `JetBrains Mono`, `Nunito`) in `index.html` | `index.html` (lines 8–13) |
| **Tests** | No unit/E2E test runner in root `package.json`; Python pytest suite in `server/tests/` (`.venv` not present locally) | `package.json`, `server/tests/` |

---

## 3. Official Event Rule Compatibility Audit

| Rule / Requirement | Current Demo Behaviour | Compatibility Status |
| --- | --- | --- |
| **5 Rounds × 30-min script** | 5 rounds named correctly (`System Boot`..`Final Showdown`) | Compatible (names/count match; script phases need server sync) |
| **5 Zones (A–E)** | 5 zones in `mockGameData.ts` & `LobbyPage.tsx` | Compatible |
| **Registration includes Skill Tier; backend assigns Zone** | `RegisterPage.tsx` has `preferredZone` (`A`–`E`) and **no Skill Tier** (`Beginner`/`Intermediate`/`Advanced`) | **Mismatch** — must replace `preferredZone` with Skill Tier and let backend assign zone |
| **Team Code & PIN Auth** | Uses `Team ID` (`A01`) + `Access Code` (`AMONG-A01` / `DEMO`) | **Mismatch** — needs Team Code + PIN flow |
| **Server-authoritative phases & timers** | Client-side `setInterval` timers; client buttons advance rounds/phases | **Mismatch** — must be server-driven with clock-offset correction |
| **Sabotage drop windows (`04:00`, `09:00`, `14:00`) & hard stop (`22:00`)** | No drop window schedule or hard stop enforcement | **Missing** |
| **Clue reveal at `22:00`, Discussion `25:00–27:30`, Voting `27:30–29:00`, Resolution `29:00–30:00` + R4/R5 clue trimming** | Local 3:00 clue timer & 5:00 voting timer; no R4/R5 trimming | **Mismatch** |
| **Voting threshold: `>= 1/3` valid votes; ties eject nobody; Skip valid but cannot eject; Ghosts cannot vote** | `GameContext.tsx` & `VotingPage.tsx` enforce **`> 50%` majority** (`Math.floor(activeTeams.length / 2) + 1`) | **Mismatch** — must align with `>= 1/3` valid votes rule |
| **Impostors learn only assigned ally; other roles hidden** | `mockGameData.ts` bundles all 60 teams' roles; `LeaderboardPage` exposes roles | **Security / Rule Mismatch** |
| **Coding via local VS Code, Python & `ship` CLI** | `GameplayPage.tsx` uses Monaco Editor with simulated JS `checkFix` | **Obsolete for Live Mode** — keep in Demo Mode; replace in Live Mode with CLI/VS Code instructions, Revert Token, Ship Scan, and server status |
| **Zero external internet at runtime** | `index.html` loads Google Fonts from `fonts.googleapis.com` | **Mismatch** — must bundle fonts locally |

---

## 4. Verification Results (Non-Destructive)

| Check | Command | Outcome | Notes |
| --- | --- | --- | --- |
| **Git Status** | `git status; git branch -a; git remote -v` | **Pass** | Branch `shyam`, clean working tree |
| **Root Production Build** | `cmd /c "npm run build"` (`tsc -b && vite build`) | **Pass** | Built `dist/` in 9.76s, 0 TS/Vite errors |
| **Server TypeScript Build** | `cmd /c "cd server && npm run build"` | **Pass** | `tsc -p tsconfig.json` exited 0 |
| **Prisma Schema Validate** | `cmd /c "cd server && npx prisma validate"` | **Fail (Env)** | `P1012: Environment variable not found: DATABASE_URL` |
| **Portal Vite Build** | `cmd /c "cd portal && npm run build"` | **Fail (Deps)** | Missing `portal/node_modules` (`@fontsource-variable/fredoka` not found) |
| **External CDN Scan** | `Select-String` on `index.html`, `src/**` | **1 Finding** | `fonts.googleapis.com` & `fonts.gstatic.com` in `index.html` |

---

## 5. Evidence-Based Completion Summary

| Metric | Percentage | Basis |
| --- | --- | --- |
| **Demo Completion** | **95.0%** | All 13 screens, DemoControlBar, audio, animations, and build verified |
| **UI Implementation (Member 7 Baseline)** | **42.0%** | Approved visual shell & 13 screens exist; missing live-specific UIs (Detective, Ship Scan, Ghost Whispers, Chaos/Reactor alerts, Hold-to-Reveal, Back Channel) |
| **Live Functionality** | **5.0%** | `runtimeMode.ts` and `apiClient.ts` scaffolded, not wired to pages |
| **Backend Integration** | **5.0%** | 7 REST wrappers in `apiClient.ts`; 0 wired to UI; 0 WebSocket integration |
| **Testing & Verification** | **15.0%** | `tsc -b && vite build` passes; no automated unit/E2E tests in root `src/` |
| **Overall Weighted Member 7 Completion** | **14.3%** | Weighted across Modules 1–5 (Remaining work: **85.7%**) |

---

## 6. Recommended Phase 02 Implementation Order

1. **Phase 02 — Offline Assets & Runtime Isolation:** Bundle fonts locally (`@fontsource` / `public/fonts/`), compress/convert 2MB PNGs (preserving originals), enforce strict `VITE_APP_MODE` gating so `DemoControlBar` and `mockGameData` never ship/activate in `production`.
2. **Phase 03 — Live Shell, Auth & WebSocket Client:** Implement authenticated WebSocket client, clock-offset sync, server-authoritative round/phase timer, Reactor Meltdown & Chaos Card alerts, and Team Code + PIN login + Skill Tier registration.
3. **Phase 04 — Role & Impostor Portal:** Build Hold-to-Reveal (memory-only role state), Ally Card, Sabotage menu (tier/heat/points/budget/cooldown/drop windows), Wildcard, special abilities, Smear Tip, and Back Channel.
4. **Phase 05 — Crewmate, Detective & Ghost Portal:** Build Private Detective Q&A, Ship Scan chart, Hint Token, Revert Token + CLI guide, Ghost 50% fix status, and 10-word Ghost Whisper form.
5. **Phase 06 — Round Screens, Voting & Standings:** Wire approved clue reveal, whispers, Smear Tips, evidence-tagged voting form (`>= 1/3` rule), vote receipt, per-round/category points, and role-safe leaderboard.
