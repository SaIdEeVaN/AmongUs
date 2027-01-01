# Next Steps Roadmap — AmongUs Live

*Last updated: 2027-01-01 (`main` @ `8637d1c`)*

## Current `main` Status (`8637d1c`)
- **All prior PRs merged (PRs #11, #12, #13, #14, #16, #17):**
  - PR #11 (`15e5be4`) — Sabotage eligibility & strict diff header validation
  - PR #12 (`d5b8fcb`) — Comms Down, reactor count, paused-clock check, buzzer huddle fixes
  - PR #13 (`8873a0d`) — Shyam's frontend visual assets & pages
  - PR #17 (`f110abc`) — Shyam's full live-event frontend integration (`src/` + Pyodide + Projector/Mod/Admin/Security) + `test_cascade.py` fix (`50ef6bb`)
  - PR #14 (`a223717`) — Lavanya's Orbit Mart challenge content (`challenge/`, `pack/`)
  - PR #16 (`7317a88`) — Priyadharshini's work isolated cleanly inside `member 8/` (Shyam's frontend untouched)
- **`portal/` officially retired (`4a68586`):**
  - `.github/workflows/ci.yml` updated (`054b228`, **10/10 passed** on `53180098106`)
  - Root `package.json`, `server/amongus/main.py` (`AMONGUS_UI=dist`), `deploy/Dockerfile` (Node 22 multi-stage build), `.dockerignore` (`d88b3a9`), and root `e2e/queue.test.mjs` + `e2e/drafts.test.mjs` (`834f258`) all switched to **Shyam's `src/` frontend**.
- **Secrets hardening (`a18c9be`, CI `53182377814` 10/10 green):** `load_secrets()` in `server/amongus/main.py` fails closed on permission-hardening `OSError` during live (`demo=False`) startups, with regression test `test_load_secrets_fails_closed_on_permission_error`.
- **Windows installer hardening (`8446315`, CI `53183707885` 10/10 green):** Added `-ServiceAccount` / `-ServicePassword` (non-LocalSystem, password never logged), `-LockPermissions` (`icacls /inheritance:r` on `DataDir` & `LogDir`), and safe `docker image inspect amongus-sandbox` pre-check in `deploy/windows/install-amongus-service.ps1` + `deploy/windows/README.md`.
- **Docs drift fix (`8637d1c`, CI `53184592929` 10/10 green):** Removed obsolete Detective role mentions from `docs/RUNBOOK.md`.
- **Live deployments:** Both **Vercel** (`https://amongus-titanium.vercel.app/`) and **Railway** (`https://amongus-server-production.up.railway.app/`) serve Shyam's frontend (`<title>AMONG US — Code. Confuse. Detect. Dominate.</title>`) with **`HTTP 200`**.

---

## Status of Your 7 Pre-Event Readiness Items

| # | Item | Status | Notes |
| --- | --- | --- | --- |
| 1 | **Windows service security** | **Script hardened (`8446315`) / needs Windows test** | `install-amongus-service.ps1` now supports `-ServiceAccount`, `-ServicePassword`, and `-LockPermissions`. Run `-DryRun` and live install on the actual Windows event machine (`pwsh` unavailable in Linux VM). |
| 2 | **Docker sandbox access** | **CI verified / PR #18 in review** | Verified in GitHub CI (`docker sandbox` job + `AMONGUS_NO_SKIPS=1`). PR #18 proposes non-root sandbox user + hardened Docker flags (needs fixes for merge conflict + stdout spoofing before merge). |
| 3 | **Secrets protection** | **Fixed in repo (`a18c9be`)** | `load_secrets()` fails closed on `OSError` when `demo=False` (tested in `test_database_hardening.py`). Still replace public sample `pack/` with a private event pack and rotate staff passwords before event day. |
| 4 | **Backup & recovery** | **Scripts ready / needs live drill** | `ops/sync_usb_backup.py`, `ops/failover.py`, and `ops/rehearse_failover.py` are tested (`test_ops_*.py`, `test_recovery.py`). Run a real backup + restore drill on the event machine. |
| 5 | **Network security** | **Needs event host** | Configure firewall, HTTPS/TLS, and restricted admin access on the event server / LAN router. |
| 6 | **Deployment testing** | **Needs event host** | Test install, restart, and recovery on the actual event server (single persistent VM, 1 worker, Docker Engine). |
| 7 | **Final regression** | **Repo verified** | All `main` CI runs (`53182377814`, `53183707885`, `53184592929`) passed **10/10**; re-run 170-player load test on the actual event server. |

---

## Optional Follow-ups
- **PR #18 (`mohnish-production-security`):** Do **not** merge as-is — resolve `main.py` conflict (duplicate `app_from_env`), replace spoofable stdout delimiters (`__AMONGUS_JUNIT__` / `__AMONGUS_RESULTS__`) and remove `hostile.txt` leak in `sandbox.py`, and confirm `langs.py` signatures match `out=`.
- **Priyadharshini's printables (`member 8/src/modules/printables/`):** Port only if needed on the main site.
- **`member6/`:** Run `member6/tests/` on an internet-connected machine, or archive `member6/`.
- **Non-blocking warning:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` during `pytest`.
