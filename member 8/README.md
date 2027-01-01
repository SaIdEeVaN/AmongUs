# AMONG US - CODE. CONFUSE. DETECT — Live Event Control Frontend

An independent, spaceship command-centre frontend built with React, Vite, Tailwind CSS, Framer Motion, React Router, Lucide React, and a Web Audio API sound system.

> **Important:** This project is frontend-only and uses temporary simulated login and mock data services. It does **not** perform real authentication, authorization, or backend persistence. Do not treat simulated access guards as real security.

## Included Modules

1. **Staff Entry & Simulated Logins** (`/control`, `/control/moderator/login`, `/control/admin/login`)
2. **Global Projector** (`/control/projector`) — full-screen public HUD with Overall / Five-Zone leaderboards, synchronized round timer, Reactor Meltdown alerts, Chaos Card panel, and strict role-privacy sanitization.
3. **Finale Screens**
   - Reveal Wall (`/control/finale/reveal`) — authorized one-by-one 3D card-flip role reveals
   - Sabotage Replay (`/control/finale/replay`) — zone-filtered chronological timeline with playback controls & author redaction toggle
   - Final Results (`/control/finale/results`) — podium, top five, and zone winners gated behind judges' verification
4. **Zone Moderator Console** (`/control/moderator/*`) — zone-scoped dashboard with Overview, Clue Approval, Wildcard Review (diff viewer), Conflict Management, Whisper Screening, Read-Only Back Channel Reader, Meeting & Voting (20s/team clock), Ejection Confirmation, Buzzer Huddle (60s clock), and Team Support (free-hint grant & validated dispute form).
5. **Admin Console** (`/control/admin/*`) — separate command bridge supporting configurable staff profiles (Head Game Master, MC / Stage Host, Chief Judge) with Dashboard, Round Control (including Panic-Freeze confirmation), Roster & Roles, Scores & Winners (mandatory reason + verification gate), Disputes & Sanctions, System Health (explicit sample values), and CSV Exports (Scores, Votes, Audit Log).
6. **Printables & Fallbacks**
   - Paper Ballots (`/control/print/ballots`)
   - Moderator Round Script (`/control/print/scripts`)
   - Award Certificates (`/control/print/certificates`)
   - Lean-Stack Countdown (`/control/countdown`)

## Getting Started

```bash
npm install
npm run dev
```

Open `http://localhost:5173/control`.

## Production Build

```bash
npm run build
npm run preview
```

## Browser Tests (Playwright)

```bash
npx playwright install chromium
npm run test:e2e
```
