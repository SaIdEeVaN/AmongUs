# Decisions, assumptions and open questions

The Implementation Playbook leaves some choices open and is silent on others. This file records how the
prototype settled each one, where it lives in the code (so an organizer can overrule it in one place) and
which questions still need a person's answer. **Section 3 is the scoring table to publish with the
registration page.**

## 1. The six gaps the playbook names

| Gap | The playbook's fix | What the prototype does | Where | Tests |
| --- | --- | --- | --- | --- |
| **Prize rule**: the draft pays Impostors 1st and 2nd every time, because at most 25 ejections can happen | Survival-rate bands | `S` = Impostor teams still active after round 5 ÷ all Impostor teams, across all zones. `S ≥ 60%`: Top Impostor, Second Impostor, Top Crewmate. `20% ≤ S < 60%`: Top Impostor, Top Crewmate, Second Crewmate. `S < 20%`: three Crewmates. A slot with no surviving Impostor to fill falls to the Crew | `rules/prizes.py` | `test_prize_bands`, `test_survival_share_is_across_all_zones`, `test_award_falls_back_to_the_crew_when_too_few_impostors_remain` |
| **Vote rule**: "over 50%" lets four Impostor teams block every ejection | Plurality with a floor | Most votes wins if it holds at least one third of valid votes. A tie for most votes ejects nobody. Skip is a valid vote and can never eject. Ejected teams cannot vote | `rules/voting.py`, `VOTE_FLOOR_*` in `config.py` | `test_the_leader_needs_at_least_one_third_of_valid_votes`, `test_four_impostor_teams_can_no_longer_block_every_ejection` |
| **Eliminated teams** sit out for up to 2h 25m | Ghost mode | An ejected team stays in the game: it keeps a copy of each release with organic bugs only, earns fix points at 50% and nothing else, cannot vote or sabotage and receives no patches. Ejected Crewmates may post one 10-word whisper a round, which the moderator screens and may publish anonymously under the clue | `rules/scoring.py` (`GHOST_FIX_WEIGHT`), `actions.py` (whispers) | `test_ghosts_earn_half_the_fix_points_and_nothing_else`, `test_ghosts_cannot_vote_sabotage_or_receive_patches_but_may_whisper` |
| **Sabotage delivery**: hand-approving free-form diffs is slow and a diff may not apply to edited code | Pre-tested catalogue plus one vetted wildcard | 40 catalogue patches (8 a round) are generated from one clean app, each with a revert and a hidden detector test, and `challenge.verify` applies every one to the clean release, to a fully-fixed tree and to 10 randomly edited copies per round. Delivery uses `git apply --3way`. A wildcard is checked statically, then proven to apply and to flip at least one test before a moderator can approve it | `challenge/`, `rules/vet.py`, `sandbox.dynamic_vet`, `ship/ship.py` | `test_wildcards_are_vetted_then_approved_by_the_zone_moderator`, `test_e2e_ship.py` |
| **Displays**: five zones reveal clues at once but there is one projector | Clue on every team screen; one global projector | Each team screen shows its zone's clue, ejection and countdown. The projector (`/projector`) is global and public: timer, top-five leaderboard, Reactor alarm, the finale. It carries no role information until the reveal wall | `views.py` (`projector`), `portal/src/Projector.jsx` | `test_the_projector_is_public_and_shows_no_roles` |
| **No slack**: rounds run back to back into the results | Book the venue for 3h 30m | Run sheet puts 03:10 to 03:30 as slack. If a round runs behind, the fallback is a 2-minute clue reveal in rounds 4 and 5; that is a procedure for the moderators, not a button. The clock pauses only for a technical fault | `docs/RUNBOOK.md` sections 4 and 6 | not software |

## 2. Interpretations the playbook did not settle

Each of these is an assumption you can reverse.

**Roles and zones**

1. *Ally ring.* "Each Impostor team learns exactly one ally" is built as a ring: A knows B, B knows C, C knows A. Nobody learns who points at them. With two Impostors in a zone they know each other; with one there is no ally. (`rules/roles.py`)
2. *Detective* is drawn from the zone's advanced teams. A zone with no advanced team falls back to a lower tier and the admin sees a warning.
3. *Impostor tiers.* Impostors are spread across skill tiers, with the starting tier rotated by zone so the whole event stays even.
4. *Zones* are dealt tier by tier, so sizes differ by at most one (56 teams give 11, 11, 11, 11, 12; 70 give five zones of 14). The admin can choose 1 to 8 zones, 1 to 6 Impostors and 0 to 3 Detectives a zone; the defaults are the playbook's 3 and 1, with a fourth Impostor recommended from 16 teams a zone. A zone must keep at least two Crewmates. The seed is stored and a sealed role list is written to `data/roles_sealed_<seed>.json`.

**Clues and heat**

5. *Heat halving* uses integer floor division at the start of every round (heat 5 becomes 2, 7 becomes 3). The clue engine reads the saboteur's running total; the round's highest single event decides which sabotage is clued.
6. *Vents* are released with the round's drop windows but stay out of the clue until the next round. The Detective's answer follows the same rule (no in the round it drops, yes in the round after), and Red Herrings are never counted as sabotage.
7. *Cleared teams* (heat 7 or more) are drawn from active Crewmate teams only, at most half of them, and never the saboteur.
8. *Reactor Meltdown* clues always include module and window. The Reactor is a critical catalogue patch, once per team and only in rounds 3 to 5: its alarm is public, every Crewmate team in the zone gets 4 minutes, the first 3 fixers earn +10, and every Crewmate team still failing at zero loses 10.

**Scoring**

9. *Survival share* counts a team that has no scored submission as still failing the sabotage's test (it has not fixed it). The share is read from final submissions at the hard stop and never drops below 0.3.
10. *Late submissions.* An upload more than 60 seconds after the hard stop is flagged late and ignored until a judge accepts it. Re-uploading the same bytes reuses the scored result. The 60 seconds are for a laptop's upload that has to retry, so a laptop team's upload counts as on time until 23:00, while a browser workspace locks at 22:03. If the scorer crashes on a team's latest upload, a judge can send that upload to be scored again from the same list as late uploads.
11. *Evidence bonus.* The +5 needs the correct suspect and a module and drop window that match one of that team's released sabotages in the round.
12. *Cover fixes.* Impostor teams score organic bugs at 50%; their sabotage fixes score nothing. An Impostor ejected in a round scores no survival or misdirection points for it.
13. *Double Time* doubles one hidden test, picked from that round's organic-bug tests by the stored seed when the round starts.
14. *Lint clean* means `pyflakes` reports nothing for the app package. *All visible tests green* uses the release's visible test list.
15. *Hint Token* names the module of a random organic bug the team has not yet fixed (from its last scored submission), costs 5 points once a round, and the pick is seeded and written to the audit log.
16. *Ship Scan* works for every active team, because refusing an Impostor would announce it to anyone looking. It shows, per module, the share of active Crewmate teams in the zone whose latest `ship test` run on that module was all green. A module nobody has tested shows no bar rather than a false green.
17. *Neutral score page.* Until the reveal a team's own score holds only bug fixes (at full points for every role), hints, penalties and adjustments. Survival, quality, votes, sabotage and smear points each spell out a role, so they appear after it. The patch count on the Mission screen is the zone's, the same for every team.

**Prizes and ties**

18. *Detectives* count as Crewmate teams for prizes. *Ejected Crewmates* stay eligible for Crewmate prizes (they keep scoring as ghosts). *Ejected Impostors* are not eligible for Impostor prizes ("surviving teams").
19. *Tie-breaks* follow the playbook. If a prize winner is still level with the team ranked just above or below on every tie-break, the server orders them by team code so a list always exists **and marks that prize `tie: judges decide`** on the admin Prize preview (`tie` in the results payload). The judges rule from the audit log before anything is announced. The projector does not show the badge, so resolve it before starting the reveal wall.

**Operations**

20. *Chaos cards.* Comms Down is enforced (`ship test` is disabled for 5 minutes) and Double Time is enforced. Driver Swap and Radio Silence are physical rules: the server announces them on every screen and the moderators police them.
21. *Role reveal.* Roles never appear in a team's state payload. A role page needs hold-to-reveal after the MC opens the reveal, and every reveal is an audit entry. Moderators and judges can see roles; they are not players.
22. *Late roster changes.* Until round 1 starts, a team added after the roles are sealed joins the smallest zone as Crew and nobody else moves (the printed list stays right); a removed team closes the Impostor ally ring around it. Re-adding an existing team code corrects its details and never touches its zone or role. Teams are capped at 99 (codes T01 to T99).
23. *Artwork and sound.* The playbook says to use original crew icons and sounds, because the game's own art and audio belong to its publisher. Sound is synthesized in the browser (`audio.js`). The scene backdrops are images generated with Figma AI from our own text descriptions (`portal/public/art/`), after the organizer asked for the look of the supplied recording; no frame, sprite or file from that recording or any site is used as an input or an asset, and the SVG scenes in `art.jsx` remain as the fallback. The generated mascots are a fan-style design in the genre's style and may resemble the publisher's characters; the footer states the event is unofficial. If the event is commercial or sponsored, the owner should read the publisher's fan-content policy first. Earlier iterations drew a helmet-and-shoulders bust and then a full-body SVG figure; the small team avatars (`crew.jsx`) are still SVG. Figma AI credits were used to generate the art.
24. *Penalty ladder.* Warning, 20-point penalty, disqualification: a judge applies it with a reason; nothing happens automatically. Submissions that add suspicious imports (`os`, `subprocess`, `atexit`, `exec`, `eval` and the like) are flagged for the judges, not penalised.
25. *Registration.* The playbook's registration page exists at `/register` (team name, two members, contact, skill tier, fair-play consent). It creates the team through `add_team` under the lock, signs it in and shows the PIN once. Contact details, college and the preferred zone go in a separate `registrations` table that only the admin can read (`registrations.csv`). The preferred zone is recorded and never honoured automatically, because zones are balanced by skill tier when roles are assigned. On a real event registration is closed until the admin opens it, and `add_team` refuses new teams once round 1 starts. A public demo keeps it open (a visitor's team joins as Crew mid-event), caps visitor teams at 20 per event and throttles each connection to 6 an hour.
26. *Lobby.* A team sees its zone's roster (team names and members' first names), whether each laptop's `ship doctor` passed, its moderator desk and the countdown to a scheduled start. It never sees a role, an ally, a PIN, an e-mail or a phone number: a test asserts the lobby of an Impostor and of a Crewmate is identical. The scheduled start is only a hint for the lobby clock.
27. *Leaderboard.* Amended by 45: only names, zones and who is still in are public during the game. Totals, roles, the fixes / sabotage / votes split and prizes are published in the finale.
28. *Voting screen.* The ballot shows the turnout as a count, never who has voted, and the ejected teams as crossed-out cards. The rule text is this repository's (the leader needs a third of the valid votes; a tie ejects nobody), not the recording's majority rule.
29. *Screen tour.* Demo servers (and the Vercel mirror, through `VITE_PREVIEW`) can tour screens 01 to 12 on sample data (`preview.js`, `fixtures.js`), as any role. It is client-side only: nothing is sent to the server, which is what lets it work while a free host sleeps. A real event has neither flag, so the tour is not offered.
30. *Demo at real time.* The hosted demo and every demo command default to real time (`--scale 1`): a 30-minute round takes 30 minutes. Speeding up is an explicit `--scale`. The admin console's *Jump to round second* still reaches any phase.
31. *Keep-alive and the load check.* The server holds an idle HTTP connection for 65 seconds (`timeout_keep_alive` in `__main__.py`), not uvicorn's default 5. A portal polls every few seconds, so with the default a poll can land in the instant the server closes the connection it was about to reuse, and the request dies with a reset. It is rare (one request in about 2,900 in CI) and a browser retries it silently, but it failed the 70-team load check once. `sim/portal_load.py` also retries a GET once on a fresh connection when the *connection* died (server disconnected, reset, broken pipe), as every browser does, and prints how many it retried. Timeouts, refused connections and HTTP errors are never retried: those are what the check is for. Do not lower the keep-alive below the polling interval.
32. *The browser workspace is one more client of the ship API, not a second rulebook.* A team's files live on the server (one row per file with a version). Releases come from `ship_release`, sabotage from `ship_pending` applied with `git apply --3way` (a test requires the same verdict and bytes as `ship.py` for every patch in the pack) and reported through `ship_applied`, uploads through `ship_submit`, and the hard-stop upload that `ship watch` does is done by the server. Replays, clues, forensics and the moderator console need no change. A stale save is refused with the current copy, so a team and a sabotage patch can never overwrite each other silently.
33. *Where the code runs.* The visible tests run in the team's own browser (Pyodide, real pytest), so a public page never executes a visitor's code and the LAN needs no internet. The hidden tests run only in the scorer's sandbox, so the score never depends on the browser. The server holds no code execution of its own for the workspace: it stores text and runs `git apply`.
34. *One client per round.* Opening the workspace moves that round's patches to it (`ship_pending` returns nothing), and re-delivers patches a laptop already took, so switching client is not an escape from a sabotage. A laptop's `ship doctor` outranks a browser's readiness report.
35. *Public hosts.* A public address (`AMONGUS_PUBLIC=1`) takes no uploads with the local runner, which is not a security boundary, unless the organizer sets `AMONGUS_UPLOADS=1`. `AMONGUS_REGISTRATION_CODE` makes registration by invitation. A free host that sleeps loses its database, so it can be a showcase (a lite server: simulated teams, browser editing, uploads off) and cannot hold a real event.
36. *Rehearsal.* `python -m amongus rehearse` is a real event with no bots, with the roster in a git-ignored file. It is what the browser tests run against and what a dress rehearsal on the venue network should use.
37. *Other languages are ports, not new problems.* Many students do not know Python, so a team may code the round in Java, C++ or C. Each language is a full port of Orbit Mart in `challenge/langs/<lang>/` with the same bug, patch and herring ids and tests of the same names; `python -m challenge.build_lang java` proves every mutation is caught by the same detectors as in Python and writes `pack/langs/java/`. Test results are translated to the Python test ids, so detect lists, scoring, sabotage forensics and the vote are language-blind. A browser cannot compile Java, so this amends 33: Java's Run code runs the visible tests on the server, in the Docker sandbox, rate-limited per team and cached by code hash. Free-form Python wildcards cannot apply to Java; such a delivery is marked skipped and that team is not counted in the wildcard's crew. The laptop client stays Python. C++ and C are judged by the pack's own `testkit/judge.py` (g++ or gcc): each module compiles on its own with g++ (so a broken module takes down only the modules that include it), the tests compile as one unit, and each test runs in its own forked process with a time limit, so a crash or an endless loop fails only that test. A function that is declared but not defined is reported and linked as missing, so only the tests that call it crash. C has no exceptions: where the Python version raises, the C version calls `orbit_fail()` and returns a failure value, and the tests assert the failure was reported.
38. *The TypeScript prototype from the `shyam` branch is kept, parked and unwired.* A teammate's branch is one orphan commit: this repository plus a separate TypeScript stack. It is a React and Vite frontend at the repository root that runs on mock data in the browser and never calls the game server, and an Express, Prisma and Socket.io API for PostgreSQL in `server/src` and `server/prisma` that nothing calls. It was merged with its history and at its own paths, so later work on that branch merges cleanly, and the branch stays. It is not part of the event: the game server does not serve it, no deployment builds it, CI skips it, and the Docker images leave it out (`.dockerignore`). Where it differs from this repository, this repository is right. Since then its own faults were fixed in place: it uses the third-of-the-votes rule, its fonts, editor and pictures are bundled, demo sign-ins exist only in a demo build, and its API needs a real secret, takes registrations only with the organizers' code and returns no hashes or contact details. Its organizer screen is guarded in the browser only, so real data must stay behind its API. `event-draft.pdf` is an early draft of the rules (it says majority vote); `config.py` and this file replace it. To use any part of it, port that part into `portal/` or `server/amongus/` and test it there.
39. *Pre-flight check.* The admin console says, before round 1, what would go wrong: sandbox, content pack, staff passwords, disk, backups, roles, sign-ins, readiness, moderator desks and the clock. "Stop" means do not start; "check" means the event can run but someone should look. Its sandbox test scores round 1 with every fix from the pack applied, and passes only if every test does. It informs; it never blocks the start button, because the organizer may have a reason.
40. *Team report.* It opens when the finale on the projector reaches the results and not before (45), because it names saboteurs and shows who voted for the team. Each team sees only its own. Points are read from the score ledger, so it always agrees with the leaderboard.
41. *Practice round.* It is entirely in the browser (one small file, one bug, one harmless patch, one test vote), so it cannot touch scores, roles or the clock, and it adds no load to the server. It is in Python whatever language the team will play in, and it closes when round 1 starts.
45. *Scores stay hidden until the finale* (the owner's decision; it amends 27). Totals gave roles away: an Impostor's survival is worth 20 and a Crewmate's 5, so one upload in round 1 set the Impostors apart on the board. The board and the projector now show team names by zone and who is still in, with no points, rank or score order. The admin, moderator and judge screens and the exports keep the totals. Phones follow the projector: the board and the team reports open when its finale reaches the results, not when the MC presses the button, and the finale starts after the last round. If time runs out, the MC can end the event early from the break after any round, with a confirmation, because the reveal cannot be undone. `/api/projector` itself carries the finale from the start, because the projector needs it.
46. *A sabotage is repaired only by a team it reached.* The points for a sabotage fix and for the Reactor need the patch in the team's code: reported applied, or a conflict that the moderator marked as applied by a volunteer, and an upload made after that. Code that passes only because the patch never arrived is left out of the survival share as well. A team whose Reactor patch would not merge pays no meltdown penalty until a volunteer applies it. A laptop still reports its own deliveries, so the moderator's *Applied* count is the check on a team that never runs `ship watch`.
47. *One broken file or test costs itself, not the submission.* The Python scorer names test files and filters by test name, because pytest refuses the whole run when one test id cannot be collected (round 1's own release has a syntax error, so every upload that missed it scored zero). An endless loop fails its own test after 2 seconds; if a run dies without a report, each test file is tried alone; and a run longer than 20 seconds is not repeated.
48. *An automatic upload never replaces a team's real work.* The server's own upload at the hard stop skips a browser copy that nobody typed in when the team uploaded from a laptop, and the patches that landed only there count for nothing. A forgotten `ship watch` is ignored once the team has edited in the browser. The server's upload of a browser copy is always on time, even after an outage, because that copy locked at 22:00.
49. *Cascade.* Rounds 4 and 5 each offer one linked pair on the Impostor menu: two small edits in two modules that are harmless apart and break a behaviour together. It lands as one signed patch, uses one of the round's two sabotage slots, carries the heat of a major and pays 1.5 times a major. Undoing either half repairs it. The clue names one of the two modules; the vote's evidence bonus and the Detective accept either. The pairs exist in all four languages and the pack builder proves each one. Where a language pack lacks a pair (a custom or older pack), its teams are skipped and are neither victims nor fixers. The detector tests are listed apart from `hidden_suite`: they are scored in their round, but the finale tie-break counts `hidden_suite` only.
50. *A sabotage that reached no code earns the floor.* If every Crewmate team in the zone was out of a patch's reach, the Impostor gets the 0.3 minimum share, not the full points.
51. *Finale pacing.* The MC can pause, go back and move on. Phones still open only when the projector has reached the results, so going back closes them again.
52. *Upload history and evidence board.* A team sees every upload it sent and which one its round is scored on, and beside the ballot the patches that reached its own code, its zone's clues and its past votes. Neither shows anything the team had not already been told: no sender, patch title or kind.
53. *Sign-in.* New PINs have six digits. Eight tries a minute per device and 60 per team, so one stranger cannot lock a team out.
54. *Withdrawal.* A team that leaves or is disqualified is out from the current round (from the next, in a break): no ballot for or against it counts, it scores nothing and takes no prize or zone title. Earlier rounds are untouched. It stays on the finale wall, marked as out, and the admin can reinstate it.
55. *Team inbox.* Bought hints, the Detective's answers and the team's disputes with the judges' rulings stay on the Mission screen, so a ruling is written for the team to read.

## 3. Scoring reference (publish this)

One engine applies the same weights in every zone. Every number is a constant in `server/amongus/config.py`.

**Crewmate and Detective (per round)**

| Event | Points |
| --- | --- |
| Organic bug fixed (its hidden tests pass) | 10 × severity (1 to 3) |
| Sabotage fixed (the patch must have reached your code) | +15, and +5 more for the first 3 fixers in the zone |
| All visible tests green at submission | +5 |
| Lint clean | +5 |
| Vote for an Impostor | +20, and +5 if module and drop window match |
| Survive the round | +5 |
| Reactor Meltdown: fixed among the first 3 / still failing at zero | +10 / -10 |
| Hint Token (once a round) | -5 |

**Impostor (per round)**

| Event | Points |
| --- | --- |
| Sabotage | Tier points (minor 10, major 20, critical 35) × survival share, minimum 0.3 |
| Survive the round | +20 |
| Misdirection (the ejected team was a Crewmate) | +15 |
| Cover fixes (organic bugs) | 50% of the Crewmate points |
| Strategy | Judges award up to 10 per game |
| Smear Tip (once a game, about any other active team in the zone) | -15 |
| Last Stand (round 5) | Each surviving Impostor team gets one free critical that adds no heat |

**Ghosts** earn organic fix points at 50% and nothing else.

**Tie-breaks.** Crewmates: total score, then hidden tests passed in round 5, then fewer Hint Tokens, then the earlier final submission. Impostors: total score, then rounds survived, then total survival share. The judges decide anything still tied.

**Prizes (₹10,000)**

| Survival share `S` of Impostor teams after round 5 | 1st (₹5,000) | 2nd (₹3,000) | 3rd (₹2,000) |
| --- | --- | --- | --- |
| 60% or more | Top Impostor | Second Impostor | Top Crewmate |
| 20% to under 60% | Top Impostor | Top Crewmate | Second Crewmate |
| Under 20% (includes all caught) | Top Crewmate | Second Crewmate | Third Crewmate |

Impostor prizes go to surviving teams ranked by total score. Crewmate prizes go to Crewmate teams ranked by total score. Add free certificates for the top team in each zone and the best Detective.

## 4. Security model and what remains

| Concern | What the prototype does | What is left |
| --- | --- | --- |
| Role privacy | `/api/state` has the same shape for every team; role data lives behind `/api/role/*`, needs the MC's reveal to be open and is audited. Scores use neutral buckets. The projector shows no roles or scores until the finale | A team can still show its own screen to a neighbour. Paper cards and moderator patrols cover that |
| Submitted code | Only the five allowlisted source files are copied from a submission; pristine tests and `pytest.ini` are overlaid; 3 runs, median. With Docker: no network, 256 MB, 1 CPU, 128 pids, read-only filesystem, runs as the server's own user | Code that shares the test process could in principle tamper with its own results. Flagged and top-five submissions need a judge's eye before prizes are paid. The local runner is for development only |
| Patch integrity | Patches are checked against a SHA-256 allowlist or an HMAC signature over `id|sha|zone|round` before `ship` applies them; `ship` only ever commits a release unchanged | The signing key lives in `data/secrets.json` on the server; protect that folder |
| Hidden material | Hidden tests, sabotage patches and the role list are loaded from `AMONGUS_PACK` and `data/`. `data/` is git-ignored | **Treat this repository as public: its `pack/` is sample material.** A real event needs a private pack |
| Staff and team access | Staff passwords are generated at first start and kept in `data/secrets.json` (git-ignored) so the banner can show them again; staff passwords are PBKDF2-hashed in the database. Team PINs are stored there as plain text, because the admin console and the printed cards show them. Failed logins are throttled and team tokens cannot reach staff routes | Staff passwords are plain text in that file, and team PINs and contacts are plain text in the database and every backup of it, so keep `data/` and the standby folder off shared drives. The demo password is `demo`: never use demo mode for a real event |
| Audit | `audit_log` is append-only (triggers refuse update and delete) | The log is local to the server; export it at the end |

## 5. Built and not built

Built: everything on the playbook's "build first" lists (Sabotage menu, Heat meter, Reactor Meltdown, Back Channel, Detective, Ghost mode, Chaos cards, the evidence form), plus Vent, Red Herring, Last Stand, Smear Tip, Revert and Hint tokens, Ship Scan, the Emergency buzzer, HMAC-signed patches, the reveal wall and sabotage replay, snapshot and restore, the 60-second backup, and the printable cards and ballots.

Not built (all from the playbook's own "cut first" list): encrypted pre-staging of the next release (releases unlock at the start of each round instead), the live per-zone leaderboard beyond the projector's top five, and the panic-freeze button (a Pause clock button covers technical faults).

Untested here: Windows (NSSM service, `--user` for the Docker runner), a real 60 to 70 laptop network, and Docker tests wherever the sandbox image is absent (they skip, they do not fail).

## 6. Questions that still need an organizer's answer

1. **Public or private repository?** It is public now, so anyone, including participants, can read `pack/` (the sample hidden tests and sabotage patches). A real event needs its own pack in a private repository or folder. This is a decision for the owner.
2. **Dates and headcount.** The event date and the final team count (60 to 70 is supported; the admin console previews any split). More than five zones means more moderators.
3. **Roles per zone.** The playbook defaults to 3 Impostors and 1 Detective in a 12-team zone, and calls 4 Impostors a fallback for strong fields. The prototype uses 3 (`IMPOSTORS_PER_ZONE`).
4. **Hardware.** What the organizer laptop runs (Linux, macOS or Windows), whether Docker is allowed on it, and whether 16 GB RAM is available. Run the 60-client load script (`python -m sim.bots --teams 60`) on that machine before committing.
5. **Network.** Wired LAN or a dedicated access point, a static IP for the server and for the standby.
6. **AI extension policy.** `ship doctor` warns when VS Code AI extensions are present. The playbook says the locked profile has only the Python extension; confirm it applies to team members' own laptops if they are allowed.
7. **Content.** Who writes the real Orbit Mart bugs and sabotage. The sample pack is mechanically generated from one clean app; the real one should be reviewed by a human who knows what a beginner can fix in 30 minutes.
8. **Registration data.** The seed CSV takes name, two members, contact and tier. If you keep contact details, store them under your own data-protection rules and delete them after the event.
