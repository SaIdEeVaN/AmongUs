# Member 7 — Competition Security Audit (`SECURITY_AUDIT.md`)

**Scope:** Root Team Portal Frontend (`src/`, `index.html`, `public/`) evaluated against live competition security requirements (100–120 participants, 50–60 teams, 5 zones, offline venue LAN).

---

## 1. Critical Findings in Current Demo Codebase

| # | Vulnerability / Risk | Location | Severity | Live Mode Remediation |
| --- | --- | --- | --- | --- |
| 1 | **Secret roles persisted in `localStorage`** | `src/context/GameContext.tsx` (`among_us_platform_demo_v1` stores `teams[].role` and `demoRoleOverride`) | **CRITICAL** | Never store secret role or ally identity in `localStorage`, `sessionStorage`, or IndexedDB. Hold role only in React memory during active hold-to-reveal. |
| 2 | **Hardcoded role assignments in frontend bundle** | `src/data/mockGameData.ts` (`isImpostor = idx === 3 \|\| idx === 6 \|\| idx === 9 \|\| idx === 11`) | **CRITICAL** | Tree-shake `mockGameData.ts` out of `VITE_APP_MODE=production` builds via dynamic/conditional import. |
| 3 | **Unauthorized role-specific routes** | `src/App.tsx` (`/role-reveal/crewmate`, `/role-reveal/impostor`, `/sabotage` directly navigable) | **HIGH** | Protect role-specific routes in Live Mode with server-verified session guards; redirect unauthorized teams to `/mission`. |
| 4 | **Role disclosure on Leaderboard & Elimination** | `src/pages/LeaderboardPage.tsx`, `src/pages/EliminationPage.tsx` (`remainingImpostors` count, role badges, client prize calculation) | **HIGH** | Strip all role indicators and `remainingImpostors` counts from Live Mode until the backend finale reveal; render server-computed standings only. |
| 5 | **Client-controlled scoring & phase transitions** | `src/context/GameContext.tsx` (`submitCodeFix`, `reviewSabotageRequest`, `resolveZoneVoting`, `advanceToNextRound`) | **CRITICAL** | Remove all client-side score/phase mutation in Live Mode; all transitions and scores must come from server WebSocket/API responses. |
| 6 | **Mock credentials in frontend source** | `src/pages/LoginPage.tsx` (`AMONG-A01`, `ADMIN-2026`), `src/data/mockGameData.ts` (`AMONG-${id}`) | **HIGH** | Gate demo credential hints and `loginAdmin` behind `!isProductionMode()`; use server Team Code + PIN and staff login endpoints in Live Mode. |
| 7 | **Unauthenticated staff route (`/admin`)** | `src/App.tsx`, `src/pages/AdminDashboardPage.tsx` | **HIGH** | In Live Mode, block `/admin` in Team Portal (or require staff-role JWT verified by backend). Member 8 owns staff consoles. |
| 8 | **Duplicate voting / Ghost voting bypass** | `src/context/GameContext.tsx` (`castZoneVote` overwrites local map without server lock) | **MEDIUM** | Server enforces one vote per active team per round, rejects Ghosts (`403`), and rejects after deadline (`409`); UI locks on server receipt. |
| 9 | **External CDN network dependency** | `index.html` (`fonts.googleapis.com`, `fonts.gstatic.com`) | **HIGH (Offline LAN)** | Bundle `Bangers`, `Fredoka`, `Nunito`, `JetBrains Mono` locally (e.g., `@fontsource` or `public/fonts/`) so the portal works 100% offline. |
| 10 | **Session expiration & refresh recovery** | `src/services/apiClient.ts` | **MEDIUM** | On boot, call `GET /api/v1/auth/me` with stored JWT; on `401`, clear token and redirect to `/login`; on WS reconnect, refetch full zone/team state. |
| 11 | **Console log hygiene** | Inspected `src/` | **LOW** | No sensitive role/token `console.log` statements found in `src/`; maintain ESLint rule against `console.log` in production builds. |

---

## 2. Live Competition Integrity & Anti-Cheat Support (Member 7 Scope)

### Recommended Frontend Capabilities
- **Optional Full-Screen Competition Mode:** Prompt teams to enter browser Fullscreen (`requestFullscreen`) during active phases, with a clear non-blocking HUD indicator if exited.
- **Visibility & Fullscreen Exit Telemetry (Moderator-Reviewed):**
  - Listen to `document.visibilitychange`, `window.blur`, and `fullscreenchange`.
  - **Important:** Do **not** auto-penalize or auto-flag as cheating! Participants legitimately switch windows to **VS Code** and their **terminal (`ship` CLI)** to code and run tests.
  - Only log brief advisory events (e.g., `fullscreen_exited`, `tab_hidden` duration) to the backend for **moderator review** if excessive or combined with suspicious activity.
- **Automatic Reconnect & State Restoration:**
  - Exponential backoff + jitter on WebSocket disconnect (`1s` -> `15s` cap).
  - On reconnect or page refresh, immediately re-sync clock offset, current round, phase, deadline, and Ghost status from the server (still **never** fetching or caching secret role in `localStorage`).

### Explicit Boundary Note
- A browser frontend **cannot** prevent OS-level shortcuts (`Alt+Tab`, `Win+Tab`), multiple monitors, or external applications.
- OS-level lockdown, kiosk policies, and LAN/internet firewall rules belong to **Member 4** and must be coordinated separately.
