# CLAUDE.md

Working notes for Claude Code (and any other coding agent) in this repository. Read it before you change anything. It is short on
purpose: `README.md` says what the project does, `docs/RUNBOOK.md` how to run an event, `docs/DECISIONS.md` why it is built this way.
This file says how to work on it without breaking it. If a command here drifts, `.github/workflows/ci.yml` is the reference.

## What this is

A LAN game server, a React portal, a one-file laptop client and a content pack for a live team-coding event in the style of Among Us.
60 to 70 teams of two fix bugs in a small shop app ("Orbit Mart", five modules) over five rounds of 30 minutes. Impostor teams queue
sabotage patches that land in the Crewmates' code, a clue is revealed, everyone discusses, then they vote a team out. A team codes on
its own laptop (the `ship` CLI) or in the browser (the Mission console: editor, Run code, Submit fix).

One round, in round-seconds: `0:00` start, `4:00` `9:00` `14:00` patch drop windows, `20:00` clue draft, **`22:00` hard stop**
(auto-upload, sandbox scoring, clue shown), `25:00` discussion, `27:30` to `29:00` vote, `29:00` tally. A leader needs **a third of the
valid votes**, not a majority; a tie ejects nobody. Every number lives in `server/amongus/config.py`.

## Rules that do not bend

- **This repository is public.** Never commit a PIN, role list, staff password, signing key, roster, database, contact detail or token.
  They live in `data/`, which is git-ignored (`secrets.json`, `*.sqlite*`, `roles_sealed*`, `team_cards*.html`, `.env*`). `pack/` is
  *sample* material whose hidden tests anyone can read; a real event points `AMONGUS_PACK` at a private pack. Keep personal details of
  organizers and participants out of code, docs, fixtures and commit messages.
- **No identifier of the coding assistant's own model (name, version or id) in any repo file**: code, comments, docs, PR text. Commit
  trailers follow what the harness asks for. The README's credit for the image models that made the art is provenance, and stays.
- **Finished work goes straight to `main` of `origin`, in small slices, after `git fetch`** (other sessions push there too). That is the
  owner's standing rule and this file records it, so a harness-assigned branch name such as `claude/...` is not a reason to push
  elsewhere; only an instruction from the user in the current session overrides it. Never force-push. No PR unless asked. Delete no
  branch you did not create (the other branches in `git branch -r` are kept on purpose).
- **Hidden tests never leave the scorer.** A browser gets only the visible tests, `conftest.py` and `pytest.ini` (`ws_kit`).
- **Roles are secret until the finale.** No team-facing read model, the lobby, the public board or the projector may carry a role, or
  anything that spells one out. `test_game_flow.py` and `test_lobby.py` pin this: extend them whenever you add a field to a view.
- **Nothing may need the internet at runtime.** The event runs on a venue LAN. Fonts, art and the Pyodide runtime are bundled and served
  by the game server. No CDN, remote font, remote image or analytics tag.
- **Stop only the processes you started** (note the pid or task id when you start one).

## Commands

Python commands run from the repository root with the venv active (`source .venv/bin/activate`; on Windows `.venv\Scripts\activate`).
Without it, call `.venv/bin/python`: the system Python has no fastapi. The `node e2e/...` scripts run from `portal/`.

```bash
make setup                  # venv, server deps, portal deps   (Windows: run the commands in the Makefile directly)
python -m pytest            # 350+ tests in about 5 minutes; the Docker tests skip without Docker. Do NOT add -q (see Gotchas)
make ui                     # rebuild portal/dist, then commit it (see Gotchas)
make pack && make verify    # regenerate and prove the sample pack; run after touching challenge/ (CI fails if the committed pack differs)
make pack-java              # python -m challenge.build_lang java: rebuild and prove pack/langs/java (needs a JDK, about 3 minutes)
make pack-cpp               # the same for pack/langs/cpp (needs g++, about 9 minutes)
make pack-c                 # the same for pack/langs/c (needs gcc, about 2 minutes)
make demo-fast              # 60 bot teams, 20x speed, nothing real runs: every screen in minutes (make demo-lite is real time)
python -m amongus rehearse --teams 12 --port 8210 --data /tmp/rehearsal   # a REAL event with no bots; writes rehearsal.json
python -m amongus serve     # a real event: AMONGUS_RUNNER=docker, docs/RUNBOOK.md has the rest
python -m amongus credentials             # print the staff passwords
python -m amongus seed --csv teams.csv    # import teams, then assign roles
python -m amongus export scores           # CSV on stdout: scores, totals, votes, audit, roles, registrations (contact details: never commit)
cd portal && npm run dev    # Vite on :5173; proxies /api and /ws to a game server on :8000
```

Browser checks need a running server and Chromium. Start servers from the repo root and stop only the pids you started. Where no
browser is preinstalled, run `npx playwright install chromium` once in `portal/`. Playwright is pinned to 1.63.0; only Chromium is tested.

```bash
# from the repo root
python -m amongus demo --lite --teams 40 --port 8100 --host 127.0.0.1 --data "$(mktemp -d)" &
AMONGUS_RUNS=1 AMONGUS_RUNNER=local python -m amongus rehearse --teams 12 --port 8210 --host 127.0.0.1 --data /tmp/rehearsal &

# from portal/
node e2e/runner.mjs                                 # in-browser pytest (Pyodide) agrees with the scorer in all five rounds; needs no server
BASE_URL=http://127.0.0.1:8100 node e2e/smoke.mjs   # register, sign in, every screen, the tour, a phone width (the lite demo above)
BASE_URL=http://127.0.0.1:8210 ROSTER=/tmp/rehearsal/rehearsal.json node e2e/mission.mjs   # edit, run, sabotage, submit, scored (the rehearsal above)
```

## Session checklist

For each addition, run this load check against an isolated demo. Use two terminals, wait for the demo to be ready and
stop it after the check. Keep real rosters and hosted services out of the test.

```bash
python -m amongus demo --lite --host 127.0.0.1 --teams 85 --scale 60 --port 8120 --data "$(mktemp -d)"
python -m sim.portal_load --url http://127.0.0.1:8120 --teams 85 --per-team 2 --require-live --seconds 30 --p95-budget 2500
```

- Require all 170 players plus six staff consoles and one projector to be connected together. Check failed logins,
  errors, reconnects, p95 by endpoint and the separate workspace refusal count. Loopback skips the address limits.
- Review the change for access control, private data and resource limits. Add regression tests for security fixes and
  repeat the load check after changes. Keep the release and security checks below.
- Before finishing, refresh the handoff below with results, gaps and concrete questions for the next improvements.
  Fetch, commit directly to `main`, push without force and check CI.

### Simultaneous compilation

After a compiler or workspace change, build the Docker image from `deploy/sandbox.Dockerfile` and run
`python -m pytest -s server/tests/test_sandbox.py -k compile_burst_for_170_players`. The Docker CI job runs this too.
Require a pass, since a skip means the compiler image is unavailable. The test uses 170 authenticated sessions in one
ASGI process, two compiler slots and the sample pack. Check the separate 170-player socket test for actual connections.
The lite demo blocks compilation. For an editing-only mix add `--run-every 0` to `sim.portal_load`.

## If you change... run...

Test files live in `server/tests/`; run one as `python -m pytest server/tests/<file>`.

| Area | Run |
| --- | --- |
| Rules, scoring, voting (`engine.py`, `actions.py`, `config.py`) | `test_rules.py`, `test_game_flow.py` |
| Workspace or patching (`workspace.py`, `patching.py`, `ship/ship.py`) | `test_workspace.py`, `test_e2e_ship.py`. The parity test makes both patchers agree on every pack patch |
| Lobby, registration, read models (`lobby.py`, `views.py`) | `test_lobby.py`, `test_game_flow.py` (the role-leak tests) |
| Limits, caching, static files (`guard.py`, `api.py`, `main.py`) | `test_guard.py`, `test_static.py`, then `sim.portal_load` |
| Sandbox (`sandbox.py`) | `test_sandbox.py` (the isolation tests need Docker; CI has a job for them) |
| `challenge/` or `pack/` | `make pack && make verify`, and commit the regenerated pack |
| `challenge/langs/`, `langs.py`, compiled-language paths in `sandbox.py` or `workspace.py` | `make pack-java` / `make pack-cpp` / `make pack-c` (commit `pack/langs/`), `test_languages.py`, `test_cpp.py`, `test_c.py`, and `test_sandbox.py` with Docker |
| Anything in `portal/src` | `make ui`, then `smoke.mjs`; the Mission console or workspace also `runner.mjs` and `mission.mjs` |
| `portal/src/mission/runner.py`, `results.js`, `portal/public/runtime/` | `node e2e/runner.mjs` |

Done means: the change has a test (a new guard or limit also gets a mutation check: remove the guard and the test must fail), `pytest`
exits 0, `portal/dist` is rebuilt if the portal changed, docs are updated if organizer-visible behaviour changed, the push is on
`main`, and CI is green. Say what you ran and what you did not.

## Layout

```
server/amongus/   the game server: FastAPI + SQLite, three runtime dependencies on purpose
  __main__.py     CLI: serve, rehearse, demo, seed, credentials, export, recover
  main.py         app factory; tick, backup and workspace loops; runner and public-host rules
  api.py          routes; ViewCache (shared read models); static files (gzip cache, .wasm type); SPA fallback
  guard.py        ASGI abuse limits per session, per address, per failed sign-in, per socket; loopback is exempt
  hub.py          WebSocket nudges: "version N is ready", never data
  engine.py       GameCore: state machine, round clock, rules; touch() bumps the state version
  actions.py      team, Impostor and staff actions, and the ship API (ship_pending, ship_submit, ship_doctor ...)
  views.py        read models (team, board, projector, moderator, admin): decides what each viewer may see
  lobby.py        registration (with an optional event code), lobby, ballot
  workspace.py    the browser workspace: files, versions, patch application, submit, the hard-stop upload
  preflight.py    the admin's check before round 1, with a scorer self-test; report.py is each team's report after the finale
  recovery.py     portable backups and `amongus recover`; rules/ holds the pure rules (votes, prizes, clues, scoring, roles, vetting)
  patching.py     `git apply --3way` on a throw-away repo; mirrors ship/ship.py:apply_patch
  sandbox.py      runners (Docker is the only security boundary; Local; lite), the scorer, and Java compile-and-run
  langs.py        other languages: test id translation, the Java judge command and limits
  clock.py config.py db.py pack.py demo.py game.py   (Game = GameCore + Actions + Views + Lobby + Workspace mixins)
server/tests/     conftest.py: World = 12 teams, a fake clock and a fake scorer; fixtures `world` and `bare`; world.at(seconds) moves the clock
portal/           React 19, Vite 7, Tailwind v4. src/*.jsx are the screens, src/mission/ the in-browser IDE (CodeMirror 6)
  dist/           the COMMITTED build: the game server serves it and the hosted image bakes it in
  public/art/     scene backdrops (webp); public/runtime/ the vendored Pyodide + pytest wheels (README, SHA256SUMS)
  e2e/            Playwright scripts (above)
ship/ship.py      the laptop client: ONE file, standard library only
challenge/        builds the pack: orbitmart/ (the clean app), catalogue/ (organic bugs, sabotage, herrings), pool/ (test pools)
  langs/java/     the Java port: orbitmart/*.java, testkit/ (Check, Judge), pool/, catalogue.py; build_lang.py builds it
  langs/cpp/      the C++ port: orbitmart/*.hpp + *.cpp, testkit/ (check.hpp, calendar.hpp, runner.cpp, judge.py), pool/, catalogue.py
  langs/c/        the C port: orbitmart/*.h + *.c, testkit/ (check.h, calendar.h, support.h, runner.c, judge.py: the same judge as C++)
pack/             the generated SAMPLE pack: releases, patches, visible and hidden tests, solutions, manifest.json; langs/java/ the Java pack
sim/              bots.py (real pipeline), lite.py (in-process bots), portal_load.py (browser-like load tool)
deploy/           Dockerfile (hosted lite showcase), sandbox.Dockerfile (the scoring sandbox image)
docs/             RUNBOOK.md (event day), DECISIONS.md (numbered; the latest is #38)
src/ public/      PARKED prototype (branch shyam): a teammate's React + Vite frontend on mock data, with index.html, package.json,
                  vite.config.ts and tsconfig*.json at the root. Not wired, not in CI, not in the images: do not fix or wire it unless asked
server/src/       PARKED prototype API (Express + Prisma + PostgreSQL, with server/prisma/ and server/package.json). Nothing calls it
event-draft.pdf   an early draft of the rules (majority vote). The spec is docs/DECISIONS.md and server/amongus/config.py
```

## Architecture you must not break

- **One process, one SQLite connection behind an RLock.** Handlers run in a thread pool; the async tick loop owns time. Every state
  change goes through a `Game` method that calls `touch()` (bumps `version`, marks dirty). The loop then *nudges* every socket, at least
  `AMONGUS_NUDGE_GAP` apart, and clients refetch. A socket never carries data, and a lost socket falls back to polling. A private change
  that must not wake 280 screens (a team saving a file) does not `touch()`.
- **Read models are cached.** `ViewCache` reuses a build while `game.version` is unchanged, for at most `AMONGUS_VIEW_CACHE` seconds, so a
  value that changes with the clock but not the version can be that stale: bump the version or accept it. `now` is always injected fresh.
- **Time is round-seconds** (`clock.py`, with a scale factor). Rule and API tests move it with `world.at(seconds)` and never sleep (only
  the tests that start a real server poll with short sleeps); no wall clock inside a rule.
- **The ship API is the single rulebook.** A laptop and the browser workspace are two clients of the same endpoints (decision #32):
  releases, patch drops, readiness, reactor, revert, submit. In a round a team has one client: opening the workspace moves that round's
  patches there and re-delivers what a laptop already took, so switching never escapes a sabotage. A laptop's `ship doctor` outranks a
  browser's readiness report.
- **A patch is applied with `git apply --3way` after the release is committed** (`patching.py`, as in `ship/ship.py`). Change one patcher
  and you change the other, then run the parity test. Submission zips are deterministic (fixed timestamps) so a repeat is recognised.
- **Scoring copies only the allowlisted source files** from a submission and overlays pristine tests. `LocalRunner` is *not* a security
  boundary; only Docker is. The lite scorer believes the zip's own `result.json` and runs nothing, so it never shares a server with open
  uploads (`main.py` forces them off). A public host (`AMONGUS_PUBLIC=1`) takes no uploads with a non-Docker runner unless `AMONGUS_UPLOADS=1`.
- **The browser workspace is not a second game.** Files live in `workspaces` and `workspace_files`, one row per file with a version; a
  stale save gets 409 and the current copy. Run code is real pytest 9 on Pyodide (CPython 3.14) in a Web Worker with a 25 s hard stop,
  entirely client-side. The server uploads a team's files itself at hard stop + 3 s, in its own loop so git never blocks the clock.
- **Dependencies stay tiny.** `ship/ship.py` is one stdlib-only file (teams copy it to a laptop) and the server needs only fastapi,
  uvicorn and websockets, because an organizer may install from an offline wheel folder. Anything new must be vendored or stdlib.

## Modes and environment

| Command | Teams | Code runs | Use |
| --- | --- | --- | --- |
| `serve` | real | the sandbox: set `AMONGUS_RUNNER=docker` | the event |
| `rehearse` | 12, no bots, roles sealed, round 1 live | the sandbox (`auto`) | dress rehearsal and the browser tests |
| `demo` | bots | real git and pytest, through the sandbox (`auto`) | the full pipeline on one machine |
| `demo --lite` | in-process bots | nothing | the hosted showcase and screen tours |

`AMONGUS_RUNNER=auto` (the default) uses Docker when it is there and **silently falls back to the local runner**, which is not a security
boundary, so a real event sets `docker` explicitly: then the server refuses to start without the image, and a failed `docker run` is a
scoring error, never a zero. `/api/health` reports the runner that is live.

All variables are `AMONGUS_*`: `DATA` `PACK` `UI` `RUNNER` (`auto` `docker` `local`) `RUNS` `WORKERS` `SANDBOX_IMAGE` `STANDBY_DIR`
`STAFF_PASSWORD` `LITE` `DEMO` `PUBLIC` `UPLOADS` `WORKSPACE` (`0` is off) `REGISTRATION_CODE` `VIEW_CACHE` `NUDGE_GAP` `GUARD` (`0` is
off) `RATE` `BURST` `IP_RATE` `IP_BURST` `AUTH_FAILS` `WS_PER_IP` `TRUST_PROXY` `MAX_CONNECTIONS` `COMPILE_WORKERS` `SESSION_HOURS`; the ship CLI reads `SHIP_HOME`.
`TRUST_PROXY=N` only behind N proxies that write `X-Forwarded-For`: on a LAN any laptop could claim any address. A demo server uses a
well-known staff password, so set `AMONGUS_STAFF_PASSWORD` on any demo you expose and never put real data on one.

## Gotchas

- **pytest `addopts` already holds `-q`.** A second `-q` hides the final "N passed" line. Run plain `pytest` or trust the exit code.
- CI runs the server tests on **Python 3.11 and 3.12** while a local venv may be newer, so use no newer syntax.
- **`portal/dist` is committed** because offline laptops and the hosted image serve it, and CI **fails** when it is stale. Run `make ui`
  and commit it with the change. Build without `VITE_PREVIEW`: it turns on the screen tour, which only a showcase server may offer
  (`health.demo` gates it at runtime).
- CI cancels a run that is still going when you push to the same ref again (`concurrency`). A "cancelled" run is not a failure, but a run
  that had already finished stands on its own: check every run you caused, not only the last (`gh api repos/<owner>/<repo>/actions/runs`).
- A test that expects equal content to be equal bytes must pin its zip timestamps. The server recognises a resubmission by the hash of the
  raw bytes, and `zipfile` stamps entries with the wall clock at two-second resolution, so two builds can differ by luck (one CI run
  failed on it). Use `make_zip()` from `conftest.py`; the server's own workspace zip is pinned the same way.
- Pyodide in Node wants `new Uint8Array(buffer)` for `unpackArchive`, not a `Buffer`. pytest 9 imports pygments when it loads, so pygments
  is vendored with the wheels. Do not bump runtime versions casually: `runner.mjs` is what proves the browser and the scorer agree on which tests fail.
- `test_smoke.py` maps to `null` in the manifest's `module_map`: it is not a module, so never group it.
- Phones: a grid child with long content widens the whole page. Use `grid-cols-[minmax(0,1fr)]` and look at 390 px wide; the e2e scripts assert no sideways scroll.
- Server error strings reach participants verbatim (`GameError` becomes `error.message`). Write them as plain sentences.
- A free Render host sleeps and loses its disk, so it can only be a showcase, never an event server.
- **`.gitignore` is order- and depth-sensitive.** `data/` hides any directory named `data` (the prototype's `src/data/` is re-included with
  `!/src/data/`), `.env.*` hides `.env.example` unless the `!` line comes after it, and a bare `dist/` would hide `portal/dist`, which is
  committed, so build output is anchored (`/dist/`, `/server/dist/`). After touching it, `git ls-files -ci --exclude-standard` must print nothing.

## UI

The owner rejected a generic, template-looking interface twice and supplied a screen recording to match. The look is a spaceship at night:
dark glass panels with thin cyan borders, red calls to action, italic comic titles (Bangers), Fredoka and Nunito text, JetBrains Mono for
digits, a perspective ship interior behind every screen and a full-body crew character in twelve suit colours. Tokens are the `--color-*`
and `--font-*` variables in `portal/src/index.css`; scenes are `art.jsx` and `public/art/`; the crew is `crew.jsx`; `/lab` shows them all.

- Stay inside that language and reuse `ui.jsx` and `shell.jsx`. Avoid the default-dashboard look: stock Tailwind palettes, purple
  gradients, emoji as icons, a centred hero over three feature cards, filler copy.
- No screen says "demo" unless it is gated by `health.demo`. Say "showcase" or "Try as a Crewmate". Every screen runs on real data and has empty and error states.
- White text on the red button must stay at least 4.5:1: the primary gradient is `#ec3d3d` to `#bd1b27`.
- Design connectors (v0, Lovable, Figma, Claude Design, Mobbin) are for ideas and review; the code that ships is hand-written in `portal/src`.
  Generated art goes in `portal/public/art/` under the same file name as the scene it replaces.

## Hosting

The portal is served as static files from Vercel (the README has the address). Two settings decide which game server the hosted portal
talks to, and they must name the **same** server: `portal/vercel.json` rewrites `/api` to it, and the Vercel project's build variable
`VITE_WS_ORIGIN` (`wss://` plus the host; it is not in the repo) is its live-update socket. If they differ, nudges come from one server
and data from another, so updates arrive late (a portal polls every 15 s while its socket is open, every 4 s without one). They, not the
README's general hosting text, say where the hosted portal's data comes from; check both when the game server moves. `VITE_PREVIEW` is `0` there. The Render
service builds `deploy/Dockerfile`: the lite showcase, uploads off, real time, a fresh event after each finale. Vercel and Render deploy
from `main`. Railway builds the same `deploy/Dockerfile` by an explicit service setting, so do not add a `railway.json` (it would override
the dashboard). Render and Railway redeploy on every push to `main` without waiting for CI, so a push briefly restarts the showcases: push
outside a live round. Those accounts also hold unrelated projects: touch only this repository's own.

## What is proven, and what is not

CI runs ten jobs: server tests on 3.11 and 3.12, the Docker sandbox (a skipped test fails it) with `mission.mjs` scored in Docker, the
content pack once per language, the portal build, a 170-player load smoke, and the browser job (smoke, runner and mission). A fresh `main` should be green on all of them. Not proven: a real LAN with 70 physical laptops,
Windows as the server, and any browser but Chromium.

## Current handoff

The portal uses bearer headers for staff downloads. The public socket carries only time and version updates.
Sign-out revokes the calling session. A snapshot restore cannot reactivate it. Keep the portal bundle and server in sync.
The first 170-player CI run exceeded the 2.5 s budget. Screen refreshes now group SQLite reads, and the simulator
gives each browser its own HTTP connections so one large connection pool cannot stall the whole room.
The 170-player check requires 177 simultaneous sockets with staff and projector, plus 85 simulated typists.
The CLI reports errors, reconnects, workspace refusals and endpoint p95. Run it on loopback for a repeatable baseline
and rehearse separately on the venue network with its actual connection limits.

The browser uses a team-scoped compiler ticket. One outstanding revision per team can join the bounded FIFO.
Two teammates and identical releases share work. The editor shows progress and ignores results when the saved
revision changes. Waiting stale jobs are skipped, and no waiting build starts past the hard stop.
The Docker rehearsal submits 170 presses against three equal releases, then 85 distinct builds without resubmission.
Read the "Compile rehearsal" log lines for the runner's measured completion time and gameplay latency.

Compiler slots respect the available CPU and RAM, including container quotas. `AMONGUS_COMPILE_WORKERS` overrides
the estimate. `AMONGUS_WORKERS` still controls scoring and is the legacy compiler override when the dedicated
setting is absent. Waiting compiles give priority to queued and running scores. Active builds can finish.
The Docker rehearsal verifies overlap and automatic restart of waiting compilation once scoring drains.
Admin shows compiler demand and the current round's latest submission for each zoned team.

Team and staff sessions expire after 12 hours by default (`AMONGUS_SESSION_HOURS`, from 1 to 168).
Existing sessions migrate to token hashes in SQLite. Rotation of a team PIN revokes its sessions.
Remove or protect old backup copies according to the organiser's retention plan, since they predate the migration.

The portal now coalesces live reads and stops polling health while a team is signed in. Verify navigation and forms
on a phone, the vote receipt and leaderboard, compiler status in Mission, and compiler metrics and masked PINs in Admin.
Run `node --test portal/e2e/queue.test.mjs` for the browser's retry and cancellation behavior.

Unsaved edits are recoverable in the same browser tab and workspace. A changed base requires conflict review.
Explicit sign-out asks before discarding a local draft. Re-authentication preserves the draft in the same tab.

Standby backups include the archives for queued, running and late submissions. `amongus recover` verifies the
pack and signing key and prepares a fresh data directory. It retains the original pause or pauses a running round
at the backup time. By default it requires every device to sign in again. Use the recovery procedure in the runbook.

The `shyam` branch, a teammate's TypeScript prototype, is merged with its history and kept. It is parked: not served, built, tested
or deployed, and left out of the Docker images (decision 38). On the merged tree the Python suite gave 322 passed and 9 skipped, and the 170-player
load check (85 teams, two portals each, six staff consoles, one projector) connected 177 of 177 at once with zero errors, reconnects or failed logins; the worst endpoint p95 was 167 ms against the 2.5 s budget. A review found no real secrets or personal
data in the prototype, only a contact address on its landing page (`src/pages/LandingPage.tsx`, still to be confirmed as a
placeholder) and a draft of the rules that disagrees with ours.

Questions for the next session

- Can the venue machine grade a full round of simultaneous final submissions while active compiles finish?
- Where is the build tail highest when we sweep compiler slots on the event machine?
- How many players can share the venue Wi-Fi and gateway through a network interruption?
- How long does rehearsed standby failover take, including re-authentication and reconciling edits after the last backup?
- Should any screen or rule from the TypeScript prototype move into `portal/`, or should the prototype leave `main` (it stays on the
  `shyam` branch either way)?
- Do the organizers own the contact address on the prototype's landing page (`src/pages/LandingPage.tsx`), or should it be removed?
