# Next Steps Roadmap — AmongUs Live

*Last updated: 2027-01-01 (`main` @ `2b73e91`)*

## Current `main` Status (`2b73e91`)
- **All PRs merged & zero open PRs / zero open issues:**
  - PR #11 (`15e5be4`) — Arunachalam (Member 3): Sabotage eligibility & strict diff header validation
  - PR #12 (`d5b8fcb`) — Mithun (Member 2): Comms Down, reactor count, paused-clock check, buzzer huddle fixes
  - PR #13 (`8873a0d`) — Shyam (Member 7): Frontend visual assets & pages
  - PR #17 (`f110abc`) — Shyam (Member 7): Full live-event frontend integration (`src/` + Pyodide + Projector/Mod/Admin/Security) + `test_cascade.py` fix (`50ef6bb`)
  - PR #14 (`a223717`) — Lavanya (Member 5): Orbit Mart challenge content (`challenge/`, `pack/`)
  - PR #16 (`7317a88`) — Priyadharshini (Member 8): Isolated cleanly inside `member 8/` (Shyam's frontend untouched)
  - PR #18 (`fe01750`, fixed at `aa26d3e`, CI `53187206072` **10/10 passed**) — Mohnish: Non-root Docker `sandbox` user, Windows ACL recovery, explicit error reporting (with spoofable stdout delimiters, `hostile.txt` leak, `/tmp` `exec`, duplicate `app_from_env`, and `Path().resolve()` Linux test bug all fixed before merge)
- **`portal/` officially retired (`4a68586`) & housekeeping cleaned (`2b73e91`):**
  - `.github/workflows/ci.yml` updated (`054b228`)
  - `package.json`, `server/amongus/main.py` (`AMONGUS_UI=dist`), `deploy/Dockerfile`, `.dockerignore` (`d88b3a9`), `e2e/queue.test.mjs` + `e2e/drafts.test.mjs` (`834f258`) all switched to **Shyam's `src/` frontend**
  - `Makefile` (`setup`, `ui`), `README.md`, `server/amongus/views.py`, and `src/mission/results.js` stale `portal/` references fixed (`2b73e91`); local VM `main` synced cleanly to `origin/main`
- **Secrets & Windows hardening:**
  - `load_secrets()` in `server/amongus/main.py` fails closed on `OSError` when `demo=False` (`a18c9be`, CI `53182377814` **10/10 passed**)
  - `deploy/windows/install-amongus-service.ps1` + `README.md` hardened with `-ServiceAccount` / `-ServicePassword`, `-LockPermissions`, and safe Docker image pre-check (`8446315`, CI `53183707885` **10/10 passed**)
  - `docs/RUNBOOK.md` updated to remove obsolete Detective role mentions (`8637d1c`, CI `53184592929` **10/10 passed**)
- **Live deployments:** Both **Vercel** (`https://amongus-titanium.vercel.app/`) and **Railway** (`https://amongus-server-production.up.railway.app/`) serve Shyam's frontend with **`HTTP 200`**.

---

## Status of Your 7 Pre-Event Readiness Items

| # | Item | Status | Notes |
| --- | --- | --- | --- |
| 1 | **Windows service security** | **Script hardened (`8446315`) / needs Windows test** | `install-amongus-service.ps1` supports `-ServiceAccount`, `-ServicePassword`, and `-LockPermissions`. Run `-DryRun` and live install on the actual Windows event machine (`pwsh` unavailable in Linux VM). |
| 2 | **Docker sandbox access** | **Hardened & CI verified (`fe01750`)** | PR #18 merged cleanly with non-root `sandbox` user (`uid 10001`), `--network none`, `--read-only`, `--tmpfs /tmp:rw,size=64m` (no `exec`), Windows ACL recovery, and `AMONGUS_NO_SKIPS=1` passing in CI. Still confirm `AMONGUS_RUNNER=docker` on the actual event host. |
| 3 | **Secrets protection** | **Fixed in repo (`a18c9be`)** | `load_secrets()` fails closed on `OSError` when `demo=False` (tested in `test_database_hardening.py`). Still replace public sample `pack/` with a private event pack and rotate staff passwords before event day. |
| 4 | **Backup & recovery** | **Scripts ready / needs live drill** | `ops/sync_usb_backup.py`, `ops/failover.py`, and `ops/rehearse_failover.py` are tested (`test_ops_*.py`, `test_recovery.py`). Run a real backup + restore drill on the event machine. |
| 5 | **Network security** | **Needs event host** | Configure firewall, HTTPS/TLS, and restricted admin access on the event server / LAN router. |
| 6 | **Deployment testing** | **Needs event host** | Test install, restart, and recovery on the actual event server (single persistent VM, 1 worker, Docker Engine). |
| 7 | **Final regression** | **Repo verified** | All `main` CI runs passed **10/10** (watching `53188413283` for `2b73e91`); re-run 170-player load test and manual click-through on the actual event server. |

---

## Member Contributions Summary

| Member | Branch / PR(s) | Primary Paths | Functionality |
| --- | --- | --- | --- |
| **SaIdEeVaN** (Lead) | `main`, `to-do-list` · PRs #1–#4, #6 | `.github/workflows/`, `vercel.json`, `Makefile`, `deploy/`, `to-do-list` | CI/auto-sync, Vercel/Railway wiring, `portal/` retirement & cutover, secrets/Windows/RUNBOOK hardening, PR merges, ops docs. |
| **Shyam** (`shyamprasadg22`, M7) | `shyam` · PRs #6, #13, #17 | `src/`, `public/`, `server/amongus/security.py`, `sandbox_db.py`, `docs/member-7/` | Live frontend (all pages, Pyodide runner, Projector/Mod/Admin/Security, videos) + live backend security/sandbox DB integration & Detective role removal. |
| **Mohnish** (`mohnishkumarkg`) | `mohnish-*` · PRs #5, #7, #10, #18 | `server/amongus/`, `deploy/cloud/`, `deploy/sandbox.Dockerfile`, `ops/failover.py` | Backend hardening, `file_security.py`, cloud deployment configs, disciplinary escalation, failover `PYTHONPATH` fix, Docker sandbox isolation & ACL recovery. |
| **Gopyraj** (`GOPYRAJ`, M4) | `Gopyraj-member4` · PR #9 | `ops/`, `deploy/windows/`, `docs/member4/`, `server/tests/test_ops_*.py` | Windows NSSM service installer, offline laptop setup, `collect_doctor.py`, USB backup/release/patch scripts, failover rehearsal, Discord/LAN/VS Code docs. |
| **Lavanya** (`lavanyav2025cse-coder`, M5) | `Lavanya-Member5` · PR #14 | `challenge/`, `pack/` | Orbit Mart challenge content: `vet.py`, clues, 5 clean modules, `R1`–`R5` release/ghost zips, workshop zip, `manifest.json`, offline wheels. |
| **Dhayanithi** (`dhayanithimaran007-hub`, M6) | `dhayanithi` · PR #8 | `member6/`, `server/amongus/db.py`, `api.py`, `test_audit_chain.py` | Standalone Member 6 module + SHA-256 hash-chained `audit_log` and `GET /api/admin/audit/verify` ported into live backend. |
| **Priyadharshini** (`priyadharshinit2025ece-boop`, M8) | `Priyadharshini` · PR #16 | `member 8/` | Isolated Member 8 Projector, Moderator & Admin consoles, finale replay/reveal wall, and printables (`Certificates`, `PaperBallots`, `ModeratorScript`, `LeanStackCountdown`). |
| **Mithun** (`mithunjg37`, M2) | `mithun` · PR #12 | `server/amongus/engine.py`, `actions.py`, `workspace.py`, `views.py` | Comms Down server enforcement, paused-clock reactor check, compile queue parking, `DISTINCT team_id` reactor count, overlapping buzzer huddle fix. |
| **Arunachalam** (`arunachalamj2025csecs-cyber`, M3) | `member3-sabotage-clue-engine` · PR #11 | `server/amongus/actions.py`, `server/amongus/rules/vet.py` | Tightened `last_stand.available` eligibility and strict `+++ b/` diff header validation. |

---

## Remaining Non-Blocking Notes
- **Vercel Hobby daily build limit** (`upgradeToPro=build-rate-limit`) resets automatically (~24h); live production is already healthy (`HTTP 200`).
- **Browser smoke test in `ci.yml`** verifies HTTP 200 on key routes + `npm test` (no Playwright click-through on `src/` yet); do a manual click-through before event day.
- **`member6/tests/`** is not run by CI (and PyPI DNS is blocked in this VM); optional unless keeping `member6/`.
- **`StarletteDeprecationWarning`** (`httpx2`) during `pytest` is harmless upstream noise.
