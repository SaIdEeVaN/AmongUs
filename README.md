# Among Us Live Event: Code Sabotage

A working prototype of the **Among Us Live Event** from the Implementation Playbook (Dec 7, 2026):
five zones, 60 to 70 teams, one LAN game server. Teams fix bugs in a small shop backend
("Orbit Mart") while hidden **Impostor** teams drop sabotage patches into the **Crewmates'** code.
Every 30-minute round ends in a clue, a discussion and a vote.

**Live showcase (a free hosted instance that plays a whole event of 70 simulated teams on a loop, in real time: a round is 30 minutes; you can register a team and write code in the browser, but uploads are off there):**
https://amongus-live-demo.onrender.com
(sign in as team `T05` with PIN `1005`; open `/projector` on a second screen. The first request after
15 idle minutes takes about a minute to wake the instance.)
The same interface is also served from Vercel at https://amongus-titanium.vercel.app: static files there, with `/api`
proxied to a second showcase server on Railway (see [Hosting the interface on Vercel](#hosting-the-interface-on-vercel-optional)).

**Design:** the Claude Design canvas for the interface is
https://claude.ai/artifact/LinWYHrTzKRRjrWF6ZAgNP (private to the owner).
**Diagrams:** the LAN architecture, the life of one sabotage and the vote-to-ejection flow are on a FigJam board,
https://www.figma.com/board/dvonhhE25SWtDH8ZbhQmqW (private to the owner; the same architecture is drawn below).

> Everything below runs on one machine with Python. Node is only needed to *change* the UI;
> the built UI is committed in `portal/dist`.

## Code in the browser

A team opens **Mission**, presses *Start coding* and gets its own copy of Orbit Mart: five files in a Python editor, the visible tests with
the reason each one fails (click one to jump to the line), **Run code** and **Submit fix**. Nothing has to be installed.

* **Run code** runs the visible tests in the team's own browser: real `pytest` on Pyodide (CPython for WebAssembly), served by the game
  server itself, so it works on a venue LAN with no internet. The server never runs a team's code for this.
* **Sabotage** from the Impostors lands in the team's files on the server with `git apply --3way`, exactly as `ship watch` does on a laptop.
  The page shows the red and green diff and marks the patched line. The Revert Token, the Reactor check, scoring and the vote work as before.
* **Submit fix** (and the automatic upload at the 22:00 hard stop) goes to the same scorer as a laptop team's upload: the hidden tests in the
  Docker sandbox. Laptop teams with the `ship` client keep working exactly as before; a team picks per round.

```bash
python -m amongus rehearse --teams 12     # a REAL event with no bots: teams T01..T12 (PIN 1001..), roles sealed, round 1 running
AMONGUS_RUNNER=docker python -m amongus serve   # the event itself
```

**Java, C++ and C.** Before starting, a team picks **Python**, **Java**, **C++** or **C**. Each gets the same Orbit Mart, ported
module for module, with the same visible and hidden tests, the same bugs and the same sabotage patches, so every language is scored
against identical tests and the scoreboard does not care which one a team used. A team can switch language until its first save in a
round. Java, C++ and C **Run code** runs on the game server, in the Docker sandbox (no network, 2 CPUs, 3 s a test; 640 MB for
Java and C, 1 GB for C++ because g++ needs it), because a browser cannot compile them. A C++ or C team edits a header and a source
file per module (`orbitmart/billing.hpp` and `billing.cpp`, or `billing.h` and `billing.c`); every bug and patch is in the source
file. C has no exceptions, so a C function that refuses its input calls `orbit_fail("why")` and returns a value its header names, and
the tests check that. Free-form Python *wildcard* sabotage cannot reach a Java, C++ or C workspace, so those teams are left out of
that wildcard's crew. The laptop `ship` client stays Python only.

`docs/RUNBOOK.md` section 6b has the details; `docs/DECISIONS.md` 31 to 37 say why it is built this way.

## See it in 60 seconds

```bash
git clone https://github.com/SaIdEeVaN/AmongUs && cd AmongUs
python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"

python -m amongus demo --lite --teams 70 --scale 20 --loop   # light, bots call the game directly, 20x speed so a round takes 90 s
python -m amongus demo --teams 24 --scale 30                 # the REAL pipeline (git patches + pytest sandbox), 30x speed
python -m amongus demo --lite --teams 70 --loop              # no --scale means real time: 30 minutes a round, as on the day
```

| Open | Who it is for |
| --- | --- |
| http://localhost:8000/ | The landing page. Teams sign in at `/login` as `T05` / PIN `1005` (any `T01`..`T70`, PIN `1001`..`1070`), or register a new team at `/register` |
| http://localhost:8000/projector | The one global screen: timer, who is still in, Reactor alarm, finale |
| http://localhost:8000/mod | Zone moderators: `mod1`..`mod8` (one per zone, five by default), password `demo` |
| http://localhost:8000/admin | Admin, MC and judges: `admin`, `mc`, `judge1`, `judge2`, password `demo` |

The first command is light enough for a laptop or a free cloud instance (measured: 60 teams, 3% CPU,
56 MB). The second runs every team through the real flow: the `ship` client fetches a release, applies
signed patches with `git apply --3way`, runs the visible tests, uploads at the buzzer, and the sandbox runs
the hidden tests three times and scores the median.

## Sizing for 60 to 70 teams

Nothing is fixed at 60. The admin console's **Teams and roles** card sets the split, and every field has a recommended value
for the team count (blank means "use the recommendation"):

| Setting | Default | Range | Notes |
| --- | --- | --- | --- |
| Zones | 5 from 40 teams up (12 to 14 teams each for 60 to 70) | 1 to 8 | Zone N is run by moderator account `modN`; all eight accounts exist |
| Impostors a zone | 3 (4 from 16 teams a zone) | 1 to 6 | The playbook's 3 for a 12-team zone, its 4 as the fallback for strong fields |
| Detectives a zone | 1, from the advanced tier | 0 to 3 | Spills into lower tiers, with a warning, if a zone has too few advanced teams |

* **Preview the split** shows the zone sizes, role counts, moderators needed and any warnings, and writes nothing.
* **Walk-ins.** A team added after the roles are sealed (and before round 1) joins the smallest zone as Crew. Nobody else moves, so the printed role list stays right.
* **No-shows.** *remove* drops a team before round 1 and closes the Impostor ally ring around the gap. If it held a special role the console says that zone is a seat short.
* **Throughput.** The sandbox runs one scoring thread per core but one (2 to 8; `AMONGUS_WORKERS` overrides). One submission, three runs plus lint, takes about 2 s on a 4-core laptop, so 70 uploads at the hard stop clear in well under a minute with the local runner.
* **Interface.** The reveal wall switches to one row per team above seven teams a zone, so 14 (or 20) a zone fits the stage; the replay tightens its cards when a zone drops many patches. After each server nudge every portal waits a random 120 to 620 ms before refetching, so 70 laptops do not hit the server in the same instant.
* **Measured** (one 4-core sandbox, everything on one machine). A whole 70-team event through the real pipeline at 12x speed (`python -m amongus demo --teams 70 --scale 12`: 1,396 patches applied with `git apply --3way` on 70 working copies, 1,017 `ship test` sessions, 350 hidden-suite scorings) finished with zero errors, and each round's 70 simultaneous uploads were scored within about 30 s of the hard stop. With 77 browser-like interfaces refetching constantly on a 70-team server at 60x speed, `/api/state` answered in 4 ms at the median and 17 ms at p95 (it was 168 ms and 362 ms before the refetch jitter).
* **170-player regression check.** CI starts a fresh 85-team lite event and signs in both members of each team.
  It requires all 170 player sockets, six staff consoles and one projector to be open together. One player per team
  edits files. The check fails on request errors, failed sign-ins or endpoint p95 above 2.5 seconds.
  See the [session checklist](CLAUDE.md#session-checklist) to repeat it locally. The Docker CI job also proves the compiler queue with 85 distinct builds. Rehearse the venue LAN separately.
* **150 people.** `python -m sim.portal_load --teams 70 --per-team 2 --projectors 3 --ramp 30 --seconds 120` opens both
  members' portals for 70 teams plus three projectors and the staff consoles (149 screens). With a state change every second
  it passed with p95 15 to 40 ms and no errors on one 4-core machine. It slows (no errors, p95 about 2 to 3 s) from about
  280 open screens; nudges are spaced 1.5 s apart (`AMONGUS_NUDGE_GAP`) and read models are shared for 1 s, so 566
  screens answer at p95 2.8 s where they took 10 s before.
* **Java, C++ and C Run code.** The browser shows your team's queue status while the server runs the visible tests.
  The server shares builds for identical saved sources and starts distinct jobs in arrival order. Admin shows active slots,
  pending builds and reused results. Use `AMONGUS_COMPILE_WORKERS` to tune compilation capacity on the event machine.
  The [event runbook](docs/RUNBOOK.md) explains how to measure it with Docker.
* **Load check.** `python -m sim.portal_load --url http://SERVER:8000 --teams 70 --seconds 120` opens 70 team portals, the projector and the staff consoles the way browsers do (WebSocket, refetch on nudge, 4 s polling) and prints latency percentiles; it exits non-zero over budget. `python -m sim.bots --teams 70` runs the real git, `ship` and sandbox pipeline.

## Look and feel

The interface is a spaceship at night: dark glass panels with thin cyan borders and corner studs, red calls to action, cyan
outlines, italic comic titles, a perspective ship interior behind every screen (a window onto a planet, neon strips, holo
screens, consoles) and a full-body crew character in twelve suit colours (T01 red, T02 blue, and so on, so neighbours always
differ). It follows a screen recording of a themed event site that the organizer supplied, and every screen runs on the real game.

| Screen | Route | What is real behind it |
| --- | --- | --- |
| 01 Landing | `/` | Live server status; a sleeping free host shows a "waking up" notice |
| 02 Registration | `/register` | `POST /api/register`: the playbook's page (team name, two members, contact, skill tier). Shows the PIN once |
| 03 Team login | `/login` | Team code and PIN |
| 04 Lobby | `/lobby` | The zone roster with `ship doctor` readiness, moderator desk, a countdown to the scheduled start |
| 05, 06 Role reveal | `/role` | Hold to decrypt, a "SHHH" interstitial, then the role splash. Every reveal is audited; it hides itself after 12 idle seconds |
| 07 Mission console | `/mission` | The round brief, a code editor over the team's files on the server, the visible tests run in the browser, Run code and Submit fix, the incoming-patch card, the drop timeline, tools (scan, hint, revert, buzzer, dispute); a laptop team sees its `ship` status instead |
| 08 Sabotage panel | `/role` (Impostors, after the reveal) | The sabotage menu, heat, wildcard, smear tip, back channel |
| 09 Clue reveal | `/clues` | The moderator-approved clue, published tips, the zone's clue log |
| 10 Voting | `/voting` | The ballot: a card per team, Skip, evidence, the turnout count. The rule is this repository's (a third of the valid votes), not a majority |
| 11 Round result | `/result` | The tally and, if someone is ejected, their role |
| 12 Leaderboard and podium | `/leaderboard` | Who is still in during the game; totals, roles and the fixes / sabotage / votes split once the finale reaches the results |
| 13 Admin dashboard | `/admin` | Also `/mod` (moderators) and `/projector` (the one global screen) |

* **Screen tour.** Only a showcase server (it says so in `/api/health`) offers a pill that opens a tour of screens 01 to 12 on sample data, as
  a Crewmate, an Impostor or a Detective. It never calls the server. A real event does not show it, and no screen says "demo".
* **Sound** is synthesized in the browser (`portal/src/audio.js`), muted until someone unmutes it, and remembered per device.
* **Tokens and classes** live in `portal/src/index.css`; the artwork is `portal/src/art.jsx` (scenes) and `portal/src/crew.jsx` (the
  crew). Fonts (Fredoka, Nunito, Bangers, JetBrains Mono) are bundled, so it works offline on the LAN. `/lab` shows every scene and
  every suit colour.
* **Artwork.** The scene backdrops (`portal/public/art/*.webp`, about 100 KB each, served by the game server so a venue LAN needs no
  internet) are 3D-style images generated with Figma AI from text descriptions written for this project (models
  `gemini-3.1-flash-image` and `gpt-image-2.5-flare`). Nothing from the supplied recording or any site was used as an input or an
  asset. The vector scenes in `portal/src/art.jsx` stay as the fallback if an image fails to load, and `portal/src/crew.jsx` draws
  the small team avatars in SVG. The characters are a fan-style mascot for an unofficial event, in the genre's style; the generated
  pictures may resemble the game publisher's characters. The playbook says to use original crew icons and sounds, so if the event
  is commercial, sponsored or public, read the publisher's fan-content policy first, or replace the images and `<CrewFull>`. The
  footer says the event is unofficial and not affiliated with the publisher. To change a scene, regenerate it and overwrite the file
  of the same name in `portal/public/art/`.

## How a round works

| Time | What happens |
| --- | --- |
| 00:00 | Clock starts; releases unlock. Impostors queue sabotage from a priced menu (budget 2, cooldown 6 min) |
| 04:00 09:00 14:00 | Drop windows: queued patches reach every Crewmate laptop in the zone |
| 20:00 | Clue draft appears for the moderator (approve or reroll) |
| 22:00 | Hard stop: `ship watch` auto-uploads, the sandbox scores, the clue shows on every team screen |
| 25:00 | Discussion |
| 27:30 to 29:00 | Vote (Skip allowed; module and drop-window dropdowns earn an evidence bonus) |
| 29:00 | Tally: most votes wins if it holds at least a third of valid votes; a tie means nobody goes |

A team laptop needs one file, `ship/ship.py` (standard library only):

```bash
python ship.py login --server http://192.168.1.10:8000 --team T07 --pin 1234
python ship.py doctor     # python, git, pytest, clock drift under 1 s, offline, no AI extensions
python ship.py start      # fetch the release, commit it unchanged
python ship.py watch      # apply signed patches, upload at 22:00 (leave it running)
python ship.py test       # the visible tests: a hint, not the score
```

## What is in the box

| Path | What it is |
| --- | --- |
| `server/amongus/` | FastAPI + SQLite (WAL) game server. `config.py` holds every number from the playbook; `rules/` holds the pure, unit-tested rules (vote tally, prizes, clue engine, scoring, role assignment, wildcard vetting); `engine.py`, `actions.py`, `views.py` are the state machine, the things people do and the read models |
| `ship/ship.py` | The team-laptop CLI: login, doctor, start, watch, test, submit, revert, hint, reactor |
| `challenge/` | The Orbit Mart reference app, the bug and sabotage catalogue (as text mutations), and the pack builder and verifier |
| `pack/` | **Sample** content pack: 5 releases, 34 organic bugs, 40 sabotage patches, 20 red herrings, hidden tests |
| `portal/` | React + Vite + Tailwind UI (team, projector, moderator, admin). Built output is committed. `portal/public/runtime/` is the vendored in-browser Python (see its README) |
| `sim/` | `bots.py` (real HTTP, real git, real sandbox) and `lite.py` (in-process, no code runs) |
| `deploy/` | `Dockerfile` (hosted demo), `sandbox.Dockerfile` (scoring sandbox image) |
| `docs/` | `RUNBOOK.md` (event day), `DECISIONS.md` (how the playbook gaps were closed, what is assumed) |
| `src/`, `public/`, `index.html`, `package.json`, `vite.config.ts` | **Prototype, not the product.** A teammate's React + Vite frontend on mock data (branch `shyam`); see [The TypeScript prototype](#the-typescript-prototype-branch-shyam) |
| `server/src/`, `server/prisma/` | The prototype's Express + Prisma API (PostgreSQL). Nothing calls it |
| `event-draft.pdf`, `design-reference.png` | The prototype's inputs: an early draft of the rules (superseded) and a design reference |

```
 team laptops x70            moderators (one per zone), admin, MC, judges, projector
 ship CLI + VS Code          browsers (React, served by the game server)
        |  HTTP + WebSocket nudges  |
        v                           v
   +-----------------------------------------------+
   |  game server: FastAPI + SQLite (WAL), one tick |
   |  loop owns every phase change                  |
   +-----------+-----------------------+-----------+
               | submissions           | patches
               v                       v
        sandbox (Docker, no       patch catalogue (signed,
        network, 256 MB, 128      SHA-256 allowlist, reverts,
        pids), hidden tests       hidden detector per patch)
               ... SQLite backup every 60 s to a standby copy
```

## The TypeScript prototype (branch `shyam`)

A teammate built a second, separate version of the event site in TypeScript. It is kept here with its history (the `shyam` branch stays),
but it is a prototype, not the product: the Python server and `portal/` are what an event runs.

* **What it is.** A React 19 + Vite + Tailwind frontend at the repository root (`src/`, `public/`, `index.html`, `package.json`): 13 screens
  on mock data kept in the browser, with no calls to the game server. And an Express + Prisma + Socket.io API for PostgreSQL in
  `server/src` and `server/prisma`, which nothing calls yet.
* **Build it.** `npm ci && npm run build` at the root. The API needs `cd server && npm ci && npx prisma generate && npm run build`, then
  PostgreSQL, `npm run prisma:deploy` to create the tables and `npm start` (see `server/.env.example`). Nothing in it creates a staff
  account yet.
* **Why it is parked.** Its fonts and code editor come from public CDNs and the event is offline; its vote rule is the early draft's
  majority (ours is a third); its login accepts demo codes written into the client; its API, though its default secrets and open
  registration are now closed, has had no load test and no real event; and its images carry no "unofficial"
  footer. Nothing serves, builds or deploys it: CI skips it and the Docker images leave it out (`.dockerignore`).
* `event-draft.pdf` is an early draft of the rules and `design-reference.png` a design reference. `docs/DECISIONS.md` (38) and
  `server/amongus/config.py` replace the draft.
* To use a piece of it, port that piece into `portal/` or `server/amongus/` and test it there.

## Hosting the interface on Vercel (optional)

The game server is one stateful process (a SQLite file, a tick loop that owns every phase change, in-process bots in
the demo, WebSockets). Vercel's functions are stateless and scale to zero, so the server itself stays on a LAN laptop
or a container host. What Vercel can serve is the **interface**: `portal/` builds to static files,
`portal/vercel.json` rewrites `/api/*` to a running game server, and the build variable `VITE_WS_ORIGIN` points the
live-update socket straight at it.

1. Create a Vercel project from this repository with **Root Directory** `portal` (framework: Vite).
2. Set the rewrite destination in `portal/vercel.json` to your game server.
3. Set the environment variable `VITE_WS_ORIGIN` to `wss://` plus the **same** host. If the two differ, live updates come from one server
   and data from another.

At a real event none of this applies: the game server hands out the same interface on the LAN, with no internet.

## Cloud deployment (authoritative Python backend)

The event server can run on a cloud Linux VM with a persistent block volume and a TLS reverse proxy. It remains a **single application process**: do not enable multiple workers or replicas while the event uses SQLite, the in-process clock and scoring queues. The production service unit, environment template, readiness probe and recovery guidance are in [`deploy/cloud/README.md`](deploy/cloud/README.md). Cloud mode fails closed unless public request protection, Docker-isolated scoring, and an independent backup target are configured.

## Running a real event

1. Build your **own** content pack in a private repository or folder (see the warning below) and point
   `AMONGUS_PACK` at it. The [runbook](docs/RUNBOOK.md) (section 2a) has the steps, one build per language; `python -m challenge.verify --pack DIR`
   proves every patch applies to a clean release and to randomly edited copies.
2. Build the sandbox image once: `docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .`
   (or `docker save` it on a machine with internet and `docker load` it on the organizer laptop). The standby needs it too.
3. Teams register at `/register` (open it in `/admin`, *Registration and schedule*, and close it at T-7), or load
   `python -m amongus seed --csv teams.csv` (which also assigns the roles), or paste teams in `/admin`. Then **Assign zones and roles** once. Contact details are
   admin-only (`registrations.csv`). Print the team cards and paper ballots from `/admin`. Optionally set the *scheduled start* there:
   the lobby counts down to it (a hint; the admin still starts the clock).
4. Run `AMONGUS_RUNNER=docker python -m amongus serve` on the server laptop. Set `AMONGUS_STANDBY_DIR` for
   portable backups and rehearse the recovery steps in the [runbook](docs/RUNBOOK.md).
5. Follow `docs/RUNBOOK.md`.

Environment variables: `AMONGUS_DATA`, `AMONGUS_PACK`, `AMONGUS_UI` (the built portal), `AMONGUS_SANDBOX_IMAGE`,
`AMONGUS_SESSION_HOURS` (how long a sign-in lasts, default 12), `AMONGUS_WORKERS` and `AMONGUS_COMPILE_WORKERS` (see *Sizing*), `AMONGUS_RUNNER` (`auto`, `docker`, `local`),
`AMONGUS_RUNS` (runs per submission, default 3), `AMONGUS_STANDBY_DIR`, `AMONGUS_STAFF_PASSWORD`,
`AMONGUS_UPLOADS`, `AMONGUS_LITE` and `AMONGUS_DEMO` (`1` for a showcase, never an event), `AMONGUS_WORKSPACE` (`0` switches the browser workspace off),
`AMONGUS_REGISTRATION_CODE` (registration by invitation: the form asks for it), `AMONGUS_PUBLIC` (`1` on a public address: no uploads
unless the runner is Docker or you set `AMONGUS_UPLOADS=1` knowingly), `AMONGUS_VIEW_CACHE` (seconds a read model is shared, default 1, 0 is off),
`AMONGUS_NUDGE_GAP` (seconds between live-update nudges, default 1.5), and the abuse limits under *Security and secrets*.

## Tests

```bash
python -m pytest               # 350+ server, rules, sandbox and end-to-end tests
(cd portal && BASE_URL=http://127.0.0.1:8000 node e2e/smoke.mjs)   # a browser against a running showcase: register, sign in, every screen, the tour, a phone width (CI runs it)
(cd portal && node e2e/runner.mjs)  # the in-browser pytest agrees with the scorer's red tests in all five rounds, and fixed code is green
(cd portal && BASE_URL=http://127.0.0.1:8210 ROSTER=../data/rehearsal.json node e2e/mission.mjs)  # a real rehearsal event: edit, run, sabotage, submit, scored
python -m challenge.build      # rebuilds the pack and proves every mutation against the test pools
python -m challenge.verify     # every patch applies, flips its detector and reverts, on 50 edited copies
```

What the suites prove: each playbook rule once (vote floor, prize bands, heat tiers, budget and cooldown,
ghosts, Reactor, vent, herring); a whole round through the HTTP API with a fake clock; a real server, the
real `ship` client and the real sandbox for a full team workflow; the Docker sandbox against a hostile
submission; a full lite event through the finale.

## Security and secrets

* **This repository is public.** The content in `pack/` is **sample material**: its hidden tests and
  sabotage patches are readable by anyone, including participants. Generate your own pack and keep it
  private. PINs, role lists, the signing key and databases live under `data/` and are git-ignored.
* The scoring sandbox copies **only** the five allowlisted source files out of a submission and overlays
  pristine tests, so a team-supplied `conftest.py` or `pytest.ini` never runs. With Docker it has no
  network, 256 MB, one CPU, 128 pids, a read-only filesystem and runs as the server's own user.
* The local runner (development and the full bot demo) is **not** a security boundary: whoever can submit code can run Python on that
  machine. The hosted showcase runs no submitted code at all and refuses client uploads and wildcard patches, and a public host with the local
  runner takes no uploads unless `AMONGUS_UPLOADS=1`. In the browser workspace the visible tests run in the team's own browser; the
  server only stores files and applies patches (git, no code), and the hidden tests run in the sandbox. Use Docker for an event.
* **Abuse limits** (`server/amongus/guard.py`). Each signed-in screen gets 20 requests a second (bursts of 60), requests
  without a session get the same per address, and one address gets 250 a second in all, so a room behind one NAT address
  still fits. An address that fails 30 sign-ins in a minute (or sends tokens the server never issued) waits a minute, while
  its screens that already work carry on. At most 250 live sockets per address. Measured on 149 screens: one laptop
  flooding the server took everyone's p95 from 20 ms to 2.1 s before, 0.3 s after; 300 PIN guesses spread over all 70
  teams all went through before, 30 after. The server machine itself (loopback) is exempt. Behind Render, Vercel or
  Cloudflare set `AMONGUS_TRUST_PROXY` to the number of proxies (the Dockerfile sets 1); never on a LAN, where any laptop
  could claim any address. Tune with `AMONGUS_RATE`, `AMONGUS_BURST`, `AMONGUS_IP_RATE`, `AMONGUS_IP_BURST`,
  `AMONGUS_AUTH_FAILS`, `AMONGUS_WS_PER_IP`, `AMONGUS_MAX_CONNECTIONS` (1000); `AMONGUS_GUARD=0` turns it off.
* Code that shares the test process can in principle tamper with its own results. Submissions that add
  imports of `os`, `atexit`, `subprocess`, `exec`, `eval` and the like are flagged to the judges, who should
  review flagged and top-five submissions before prizes are paid.

## Not built (the playbook's own "cut first" list)

Encrypted pre-staging of the next release (releases unlock at the start of each round instead)
and per-zone leaderboards beyond the top five on the projector. See `docs/DECISIONS.md`
for every interpretation made and the questions that still need an organizer's answer.

*Note: Root `npm run dev` / `npm run build` target `portal/`; use `npm run prototype:dev` / `npm run prototype:build` for the parked root TypeScript prototype.*
