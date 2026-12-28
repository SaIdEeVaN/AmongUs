# Member 7 — Feature Completion Matrix (Consolidated Root `src/`)

**Updated:** 2026-12-27 (Single Frontend Consolidation Complete & Verified on `shyam`)  
**Target Frontend:** Root `src/` (React 18 + Vite 6 + TypeScript)  
**Authoritative Backend:** `server/amongus/` (FastAPI + SQLite WAL)

**Scale:** `0%` Missing | `25%` Static UI / demo-only | `50%` Partial | `75%` Implemented in `src/` & backend-tested (pending dedicated interactive E2E) | `100%` Implemented, integrated & verified E2E.

---

## Module 1 — Portal Shell & Live Connection (Weight: 25% | Score: 94.4%)

| Module | Requirement | Implementation | File Path | Status | Verification |
| --- | --- | --- | --- | --- | --- |
| M1 | Shared application shell & original navbar | Preserved original `Navbar.tsx` + `Footer.tsx` + `LiveContext` + `ErrorBoundary` | `src/components/layout/Navbar.tsx`, `src/context/LiveContext.tsx` | Complete and verified (`100%`) | `smoke.mjs` (desktop/laptop/phone, 0 overflow, 0 errors) |
| M1 | Routing & team/staff session handling | 13 team routes + `/admin`, `/mod`, `/projector` + `RequireTeam` + Bearer auth & clean sign-out | `src/App.tsx`, `src/services/liveApi.ts` | Complete and verified (`100%`) | `smoke.mjs` & `mission.mjs` (zero 401 races on logout) |
| M1 | Offline fonts, WebP artwork, audio & local Monaco/Pyodide | `@fontsource*` bundled locally, 8 `.webp` scenes (~2.2 MB total), WebAudio synth, local Monaco `?worker`s, `public/runtime/` Pyodide | `src/main.tsx`, `src/mission/MonacoEditor.tsx`, `public/runtime/` | Complete and verified (`100%`) | `smoke.mjs` (0 external requests), `runner.mjs` (R1–R5 Pyodide pass) |
| M1 | WebSocket client (`/ws`) | Native WebSocket nudge listener + exponential backoff + `120–620ms` jitter | `src/services/liveApi.ts` | Complete and verified (`100%`) | `portal_load.py` (`207/207` & `306/306` simultaneous sockets, `0` reconnects) |
| M1 | Clock-offset correction | `noteServerTime()` / `serverNow()` synced from server `now` | `src/services/liveApi.ts` | Complete and verified (`100%`) | `mission.mjs` & `smoke.mjs` |
| M1 | Server-synchronized round timer | Live `roundTime(ev, now)` driving countdown badges & locks | `src/services/liveApi.ts`, `src/pages/GameplayPage.tsx` | Complete and verified (`100%`) | `mission.mjs` (22:00 hard stop lock verified) |
| M1 | Phase banner | Round status banners (`setup`, `running`, `break`, `finished`), standby views | `src/pages/GameplayPage.tsx`, `src/components/game/LiveAlertsBanner.tsx` | Complete and verified (`100%`) | `smoke.mjs` & `mission.mjs` |
| M1 | Reactor Meltdown alert (4-min countdown) | Zone meltdown banner + `/api/workspace/reactor` verification control | `src/components/game/LiveAlertsBanner.tsx`, `src/pages/GameplayPage.tsx` | Implemented (`75%`) | Type-checked + FastAPI reactor tests pass; UI click pending dedicated meltdown E2E |
| M1 | Chaos Card alerts | Chaos alerts & `comms_down` Run Code lockout | `src/components/game/LiveAlertsBanner.tsx`, `src/pages/GameplayPage.tsx` | Implemented (`75%`) | Type-checked + backend chaos tests pass; UI chaos click pending E2E |

## Module 2 — Registration & Sign-In (Weight: 15% | Score: 96.4%)

| Module | Requirement | Implementation | File Path | Status | Verification |
| --- | --- | --- | --- | --- | --- |
| M2 | Team name | Validated `name` input -> `POST /api/register` | `src/pages/RegisterPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` |
| M2 | Two participant details | Squad Lead + Co-Pilot name & email validation | `src/pages/RegisterPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` |
| M2 | Contact information | Email / phone contact guard + confirmation screen | `src/pages/RegisterPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` |
| M2 | Skill tier (`beginner`/`intermediate`/`advanced`) | Required select driving backend balanced zone split | `src/pages/RegisterPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` |
| M2 | Published rules, scoring, tie-break & prize info | Official `>= 1/3` vote floor, Ghost 50%, `₹10,000` prize split, live `/api/health` card | `src/pages/LandingPage.tsx`, `src/data/eventData.ts` | Complete and verified (`100%`) | `smoke.mjs` (`01-landing-desktop.png` & phone rules drawer) |
| M2 | Registration closed state | Locked banner & disabled submit when `health.registration === false` | `src/pages/RegisterPage.tsx`, `src/pages/LandingPage.tsx` | Implemented (`75%`) | Verified in FastAPI `test_lobby.py`; UI conditional inspected |
| M2 | Team code & PIN authentication | Team login + Show/Hide PIN + Staff toggle + showcase quick-try | `src/pages/LoginPage.tsx`, `src/pages/LandingPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` (`T05`, `admin`, `Try as Impostor`) |

## Module 3 — Role & Impostor Screens (Weight: 25% | Score: 80.9% overall / 85.9% active scope)

| Module | Requirement | Implementation | File Path | Status | Verification |
| --- | --- | --- | --- | --- | --- |
| M3 | Hold-to-reveal secret role | `700ms` Hold-to-Decrypt gate -> `Shhh...` -> `/api/role/reveal` | `src/pages/RoleRevealPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` hold gesture -> `IMPOSTOR` splash (`06-impostor-reveal.png`) |
| M3 | Auto-hide idle / manual hide | `12s` idle auto-hide timer + `Hide Now` button | `src/pages/RoleRevealPage.tsx` | Implemented (`75%`) | Code verified + button visible in `06-impostor-reveal.png`; 12s timeout not waited in E2E |
| M3 | Never persist secret role in client storage | Role strictly in React state; `localStorage`/`sessionStorage`/`/api/board` audited | `src/pages/RoleRevealPage.tsx`, `src/pages/LeaderboardPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` runtime assertions + `test_game_flow.py` |
| M3 | Private ally card | Assigned Impostor ally badge (`CrewmateSprite`, name, code) | `src/pages/RoleRevealPage.tsx` | Complete and verified (`100%`) | Visual verification in `06-impostor-reveal.png` (`T22`) |
| M3 | Sabotage menu (tier, heat, points) | Catalog with `minor`/`major`/`critical` pills, lock reasons, Queue action | `src/pages/SabotagePage.tsx` | Complete and verified (`100%`) | `08-sabotage-desktop.png` + `mission.mjs` queue & delivery |
| M3 | Sabotage budget (`used/total`) | Live HUD budget status badge | `src/pages/SabotagePage.tsx` | Complete and verified (`100%`) | `08-sabotage-desktop.png` (`BUDGET 1/2`) |
| M3 | Cooldown timer | Live server cooldown countdown | `src/pages/SabotagePage.tsx` | Complete and verified (`100%`) | `08-sabotage-desktop.png` (`COOLDOWN 01:31`) |
| M3 | Queued sabotages & drop windows (`04:00`, `09:00`, `14:00`) | Active queue display & `DropTimeline` on Mission | `src/pages/SabotagePage.tsx`, `src/mission/parts.tsx` | Complete and verified (`100%`) | `08-sabotage-desktop.png`, `mission.mjs` drop delivery |
| M3 | Own heat meter | 7-segment heat meter & threshold legend | `src/pages/SabotagePage.tsx` | Implemented (`75%`) | Visualized in `08-sabotage-desktop.png` |
| M3 | Wildcard submission | Custom unified-diff modal -> `/api/role/wildcard` | `src/pages/SabotagePage.tsx` | Implemented (`75%`) | Backend `test_game_flow.py` passes; UI form ready |
| M3 | Reactor Meltdown (Impostor) | Critical Reactor item queued via `/api/role/sabotage` | `src/pages/SabotagePage.tsx` | Implemented (`75%`) | Backend passes; catalog renders cleanly |
| M3 | Vent | `Vent Next Drop` stealth modifier | `src/pages/SabotagePage.tsx` | Implemented (`75%`) | Visible in `08-sabotage-desktop.png` |
| M3 | Red Herring | Decoy patch queue (`/api/role/sabotage` `herring`) | `src/pages/SabotagePage.tsx` | Implemented (`75%`) | Backend `test_game_flow.py` passes |
| M3 | Cascade | Cut in backend rulebook (`docs/DECISIONS.md` #133) | — | Cut / N/A (`0%` in 17-row base) | `docs/DECISIONS.md` |
| M3 | Last Stand | Round 5 free Critical sabotage trigger | `src/pages/SabotagePage.tsx` | Implemented (`75%`) | Implemented with R5 gating |
| M3 | Smear Tip | Moderator-published tip composer (`/api/role/smear`) | `src/pages/SabotagePage.tsx` | Implemented (`75%`) | Visible in `08-sabotage-desktop.png` |
| M3 | Back Channel (3 short msgs/round) | Private ally chat panel (`/api/role/backchannel`) | `src/pages/SabotagePage.tsx` | Implemented (`75%`) | Rendered cleanly in `08-sabotage-desktop.png` with zero logout 401 races |

## Module 4 — Crewmate, Detective & Ghost Screens (Weight: 20% | Score: 78.1%)

| Module | Requirement | Implementation | File Path | Status | Verification |
| --- | --- | --- | --- | --- | --- |
| M4 | Private Detective Q&A | Orbit Mart module selector & private YES/NO panel (`/api/role/detective`) | `src/components/game/DetectiveTerminal.tsx`, `src/pages/RoleRevealPage.tsx` | Implemented (`75%`) | Type-checked + backend pytest pass |
| M4 | Ship Scan module-health chart (once/round) | 5-module clean/compromised diagnostic bars (`/api/tools/scan`) | `src/components/game/ShipToolsPanel.tsx` | Implemented (`75%`) | Type-checked + backend pytest pass |
| M4 | Hint Token (cost 5 pts) | Unlock clue nudge via `POST /api/tools/hint` | `src/components/game/ShipToolsPanel.tsx` | Implemented (`75%`) | Type-checked + backend pytest pass |
| M4 | Revert Token & CLI instructions | Sabotage rollback (`POST /api/tools/revert`) + `ship` CLI parity panel | `src/components/game/ShipToolsPanel.tsx`, `src/pages/GameplayPage.tsx` | Complete and verified (`100%`) | Verified in `07-mission-desktop.png` & `mission.mjs` |
| M4 | Ghost status & 50% fix-points explanation | Top ejected Ghost banner across Gameplay & Voting | `src/pages/GameplayPage.tsx`, `src/pages/VotingPage.tsx` | Implemented (`75%`) | Type-checked + Ghost rules verified in `test_rules.py` |
| M4 | Ghost whisper (10-word limit, once/round) | Word-counted composer -> `POST /api/whisper` | `src/components/game/GhostWhisperBox.tsx`, `src/pages/VotingPage.tsx` | Implemented (`75%`) | Type-checked + backend pytest pass |
| M4 | No voting access for ghosts | Server ballot lock + disabled UI for ejected teams | `src/pages/VotingPage.tsx` | Implemented (`75%`) | Backend `test_rules.py`/`test_game_flow.py` verified |
| M4 | Emergency buzzer & huddle banner | Trigger `/api/tools/buzzer` + live top huddle banner | `src/components/game/ShipToolsPanel.tsx`, `src/components/game/LiveAlertsBanner.tsx` | Implemented (`75%`) | Type-checked + backend pytest pass |

## Module 5 — Round Screens (Weight: 15% | Score: 85.0%)

| Module | Requirement | Implementation | File Path | Status | Verification |
| --- | --- | --- | --- | --- | --- |
| M5 | Approved clue reveal | Server-driven `state.clue` & prior zone history log | `src/pages/ClueRevealPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` & `09-clues-desktop.png` |
| M5 | Published anonymous ghost whispers | Anonymous Ghost Whisper feed in Clue Reveal | `src/pages/ClueRevealPage.tsx` | Implemented (`75%`) | Type-checked + backend moderation verified |
| M5 | Published Smear Tips | Badged unverified tip cards in Clue Reveal | `src/pages/ClueRevealPage.tsx` | Implemented (`75%`) | Type-checked + backend verified |
| M5 | Discussion phase countdown | Synced discussion / voting deadline timer | `src/pages/ClueRevealPage.tsx` | Complete and verified (`100%`) | Verified in `09-clues-desktop.png` |
| M5 | Voting form (`>= 1/3` floor, Skip) | Suspect cards + Ghost non-voter cards + Skip + `>= 1/3` rule notice | `src/pages/VotingPage.tsx` | Implemented (`75%`) | `smoke.mjs` & `10-voting-desktop.png` |
| M5 | Module & time-window evidence fields | Optional evidence dropdowns (`+5 pts`) on ballot | `src/pages/VotingPage.tsx` | Implemented (`75%`) | Type-checked + backend `test_game_flow.py` pass |
| M5 | Server-controlled voting deadline | Synchronized opens/lock countdown & auto-lock | `src/pages/VotingPage.tsx` | Implemented (`75%`) | `10-voting-desktop.png` & clock sync verified |
| M5 | Vote receipt | Editable Ballot Saved receipt until `lockAt` | `src/pages/VotingPage.tsx` | Implemented (`75%`) | Type-checked + hooks fix verified |
| M5 | Own points by category & round | Live team totals & rank in Mission + Leaderboard breakdown | `src/pages/GameplayPage.tsx`, `src/pages/LeaderboardPage.tsx` | Complete and verified (`100%`) | `mission.mjs` verified backend score gain on submit |
| M5 | Leaderboard without unauthorized role disclosure | Role-confidential rankings unlocking Roles/Splits & Podium only on `board.revealed` | `src/pages/LeaderboardPage.tsx` | Complete and verified (`100%`) | `smoke.mjs` (`/api/board` confidentiality check + `12-leaderboard-desktop.png`) |

## Member 8 Consoles (Migrated & Verified in `src/pages/staff/`)

| Console | Route | File Paths | Verification |
| --- | --- | --- | --- |
| Staff Gate & Auth | `/admin`, `/mod` | `src/pages/staff/StaffGate.tsx`, `src/pages/staff/ui.tsx` | `smoke.mjs` admin login + token clearance |
| Admin / MC / Judges Console | `/admin` | `src/pages/staff/AdminPage.tsx` | `smoke.mjs` PIN masking toggle, `totals.csv` download, `blob:` printable cards popup, contrast verified (`13-admin-desktop.png`) |
| Zone Moderator Console | `/mod` | `src/pages/staff/ModPage.tsx` | `smoke.mjs` `Zone 1 console` verified, crisp ink tokens (`14-mod-desktop.png`) |
| Projector Stage & Finale | `/projector` | `src/pages/staff/ProjectorPage.tsx`, `art.tsx`, `crew.tsx` | `smoke.mjs` `Leaderboard` display, crisp typography (`15-projector-desktop.png`) |
