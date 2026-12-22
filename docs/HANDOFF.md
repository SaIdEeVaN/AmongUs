# Handoff, 22 December 2026

Work stopped to move to another session. `main` holds only what is finished and tested. Everything else is saved, as it was,
on `handoff/*` branches. Delete this file when the list below is empty.

## Done, on `main`

- Admin pre-flight check, per-team report after the finale, practice round before round 1 (decisions 39 to 41).
- Before pushing: 331 Python tests passed and 9 skipped (Docker), browser smoke test and 170-player load check passed.

## Unfinished, on branches (unreviewed, mostly never run as a whole, do not merge blind)

| Branch | Base | What is in it |
| --- | --- | --- |
| `handoff/rules-fixes` | 953dc9c | Rule and leak fixes, including "hide all scores until the finale". `test_fair_play.py` is new |
| `handoff/portal-fixes` | 953dc9c | Fixes to the portal screens |
| `handoff/docs-fixes` | 953dc9c | Runbook, README, CI, sandbox and organizer-command fixes |
| `handoff/cascade` | 953dc9c | Cascade content for rounds 4 and 5 and pack build proofs. No delivery, scoring, UI or tests yet; the pack may be half built |
| `handoff/prototype-frontend` | d2d0abf | TypeScript prototype: offline fonts and editor, demo codes gated, vote rule, WebP art |
| `handoff/prototype-backend` | d2d0abf | TypeScript prototype API: secrets, logins, data leaks, limiter, tests |

`rules-fixes`, `portal-fixes` and `docs-fixes` overlap in `api.py`, `engine.py`, `views.py`, `Projector.jsx` and the docs.
Merge them one at a time and run the tests after each.

## Owner decisions already made

- Scores stay hidden on the board and projector until the finale. **`main` still shows them.**
- Fix the TypeScript prototype but keep it separate and unwired. Leave the `shyam` branch alone.
- Build Cascade as the playbook words it: two linked patches in different modules that only fail together, 1.5x, rounds 4 and 5.

## Open findings (all still open on `main`)

Fix first. These decide an event unfairly or lose a team's work.

1. Public totals show who the Impostors are (`views.py`, `rules/scoring.py`). On rules-fixes.
2. Sabotage repair points are paid without the patch being delivered (`engine.py`, `actions.py`). On rules-fixes.
3. One syntax error scores a Python team zero (`sandbox.py`, hidden tests passed as ids). Not started.
4. One endless loop zeroes a whole submission; the time budget is too tight under load (`config.py`, `sandbox.py`). Not started.
5. An untouched browser copy, or a stale `ship watch`, can replace a team's real upload (`workspace.py`, `engine.py`). Not started.
6. After a dry run and restore, `ship watch` reuses the old folder; a custom `--dir` is forgotten (`ship.py`). Not started.
7. A missing sandbox image or failed `docker run` is stored as a score of zero (`sandbox.py`). On docs-fixes.
8. A Windows clone with autocrlf breaks the patches; add `.gitattributes` with `pack/** -text`. Not started.
9. Smear Tip reveals Impostors (`actions.py`). On rules-fixes.
10. Re-assigning roles is one unconfirmed click after teams have looked (`Admin.jsx`, `engine.py`). On portal-fixes.
11. The runbook's standby, private-pack, seed and load-test steps fail as written. On docs-fixes.
12. Outage across 22:00: browser uploads are marked late or never sent (`workspace.py`). Not started.

Other, not started: tamper scan misses cases; `ship watch` dies on a truncated reply; unlimited queued uploads and reactor checks;
one failing team blocks the browser uploads after it; snapshot restore leaves stuck queue rows; `recover` accepts some damaged
backups; a language switch can race a save.

Other, partly on a branch: clock counts down on team screens but up on the projector; "no team ejected" shown while pending;
announcements missing from the lobby; double-submit on judge actions; duplicate Reactor penalty; non-finite points break screens;
judges cannot see flagged submissions; assorted rule edge cases and screen polish.

**Never reported:** the API security and storage audit and the Mission console audit both stopped early. Run them again.

**Not verified here:** anything needing the Docker sandbox (the image could not be pulled). CI's docker job covers part of it.

## Ideas from the playthrough (not built, not asked for)

Withdraw a team mid-event; upload history showing which one counts; a private team notebook; an evidence board at vote time;
an MC-paced finale.
