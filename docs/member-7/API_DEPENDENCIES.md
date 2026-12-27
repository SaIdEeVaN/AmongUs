# Member 7 — Backend Dependency Mapping (`API_DEPENDENCIES.md`)

> **Notice:** All endpoints, payloads, and WebSocket event names marked **[PROPOSED / PENDING CONFIRMATION]** are not finalized contracts. Existing `src/services/apiClient.ts` paths (`/api/v1/*`) and `server/src/routes/*` are noted where present.

---

## 1. Existing Scaffolded Endpoints (Observed in `src/services/apiClient.ts` & `server/src/routes/`)

- `GET /api/v1/health` — Confirmed in `server/src/routes/health.routes.ts`
- `POST /api/v1/auth/register` — Confirmed in `server/src/routes/auth.routes.ts` (currently expects `preferredZone`, needs alignment with Skill Tier)
- `POST /api/v1/auth/login` — Confirmed in `server/src/routes/auth.routes.ts` (currently `teamCode` + `accessCode`, needs alignment with Team Code + PIN)
- `POST /api/v1/auth/staff/login` — Confirmed in `server/src/routes/auth.routes.ts`
- `GET /api/v1/auth/me` — Confirmed in `server/src/routes/auth.routes.ts`
- `GET /api/v1/events/active` — Confirmed in `server/src/routes/event.routes.ts`
- `GET /api/v1/zones/:zoneCode` — Confirmed in `server/src/routes/zone.routes.ts`
- `GET /api/v1/admin/overview` — Confirmed in `server/src/routes/admin.routes.ts`

---

## 2. Member 7 Integration Matrix

### Member 1 — Registration, Authentication, Roles, Sessions & Crewmate Tools

| Feature Name | Request Data | Expected Response Data | Real-Time Events | Loading / Error States | Auth & Security | Status |
| --- | --- | --- | --- | --- | --- | --- |
| **Registration Window & Rules** | `GET /api/v1/events/active` **[EXISTING]** | `{ registrationOpen, closesAt, rules, scoringWeights, tieBreakRules, prizePool }` **[PROPOSED]** | `event:config_updated` **[PROPOSED]** | Skeleton loader; fallback "Registration Closed" banner 7 days pre-event | Public | Partially scaffolded |
| **Team Registration (with Skill Tier)** | `{ teamName, participant1, participant2, contactPhone, skillTier: 'Beginner'|'Intermediate'|'Advanced' }` **[PROPOSED]** | `{ teamCode, pin, assignedZone: null (or pending), status }` **[PROPOSED]** | None | Submit spinner; field-level Zod errors (`400`/`409`) | Public (when open) | Pending update (currently `preferredZone`) |
| **Team Code + PIN Sign-In** | `{ teamCode, pin }` **[PROPOSED]** | `{ token, teamId, teamCode, teamName, zoneCode, status }` (**NO role field**) | None | Auth spinner; `401` / `429` rate-limit countdown | Public -> issues JWT | Pending alignment |
| **Session Restore (`/auth/me`)** | Bearer JWT | `{ teamId, teamCode, teamName, zoneCode, isGhost, round, phase }` (**NO role field**) | None | App boot loader; `401` clears token & redirects to `/login` | Team JWT | Scaffolded in `apiClient.ts` |
| **Hold-to-Reveal Secret Role & Ally** | `POST /api/v1/team/role-peek` **[PROPOSED]** | `{ role: 'crewmate'|'impostor', allyTeam?: { teamCode, teamName } }` | None | Hold spinner; auto-clear on release; never cached in storage | Team JWT (memory-only) | Missing |
| **Private Detective Q&A** | `POST /api/v1/crew/detective` `{ round, moduleId, questionId }` **[PROPOSED]** | `{ answer: 'YES'|'NO', remainingUses, history[] }` | None | Querying spinner; `403`/`429` if used or Impostor | Crewmate JWT | Missing |
| **Ship Scan (Module Health)** | `GET /api/v1/crew/ship-scan?round=N` **[PROPOSED]** | `{ modules: [{ name, healthPct, status }], usedThisRound }` | None | Chart skeleton; once-per-round lock state | Crewmate JWT | Missing |
| **Hint Token (5 pts)** | `POST /api/v1/crew/hint-token` `{ round, moduleId }` **[PROPOSED]** | `{ hintText, pointsDeducted: 5, remainingBalance }` | None | Confirm modal + spinner; insufficient points error | Crewmate JWT | Missing |
| **Revert Token & CLI Guide** | `GET /api/v1/crew/revert-token` **[PROPOSED]** | `{ available, usedCount, cliCommand, instructions }` | None | Card loader; unavailable state | Crewmate JWT | Missing |

### Member 2 — WebSocket, Synchronized Clock, Phases, Alerts & Ghost State

| Feature Name | Request Data | Expected Response Data | Real-Time Events | Loading / Error States | Auth & Security | Status |
| --- | --- | --- | --- | --- | --- | --- |
| **Authenticated WebSocket** | JWT in `auth.token` handshake | Room join (`zone:<Z>`, `team:<id>`) | `connect`, `disconnect`, `connect_error` | Reconnecting banner + exponential backoff | JWT verified in `socket.ts` | Missing in `src/` (server `socket.ts` ready) |
| **Clock-Offset Sync** | `clock:ping` `{ clientSentAt }` **[PROPOSED]** | `clock:pong` `{ clientSentAt, serverTime }` **[PROPOSED]** | Periodic sync on connect & every 60s | Fallback to HTTP `Date` header if WS down | Authenticated WS | Missing |
| **Phase & Round State** | `GET /api/v1/zones/:zoneCode` | `{ round, phase, phaseEndsAt, serverTime, chaosCards[], reactorAlert }` **[PROPOSED]** | `phase:changed`, `round:changed` **[PROPOSED]** | Phase transition banner | Team JWT (zone-isolated) | Scaffolded |
| **Reactor Meltdown Alert** | None (server push) | `{ active, expiresAt, triggeredByZone }` **[PROPOSED]** | `alert:reactor_meltdown`, `alert:reactor_cleared` **[PROPOSED]** | 4:00 urgent countdown overlay | Zone-scoped WS | Missing |
| **Chaos Card Alerts** | None (server push) | `{ card: 'COMMS_DOWN'|'DRIVER_SWAP'|'RADIO_SILENCE'|'DOUBLE_TIME', endsAt }` **[PROPOSED]** | `alert:chaos_card` **[PROPOSED]** | Alert banner + UI restrictions | Zone-scoped WS | Missing |
| **Ghost State & 10-Word Whisper** | `POST /api/v1/ghost/whisper` `{ round, message }` **[PROPOSED]** | `{ accepted: true, wordCount }` | `ghost:status_changed` **[PROPOSED]** | Word-count validator (`<=10` words); once/round lock | Ejected Crewmate JWT | Missing |

### Member 3 — Sabotage, Ally Messaging, Special Abilities & Clue Engine

| Feature Name | Request Data | Expected Response Data | Real-Time Events | Loading / Error States | Auth & Security | Status |
| --- | --- | --- | --- | --- | --- | --- |
| **Sabotage Catalog & Budget** | `GET /api/v1/impostor/sabotage-state` **[PROPOSED]** | `{ catalog[], remainingBudget, heat, cooldownEndsAt, queued[], dropWindows }` **[PROPOSED]** | `sabotage:updated` **[PROPOSED]** | Panel loader; disabled during cooldown/hard-stop | Impostor JWT | Missing |
| **Queue Sabotage / Wildcard** | `POST /api/v1/impostor/sabotage` `{ missionId?, targetModule, dropWindow, customPatch? }` **[PROPOSED]** | `{ requestId, status, dropWindow, heatDelta }` | `sabotage:status_changed` **[PROPOSED]** | Submitting spinner; budget/heat/window validation error | Impostor JWT | Missing |
| **Special Abilities** | `POST /api/v1/impostor/ability` `{ type: 'REACTOR'|'VENT'|'RED_HERRING'|'CASCADE'|'LAST_STAND'|'SMEAR_TIP', payload }` **[PROPOSED]** | `{ ok, cooldownEndsAt, effectSummary }` | `ability:triggered` **[PROPOSED]** | Action confirmation; cooldown/eligibility error | Impostor JWT | Missing |
| **Ally Back Channel** | `POST /api/v1/impostor/back-channel` `{ round, text }` **[PROPOSED]** | `{ messages[], remainingMessages }` (max 3/round) | `impostor:back_channel_msg` **[PROPOSED]** | Sending state; 3-message cap enforced | Impostor JWT (ally-scoped) | Missing |
| **Clues, Whispers & Smear Tips** | `GET /api/v1/zones/:zoneCode/clues?round=N` **[PROPOSED]** | `{ clues[], ghostWhispers[], smearTips[], trimmedForFinale }` **[PROPOSED]** | `clue:revealed` **[PROPOSED]** | Scanner animation; empty state if trimmed | Zone-scoped JWT | Missing |

### Member 6 — Voting, Scores, Leaderboard & Prize Results

| Feature Name | Request Data | Expected Response Data | Real-Time Events | Loading / Error States | Auth & Security | Status |
| --- | --- | --- | --- | --- | --- | --- |
| **Submit Vote (with Evidence)** | `POST /api/v1/zones/:zoneCode/vote` `{ round, targetTeamId: string|'SKIP', evidenceModule?, evidenceWindow? }` **[PROPOSED]** | `{ receiptId, submittedAt, locked: true }` **[PROPOSED]** | `vote:tally_progress` (count only) **[PROPOSED]** | Lock spinner; Ghost `403`, deadline `409`, duplicate `409` | Active Team JWT | Missing |
| **Resolution / Elimination** | `GET /api/v1/zones/:zoneCode/elimination?round=N` **[PROPOSED]** | `{ ejectedTeam?, revealedRole?, reason, tallySummary, thresholdMet }` | `vote:resolved` **[PROPOSED]** | Airlock animation; tie / `<1/3` no-ejection state | Zone-scoped JWT | Missing |
| **Own Points & Leaderboard** | `GET /api/v1/scores/me`, `GET /api/v1/leaderboard` **[PROPOSED]** | `{ byRound[], byCategory{}, standings[] }` (**NO role field until finale**) | `scores:updated` **[PROPOSED]** | Table skeleton; role column hidden during active rounds | Team JWT | Missing |

### Member 8 — Shared Portal Shell & Live Client Reuse

- Member 8's Admin, Moderator, and Projector consoles will import Member 7's `PortalShell`, `HudPanel`, `TacticalButton`, `StatusBadge`, `useClockSync`, and authenticated WebSocket client hook (`useLiveSocket`), passing staff-scoped JWTs and subscribing to staff-only rooms (`admin:command`, `mod:zone:<Z>`, `projector:zone:<Z>`).
