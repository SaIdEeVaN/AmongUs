# Event runbook

Everything you need on the day, mapped to what the prototype actually does. Times after 00:00 follow the
playbook; the venue is booked for 3h 30m so 03:10 to 03:30 is slack.

## 1. Lock these before registration opens

The prototype's default for each is in brackets; change it in `server/amongus/config.py` if you decide otherwise.

- [ ] Registration: open it in `/admin` (*Registration and schedule*) when the registration page is published, close it at T-7 (the playbook's date). It also closes itself when round 1 starts. Download `registrations.csv` for contact details (admin only) and delete it after the event.
- [ ] Headcount and zone split (56 teams gives zones of 12, 11, 11, 11, 11; the server splits any count evenly, skill-balanced).
- [ ] Roles per zone: 3 Impostors, 1 Detective (drawn from the advanced tier), the rest Crewmates (`IMPOSTORS_PER_ZONE`).
- [ ] Impostors know exactly one ally (a ring: A knows B, B knows C, C knows A).
- [ ] Vote rule with Skip: most votes wins if it holds at least a third of valid votes; a tie means nobody is ejected.
- [ ] Prize rule: S = share of Impostor teams still active after round 5, across all zones; bands at 60% and 20%.
- [ ] Scoring weights and tie-breaks: publish `docs/DECISIONS.md` section 3 with the registration page.
- [ ] Five moderators named, none of them playing. Two judges, one MC, two registration, three float.
- [ ] Laptops counted and tested: one per team (60 to 70) plus 6 spare, so 76 at most.

## 2. Timeline

| When | Do | How |
| --- | --- | --- |
| T-21 to T-18 | Lock rules, publish scoring, confirm venue and moderators | this document |
| T-18 to T-10 | Build your **private** content pack | section 2a |
| T-8 to T-5 | Laptop image: Python 3.12, git, pytest, VS Code with only the Python extension, `ship.py`, offline wheels (section 2b) | `python ship.py doctor` on every laptop |
| T-5 to T-4 | Mock round 1: one zone, 12 volunteer teams | pass if every patch applies, clock drift is under 1 s, the tally matches a paper count and 12 submissions score in under 3 minutes |
| T-3 to T-2 | Mock round 2: full dress, kill the server and fail over in under 3 minutes | section 6; freeze code at T-2; build the sandbox image and copy it to the standby (section 2b) |
| T-1 | Lab setup: smoke-test every laptop, seat map, paper ballots, sealed role list | section 3 |
| T+0 to T+1 | Export scores, votes and the audit log; publish; certificates; feedback form; archive the releases as workshop material | `/admin` exports |

### 2a. Your private pack

The catalogue is the answer key, so edit it in a **private** clone and never push it to this repository. The order matters: edit,
build, verify. Building without editing gives you the sample pack again.

```bash
# edit challenge/catalogue/, and the same bugs in challenge/langs/java, cpp and c (catalogue.py in each)
python -m challenge.build --out ../private-pack
python -m challenge.build_lang java --out ../private-pack/langs/java    # about 3 minutes, needs a JDK
python -m challenge.build_lang cpp --out ../private-pack/langs/cpp      # about 10 minutes, needs g++
python -m challenge.build_lang c --out ../private-pack/langs/c          # about 2 minutes, needs gcc
python -m challenge.verify --pack ../private-pack
```

A language without its folder under `langs/` is not offered to teams. `challenge.verify` covers the Python pack; each `build_lang`
proves its own language while it builds.

### 2b. While you still have the internet (by T-2)

The event itself needs no internet, but preparing it does. On a machine with the **same operating system and Python version** as the
machines that will install the wheels:

```bash
pip download -r requirements.txt "setuptools>=68" wheel pytest pytest-timeout pyflakes httpx -d wheels
docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .
docker save amongus-sandbox -o amongus-sandbox.tar
```

Then, offline: `pip install --no-index --find-links wheels -e ".[dev]"` on the server and the standby,
`pip install --no-index --find-links wheels pytest pytest-timeout` on each team laptop, and `docker load -i amongus-sandbox.tar` on
the standby and on any server that did not build the image.

**Windows.** Commands here are written for bash. In PowerShell put a command on one line, activate with `.venv\Scripts\Activate.ps1`, and
write `$env:AMONGUS_RUNNER = "docker"` (then run the command) in place of `export` or a `NAME=value` prefix. Windows as the server
has not been tested: rehearse on it first.

**Member 4 setup sheets & offline scripts:**
- Windows NSSM service setup & uninstall: [`deploy/windows/README.md`](../deploy/windows/README.md) (`deploy/windows/install-amongus-service.ps1`)
- Offline laptop setup & `ship doctor` collector: `ops/setup_laptop_offline.ps1` and `ops/collect_doctor.py`
- Locked VS Code profile (Python only, AI off): [`docs/member4/VSCODE_PROFILE.md`](member4/VSCODE_PROFILE.md) ([settings JSON](member4/vscode-profile-settings.json))
- LAN configuration & IP plan: [`docs/member4/LAN_CONFIG.md`](member4/LAN_CONFIG.md)
- Pre-event Discord setup sheet: [`docs/member4/DISCORD_SETUP.md`](member4/DISCORD_SETUP.md)
- Fallback USB & failover scripts: `ops/build_usb_releases.py`, `ops/apply_shared_patch.py`, `ops/sync_usb_backup.py`, `ops/failover.py`, `ops/rehearse_failover.py`

## 3. Pre-flight (event morning)

On the server laptop:

```bash
docker image inspect amongus-sandbox > /dev/null && echo ready           # built or loaded in section 2b
export AMONGUS_PACK=/path/to/private-pack AMONGUS_RUNNER=docker AMONGUS_STANDBY_DIR=/mnt/standby
python -m amongus seed --csv teams.csv                                  # only for teams that did not register at /register
python -m amongus serve                                                 # prints the staff passwords and URLs
```

With `AMONGUS_RUNNER=docker` the server refuses to start if the image is missing or Docker is not running.

**The CSV** has the columns `name, member1, member2, contact, tier` (tier is `beginner`, `intermediate` or `advanced`; a header row is
optional; in Excel save as *CSV UTF-8*). Rows are added after the highest team code in use and a name that is already there is skipped,
so web registrations are safe. One bad row imports nothing and the message names its line. If the roles were not assigned yet, `seed`
assigns them: then do **not** press *Assign zones and roles* as well, because that reshuffles everybody.

**Protect staff access.** Reload old portal tabs after updating the server. Open exports and printable cards from the admin
console. Allow its print pop-up and close the cards tab after printing. Treat the downloads as private.
API clients must send `Authorization: Bearer <token>` in a header. Query tokens no longer work.

Use **Sign out** before handing over a laptop. It revokes that browser session, leaving teammates on separate devices signed in.
If the portal cannot confirm sign-out, it clears this browser and warns that the server session may still be active.
A manual snapshot restore retains only sessions still active from the snapshot. Anyone who joined later must sign in again.
A snapshot taken during a round comes back paused at the moment it was saved: check the screens, then resume the clock.
To change a leaked staff password, edit it in `data/secrets.json` and restart the server: that account is signed out
everywhere. Sessions expire 12 hours after sign-in. Set `AMONGUS_SESSION_HOURS` to a whole number from 1 to 168 if the schedule
requires a different window. Changing a team PIN signs that team out on all devices.

Then in `/admin`:

- [ ] **Pre-flight check** (top of the page): nothing says *stop*, and you have read every *check*. Press **Test the scoring sandbox**: every test must pass.
- [ ] **Runner** reads `docker`. An amber `local (not isolated)` means `AMONGUS_RUNNER` was not set to `docker`.
- [ ] **Assign zones and roles** once, after the last registration (skip this if `seed` already did it: the card says *roles sealed*). The seed is logged and a sealed list is saved as `roles_sealed_<seed>.json` in the data folder. If there is more than one, the right one has the seed the card shows. Print it, seal it, give a second copy to a judge.
- [ ] **Print team cards and ballots** and check that the address on them opens from a team laptop (PINs are on the cards; spare cards for walk-ins).
- [ ] **Laptops ready** shows every team (for example 70 of 70; every laptop ran `ship doctor`, failures list which check).
- [ ] Both load scripts pass (below), never against the real event.
- [ ] The standby has the content pack, the sandbox image and a copy of `secrets.json` from the primary's data folder. Without that file a backup cannot be recovered.
- [ ] **Save snapshot** named `event`. After the dry round, **Restore** it and the database is back to a clean event.
- [ ] Server, standby and router on separate power; UPS for server and router if you have one.

While teams wait for round 1, ask them to open **Warm up: practice round** from the lobby. It takes about five minutes, is not
scored, and is the first time most of them meet the editor. After the finale each team can open **See your team report** from the leaderboard.

### Load scripts

Run them against a throw-away event: they know its PINs and passwords, and they play it to the end. Stop the server afterwards.

```bash
# on the server laptop
AMONGUS_STAFF_PASSWORD=demo AMONGUS_RUNNER=docker python -m amongus rehearse --teams 70 --data /tmp/load-test
# from ANOTHER laptop (the server's own machine skips the abuse limits): browser-like, must print PASS
python -m sim.portal_load --url http://SERVER:8000 --teams 70 --per-team 2 --projectors 3 --ramp 30 --seconds 120
# on the server laptop: the real git, ship and sandbox pipeline, must report zero errors
python -m sim.bots --teams 70 --data /tmp/load-test --scale 10
```

`sim.bots` reads the staff passwords from `--data` and the pack from `AMONGUS_PACK` (or `--pack`). `--scale 10` plays the event in about
20 minutes; without it the clock runs in real time and takes over two and a half hours.

## 4. Event-day run sheet

| Time | What happens | Who | Button or command |
| --- | --- | --- | --- |
| T-3h00 | Server up, standby synced, projector and network tested, moderators arrive | Head GM, tech | open `/admin`, `/projector` |
| T-2h00 | All laptops pass `ship doctor`; seating map posted | tech | `Laptops ready` all teams |
| T-1h00 | Five-minute dry round with staff teams, then restore the snapshot, delete the `amongus` folder in the home directory of **every laptop that took part** (`ship start` reuses an old `R1` folder, with its edits and patches), and seal the role list | Head GM, tech | `Restore` |
| T-0h30 | Doors open; registration checks teams and hands out cards | registration | cards from `/admin` |
| T-0h10 | Teams seated by zone, phones away, MC warm-up | MC, moderators | |
| 00:00 to 00:15 | Welcome, rules, portal demo. **Role reveal at 00:08** (hold to reveal) | MC | `Open the role reveal` |
| 00:15 to 00:45 | Round 1 System Boot. No chaos card. Minor patches only | admin | `Start round 1` |
| 00:45 to 01:15 | Round 2 Hidden Sabotage. Chaos card: Comms Down | admin, then MC | `Start round 2`, `Announce chaos card` |
| 01:15 to 01:45 | Round 3 Suspicion Rising. Chaos card: Driver Swap. Reactor Meltdown unlocks | admin, then MC | `Start round 3`, `Announce chaos card` |
| 01:45 to 01:55 | Break. Check the scoring queue is empty, verify the standby copy, clear stuck laptops | tech | `/admin`: *Round scoring* and *Server* cards; on the standby itself, the time of `event-latest.sqlite` |
| 01:55 to 02:25 | Round 4 Critical Breakdown. Chaos card: Radio Silence | admin, then MC | `Start round 4`, `Announce chaos card` |
| 02:25 to 02:55 | Round 5 Final Showdown. Chaos card: Double Time. Last Stand active | admin, then MC | `Start round 5`, `Announce chaos card` |
| 02:55 to 03:10 | Reveal wall, sabotage replay, leaderboard, prizes. Judges verify the top five scores from the audit log first | MC, judges | `Start the reveal wall` (after round 5, or *End the event early* in a break; phones open the board when the projector reaches the results). The MC paces it with *Finale: pause*, *back* and *next*. The replay draws the ship beside the rounds and rings every room that was hit |
| 03:10 to 03:30 | Slack, photos, feedback form | all | |

Check **Round scoring** in `/admin` before advancing. It shows each team's latest upload for the current round and the total work
still queued or running across all rounds. Let scoring finish before announcing results.

### Scheduled start

In `/admin`, *Registration and schedule*, set the start time. Every lobby counts down to it. It is a hint: the admin still starts round 1 when the MC says so, and nothing moves by itself.

### Last-minute roster changes (before round 1)

Open **Teams and roles** in `/admin`.
- **A walk-in arrives after the roles were assigned.** Add it with *Add these teams*: it joins the smallest zone as Crew and nobody else moves. Print its card from the cards page.
- **A team does not show.** Press *remove* on its row. If it was an Impostor or the Detective the console says its zone is a seat short: assign roles again (this reshuffles everybody, so do it before cards and the sealed list are handed out), or play on.
- **The headcount changes a lot.** Use *Preview the split* to see zone sizes for other zone and Impostor counts before assigning. More than five zones needs more moderators: zone N signs in as `modN` (all eight accounts exist; their passwords are in `data/secrets.json`).

## 5. Who does what inside a round

**MC.** No screen shows points before the finale, by design (decision 45). Only the admin account can start a round, so give the admin the cue. At the start of rounds 2 to 5 press *Announce chaos card* and read it. Announce time calls from the
projector. After round 5 start the reveal wall. Use *Announcement* for anything that must show on every screen.

**Moderators (one per zone, not playing).** Read `/mod`.
- 20:00 the clue draft appears: *Approve* or *Reroll wording* (it auto-approves at 22:00). Read it aloud at 22:00.
- A **wildcard** appears already vetted (whitelisted files, under 15 changed lines, no `os`/`subprocess`/`socket`, tests still run, with a detectable effect). Approve it for the next drop or reject it.
- **Patch conflicts**: a laptop that cannot apply a patch is listed; a volunteer applies the saved patch by hand (`.ship/conflicts/`). Then press *Volunteer applied it*: only from then on can the team earn points for repairing it.
- 29:00 the tally is shown. Confirm the ejection (it auto-confirms at 30:00). The ejected team's role is revealed on every zone screen.
- Screen ghost whispers (publish anonymously or reject). Log disputes. Never say a role aloud.

**Admin (head game master).** `/admin`: start rounds, pause the clock for a technical fault, correct a team (name, or a new PIN if one leaks: paste its full row again), adjust scores with a reason.

**Judges.** Score adjustments (strategy up to 10 per game), override a flaky hidden test with a logged reason, accept a late upload or re-score one the sandbox crashed on (both under *Disputes and late uploads*), rule on disputes from the audit log in the first minutes of the next round. The ruling is final. Review every submission under *flagged for judges* before prizes, and rule on any prize marked *tie: judges decide* in the Prize preview before the reveal wall starts. The Prize preview is on the **admin's** screen only, so sit with the admin for this; the uploaded files are in the data folder, `submissions/R<round>/<team>/`.

## 6. Risks and rehearsed fallbacks

| Risk | Prevention | Fallback |
| --- | --- | --- |
| Network drops | Wired LAN, wired server; `ship` queues and retries uploads | Paper ballots, USB release zips, MC keeps time by voice |
| Server crash | Run under systemd (Linux) or NSSM (Windows) for auto-restart; backup every 60 s to the standby | On the standby: `python -m amongus recover`, then `serve`, as in *Failover in detail* below. Never start a server on the backup folder itself: that opens a new, empty event. Rehearsed in under 3 minutes |
| Patch will not apply | Verified on 10 edited copies per round (`challenge.verify`) | A volunteer applies it by hand; the sabotage still counts |
| Flaky hidden test | Each submission runs three times and the median counts | Judges override that test with a logged reason |
| Role leak | Hold-to-reveal, roles never in a team's state payload, moderators not playing, sealed backup list | Judges void role-based points for the affected team |
| Cheating (AI, phones, help) | Locked VS Code profile (`ship doctor` checks it), no internet, phones pocketed, patrols, `ship` events in the audit log, flagged submissions | Published ladder: warning, 20-point penalty, disqualification |
| Uneven skill | Skill-balanced zones, tiered bugs, Hint Tokens | Moderator gives a free hint at minute 10 of round 1 |
| Time overrun | Hard stops, auto-submit, 3h 30m booking | Trim the clue reveal to 2 minutes in rounds 4 and 5 (use *Pause clock* only for a technical fault) |
| Game artwork and audio | The interface uses original crew icons; no game assets are included | Retitle posters with a subtitle |

**Failover in detail.** The server publishes `event-latest.sqlite` about every 60 seconds to `data/backups/` and to
`AMONGUS_STANDBY_DIR` when configured. The backup contains the clock, saved workspaces and any archives still needed
for scoring or a late-upload ruling. Keep it private.

1. Stop the primary or confirm it is offline. Keep its data for review.
2. Run one server per data folder: a second one on the same folder refuses to start. On the standby, use the same content pack and the separately protected `secrets.json` from the primary. Choose a
   new data directory whose parent already exists.
3. Prepare and start the copy.

   ```bash
   python -m amongus recover --backup /mnt/standby/event-latest.sqlite \
     --secrets /secure/amongus/secrets.json --pack /secure/private-pack --data /event/recovered
   AMONGUS_RUNNER=docker python -m amongus serve --data /event/recovered --pack /secure/private-pack
   ```

4. Restore the venue's normal URL and ask teams and staff to sign in. On a laptop that uses `ship`, run `python ship.py login` again: a
   `ship watch` that is still running picks up the new sign-in. The recovered round is paused at the time of
   the backup, or at its original pause point. Check workspaces and pending scores in the admin console before
   resuming the clock. Confirm with teams whether they made edits after the last backup.

Keep original scored archives on separate storage if judges need the raw submissions. The recovery command restores
pending and late uploads and all recorded scores. `--keep-sessions` can retain unexpired sessions for an isolated
rehearsal. Use the default sign-in requirement for a real failover because the last backup may predate a revocation.

## 6b. Teams that code in the browser

A team can work on its own laptop with the `ship` client (sections above) **or in the browser**: on the Mission screen, *Start coding*
opens the team's own copy of Orbit Mart on the server. Both are first-class; a team chooses per round, and a moderator sees which in the
Roster (a *browser* chip).

| Question | Answer |
| --- | --- |
| Which language? | Python, Java, C++ or C, picked on *Start coding*. A team can switch until its first save in a round; the default is the language it used last. Both are scored against the same tests |
| What does the team see? | Five files, a Python or Java editor, the visible tests with the reason each one fails, **Run code**, **Submit fix** |
| Where does Run code run? | Python: in the team's own browser (real pytest on Pyodide), cached after the first load, no internet needed. Java, C++ and C: on the game server, in the Docker sandbox, visible tests only, one saved revision per team at a time. The portal follows queue progress automatically. Scored submissions take priority over waiting builds |
| Where is the score decided? | Exactly as for a laptop: the hidden tests, in the scorer's sandbox. **Use `AMONGUS_RUNNER=docker`.** The visible-test results are a hint |
| How does sabotage reach them? | The server applies the released patch to the team's files with `git apply --3way`, the same rule as `ship watch`. The page shows the diff and marks the patched line. A conflict is listed to the moderator like a laptop's (*apply it by hand*) |
| Upload at 22:00? | The server uploads every browser workspace 3 seconds after the hard stop. Nobody has to press Submit. Edits are locked at 22:00 (a 3-second grace for an autosave already on its way). A laptop's upload counts as on time until 23:00, so moderators call hands off at 22:00 |
| Revert Token? | Restores the file in the workspace at once (a laptop team runs `ship revert`) |
| A team switches client mid-round? | Opening the workspace moves that round's patches to it, and re-delivers any a laptop already took, so changing client is no escape. `ship watch` then receives nothing |
| Readiness (*Laptops ready*) | A browser that can run Python reports ready; a laptop's own `ship doctor` always outranks that report |
| Two teammates at once? | Allowed. Every save carries the version it started from; a stale save is refused with the current copy and nothing is overwritten |

**Java, C++ and C need the sandbox image on the venue laptop.** The JDK, gcc and g++ are inside it, so nothing else is installed. Rebuild it after pulling:
`docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .` and check with `python -m pytest server/tests/test_sandbox.py -rs` (a skipped test means the image was not found).
Java, C++ and C Run code is the heaviest load of the event: give the sandbox machine 8 or more cores if most teams may pick Java (README, *Sizing*).
A lite or public showcase never runs code, so Java teams there can edit but not run. Wildcard (free-form Python) sabotage is marked
*skipped* for a Java, C++ or C workspace, and those teams are not counted as its crew.

**Rehearse first.** `python -m amongus rehearse --teams 12` starts a real event with no bots (teams T01 to T12, PINs 1001 to 1012, roles
sealed, round 1 running) and writes who is who to `data/rehearsal.json`. Use it for the dress rehearsal on the venue network, with
`AMONGUS_RUNNER=docker`. `python -m sim.portal_load --url http://SERVER:8000 --teams 70` now also makes every team save to a browser workspace.

**Rehearse compiled languages on the event machine.** After building the sandbox image, run
`python -m pytest -s server/tests/test_sandbox.py -k compile_burst_for_170_players` on a separate copy before the event.
Allow up to 15 minutes. A skip means the compiler image is unavailable. Check the "Compile rehearsal" lines.
The first wave uses 170 logins on three shared releases. The second submits 85 distinct Java, C++ and C builds.
A final phase sends a scored submission during two active visible builds and checks that the next compile waits until
scoring finishes. The test uses synthetic accounts in one process. Rehearse the venue network and a complete simultaneous
round submission on the event hardware.

Players press **Run code** once and follow the queue status in Mission. Teammates testing the same saved revision share
a ticket. Editing marks that result out of date. The admin console shows active slots and compiler demand.
Set `AMONGUS_COMPILE_WORKERS` to tune visible builds and `AMONGUS_WORKERS` to tune scoring. With neither set,
the compiler budget uses CPU affinity and container limits, reserves a logical CPU when possible and budgets up to
half the available RAM for compilation. The compiler setting takes precedence over the shared worker setting.
Restart the event server after changing these settings and compare on the same hardware with the same workload.

**Never put the local runner on a public address.** It is not a security boundary: whoever can submit code can run Python on that machine.
A public host (`AMONGUS_PUBLIC=1`) therefore takes no uploads with the local runner unless you set `AMONGUS_UPLOADS=1`
knowingly. Keep registration by invitation with `AMONGUS_REGISTRATION_CODE` (the form then asks for it). A free host that sleeps loses its
database each time: it can show the product, it cannot hold an event.

## 7. Penalty ladder and disputes

Warning, then a 20-point penalty (judges: *Score adjustment*, kind *Penalty*), then disqualification. To disqualify a team, or to take out one that has gone home, the admin presses *withdraw*
on its row in `/admin` and gives the reason. From that round it cannot sign in, vote, score or win; finished rounds stay in the ledger. *Reinstate* undoes it, but the team signs in again and
any sabotage it had queued is gone.
A team tells
its moderator; the moderator logs it in `/mod`; the judges rule from the audit log in the first minutes of the next
round. The ruling is final.

## 8. Pre-flight checklist (print this)

- [ ] Every team laptop (60 to 70) passes `ship doctor`; spares are labelled
- [ ] Server, standby and router on separate power
- [ ] Every patch re-verified against the frozen releases (`python -m challenge.verify --pack /path/to/private-pack`)
- [ ] Both load scripts pass at the real team count
- [ ] Standby failover rehearsed in under 3 minutes
- [ ] Role list sealed with the head game master; a second sealed copy with a judge
- [ ] Paper ballots, spare team cards and printed timers ready
- [ ] Moderators briefed: no role talk, clue approval, conflicts, ejection confirm
- [ ] MC script with chaos cards and reveal order
- [ ] Prize cash and certificates ready
