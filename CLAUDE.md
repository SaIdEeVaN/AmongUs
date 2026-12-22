# CLAUDE.md

Among Us style live coding event: FastAPI + SQLite game server, React portal, one-file laptop client, content pack.
This file loads into every session, so keep it under 100 lines. Detail lives in `docs/AGENT_NOTES.md`.

## Spend few tokens

- Do one job at a time, and start no parallel or helper agents unless the user asks.
- `grep -n` first, then read only the line range you need. Most core files are 25 to 40 KB, so do not read them whole.
- Never open generated or bulky files: `portal/dist/`, `portal/public/runtime/`, `pack/`, `*package-lock.json`, images, PDF.
- Run the tests for what you changed (table below). Run the full suite once, before the final push: it takes about 5 minutes.
- Pipe long output through `tail -n 30`. Do not re-read a file you just edited, and do not poll CI in a loop.
- In long docs, find the heading with `grep -n '^## '` and read that section only.
- Finish with a few lines: what changed, what you ran, what you did not run.

## Rules

- Finished work goes straight to `main` in small slices, after `git fetch`. Never force-push. No PR unless asked.
- A push to `main` redeploys Vercel, Render and Railway, so never push during a live round.
- Never commit secrets, PINs, rosters, role lists, databases or contact details. They live in `data/` (git-ignored).
- Hidden tests never leave the scorer. Roles stay secret until the finale: no team, lobby, board or projector view may show one.
- Nothing may need the internet at runtime: no CDN, remote font or remote image.
- Server dependencies stay at fastapi, uvicorn and websockets. `ship/ship.py` is one stdlib-only file.
- `patching.py` and `ship/ship.py` hold the same patcher: change both.
- Every state change goes through a `Game` method that calls `touch()`. Time in rules is round-seconds, never the wall clock.
- Only Docker is a security boundary. The local runner is not.
- CI runs Python 3.11 and 3.12, so use no newer syntax.
- No AI model name, version or id in repo files. Stop only the processes you started.

## Map

| Path | What |
| --- | --- |
| `server/amongus/engine.py` `actions.py` `config.py` | round clock and rules; team, Impostor and staff actions; every number |
| `server/amongus/views.py` `lobby.py` `api.py` `guard.py` | what each viewer sees; registration; routes; rate limits |
| `server/amongus/workspace.py` `patching.py` `sandbox.py` `langs.py` | browser workspace; patches; code runners and scoring; Java, C++, C |
| `server/amongus/recovery.py` `main.py` `db.py` | restore from backup; app and loops; SQLite |
| `portal/src/*.jsx`, `portal/src/mission/` | screens; the in-browser editor |
| `portal/dist/` | committed build, served by the game server |
| `challenge/` → `pack/` | sources (bugs in `catalogue/`, ports in `langs/`) → generated content pack |
| `sim/` `deploy/` `docs/` | bots and load tool; Dockerfiles; RUNBOOK (event day), DECISIONS (why) |
| `src/` `public/` `server/src/` `server/prisma/`, root `package.json` | teammate's TypeScript prototype, parked: touch only if asked |

## Commands

From the repo root, with the venv active (`source .venv/bin/activate`).

```bash
make setup                                    # once: venv, server and portal dependencies
python -m pytest server/tests/test_rules.py   # one file; add -k name for one test. Never add -q, it is already set
python -m pytest                              # everything; Docker tests skip without Docker
make demo-fast                                # 60 bot teams at 20x speed, on :8000
cd portal && npm run dev                      # portal on :5173, proxies to :8000
make ui                                       # rebuild portal/dist, then commit it
```

| Changed | Run (`server/tests/`) |
| --- | --- |
| `engine.py` `actions.py` `config.py` | `test_rules.py` `test_game_flow.py` |
| `workspace.py` `patching.py` `ship.py` | `test_workspace.py` `test_e2e_ship.py` |
| `lobby.py` `views.py` | `test_lobby.py` `test_game_flow.py` |
| `api.py` `guard.py` `main.py` | `test_guard.py` `test_static.py` `test_sessions.py` |
| `sandbox.py`, compile queue | `test_sandbox.py` `test_compile_queue.py` `test_compiler_capacity.py` |
| `langs.py` | `test_languages.py` `test_cpp.py` `test_c.py` |
| `recovery.py` | `test_recovery.py` |
| scorer, uploads, `ship.py` | `test_lost_work.py` |
| `challenge/` | `make pack && make verify` (Python), or `make pack-java`, `pack-cpp`, `pack-c` (2 to 11 minutes each); commit `pack/` |
| `portal/src` | `make ui`; for queue or drafts also `node --test portal/e2e/queue.test.mjs portal/e2e/drafts.test.mjs` |

## Session checklist

- A fix or a new rule has a test. Docs change if organizers would notice the difference.
- After changing request paths, live updates or limits, run the 170-player load check (`docs/AGENT_NOTES.md`, "Session checklist").
- After the push, check CI once. It has the Docker, browser, load and pack jobs, so do not repeat those locally without a reason.
- Update "Current handoff" in `docs/AGENT_NOTES.md` only when the next session needs to know something.

More in `docs/AGENT_NOTES.md`: browser checks, architecture, environment variables, gotchas, UI style, hosting, current handoff.
