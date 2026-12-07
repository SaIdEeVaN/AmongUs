# Among Us Live Event: Code Sabotage

A working prototype of the **Among Us Live Event** from the Implementation Playbook (Dec 7, 2026):
five zones, 60 to 70 teams, one LAN game server. Teams fix bugs in a small shop backend
("Orbit Mart") while hidden **Impostor** teams drop sabotage patches into the **Crewmates'** code.
Every 30-minute round ends in a clue, a discussion and a vote.

**Live demo (free hosted instance, plays a whole 70-team event on a loop, in real time: a round is 30 minutes):**
https://amongus-live-demo.onrender.com
(sign in as team `T05` with PIN `1005`; open `/projector` on a second screen. The first request after
15 idle minutes takes about a minute to wake the instance.)
The same interface is also served from Vercel at https://amongus-titanium.vercel.app: static files there, with `/api`
proxied to the server above (see [Hosting the interface on Vercel](#hosting-the-interface-on-vercel-optional)), so it
shares the same wake-up delay.

**Design:** the Claude Design canvas for the interface is
https://claude.ai/artifact/LinWYHrTzKRRjrWF6ZAgNP (private to the owner).
**Diagrams:** the LAN architecture, the life of one sabotage and the vote-to-ejection flow are on a FigJam board,
https://www.figma.com/board/dvonhhE25SWtDH8ZbhQmqW (private to the owner; the same architecture is drawn below).

> Everything below runs on one machine with Python. Node is only needed to *change* the UI;
> the built UI is committed in `portal/dist`.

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
| http://localhost:8000/ | Teams. Sign in as `T05` / PIN `1005` (any `T01`..`T70`, PIN `1001`..`1070`) |
| http://localhost:8000/projector | The one global screen: timer, leaderboard, Reactor alarm, finale |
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
* **Load check.** `python -m sim.portal_load --url http://SERVER:8000 --teams 70 --seconds 120` opens 70 team portals, the projector and the staff consoles the way browsers do (WebSocket, refetch on nudge, 4 s polling) and prints latency percentiles; it exits non-zero over budget. `python -m sim.bots --teams 70` runs the real git, `ship` and sandbox pipeline.

## Look and feel

The interface is drawn as a ship's console, in the spirit of flat-vector spaceship party games and not as a generic dashboard:
hull-metal panels with thick outlines and rivets, push-down buttons, a hazard-stripe alarm language (yellow for warnings, red for
sabotage, with a red screen vignette on a Reactor Meltdown), a starfield, scanline readout screens, task-bar progress, and a
team avatar for every team in one of twelve suit colours (T01 red, T02 blue, and so on, so neighbours always differ).

* **Tokens and classes** live in `portal/src/index.css` (`hull`, `paper`, `screen`, `hazard`, `outlined`, `btn-*`, `chip`, `field`,
  `taskbar`). Fonts (Fredoka, Nunito, JetBrains Mono) are bundled, so it works offline on the LAN.
* **Artwork is original.** `portal/src/crew.jsx` draws a helmet-and-shoulders badge with a visor and an antenna. It is deliberately
  not the game's character sprite, logo or fonts, which belong to their publisher (the playbook's own risk table says to use original
  crew icons and retitle posters if needed). If you hold a licence for other artwork, replace the body of `<Crew>` and keep its props.
* The role wall, the replay and the podium on the projector, the vote board and the role reveal on the phones all use the same kit.
* **Made with v0.** The phone vote board and role reveal (`Meeting.jsx`, `ClueBoard.jsx`, `RoleReveal.jsx`) were generated in v0 from this design system and a strict brief (no gradients-on-glass, no icon libraries, no stock copy), then reviewed and adapted by hand. The rest of the interface was built directly on the same kit.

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
| `portal/` | React + Vite + Tailwind UI (team, projector, moderator, admin). Built output is committed |
| `sim/` | `bots.py` (real HTTP, real git, real sandbox) and `lite.py` (in-process, no code runs) |
| `deploy/` | `Dockerfile` (hosted demo), `sandbox.Dockerfile` (scoring sandbox image) |
| `docs/` | `RUNBOOK.md` (event day), `DECISIONS.md` (how the playbook gaps were closed, what is assumed) |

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

## Hosting the interface on Vercel (optional)

The game server is one stateful process (a SQLite file, a tick loop that owns every phase change, in-process bots in
the demo, WebSockets). Vercel's functions are stateless and scale to zero, so the server itself stays on a LAN laptop
or a container host. What Vercel can serve is the **interface**: `portal/` builds to static files,
`portal/vercel.json` rewrites `/api/*` to a running game server, and the build variable `VITE_WS_ORIGIN` points the
live-update socket straight at it.

1. Create a Vercel project from this repository with **Root Directory** `portal` (framework: Vite).
2. Set the environment variable `VITE_WS_ORIGIN`, for the hosted demo `wss://amongus-live-demo.onrender.com`.
3. Edit the rewrite destination in `portal/vercel.json` if your game server is somewhere else.

At a real event none of this applies: the game server hands out the same interface on the LAN, with no internet.

## Running a real event

1. Build your **own** content pack in a private repository or folder (see the warning below) and point
   `AMONGUS_PACK` at it. `python -m challenge.build --out DIR` regenerates the sample; `python -m challenge.verify`
   proves every patch applies to a clean release and to randomly edited copies.
2. Build the sandbox image once: `docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .`
   (or `docker save` it on a machine with internet and `docker load` it on the organizer laptop).
3. `python -m amongus seed --csv teams.csv` (or paste teams in `/admin`), then **Assign zones and roles**.
   Print the team cards and paper ballots from `/admin`.
4. `AMONGUS_RUNNER=docker python -m amongus serve` on the server laptop; copy `data/` to the standby with
   `AMONGUS_STANDBY_DIR` set for the 60-second backup.
5. Follow `docs/RUNBOOK.md`.

Environment variables: `AMONGUS_DATA`, `AMONGUS_PACK`, `AMONGUS_RUNNER` (`auto`, `docker`, `local`),
`AMONGUS_RUNS` (runs per submission, default 3), `AMONGUS_STANDBY_DIR`, `AMONGUS_STAFF_PASSWORD`,
`AMONGUS_UPLOADS`, `AMONGUS_LITE`.

## Tests

```bash
python -m pytest               # 140+ server, rules, sandbox and end-to-end tests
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
* The local runner (development and the full bot demo) is **not** a security boundary. The hosted demo runs
  no submitted code at all and refuses client uploads and wildcard patches.
* Code that shares the test process can in principle tamper with its own results. Submissions that add
  imports of `os`, `atexit`, `subprocess`, `exec`, `eval` and the like are flagged to the judges, who should
  review flagged and top-five submissions before prizes are paid.

## Not built (the playbook's own "cut first" list)

Encrypted pre-staging of the next release (releases unlock at the start of each round instead), the Cascade
linked-patch mechanic, and per-zone leaderboards beyond the top five on the projector. See `docs/DECISIONS.md`
for every interpretation made and the questions that still need an organizer's answer.
