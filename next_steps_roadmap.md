# Next Steps Roadmap — AmongUs Live

*Last updated: 2027-01-01 (`main` @ `a18c9be`)*

## Current `main` Status (`a18c9be`)
- **All PRs merged & zero open PRs:**
  - PR #11 (`15e5be4`) — Sabotage eligibility & strict diff header validation
  - PR #12 (`d5b8fcb`) — Comms Down, reactor count, paused-clock check, buzzer huddle fixes
  - PR #13 (`8873a0d`) — Shyam's frontend visual assets & pages
  - PR #17 (`f110abc`) — Shyam's full live-event frontend integration (`src/` + Pyodide + Projector/Mod/Admin/Security) + `test_cascade.py` fix (`50ef6bb`)
  - PR #14 (`a223717`) — Lavanya's Orbit Mart challenge content (`challenge/`, `pack/`)
  - PR #16 (`7317a88`) — Priyadharshini's work isolated cleanly inside `member 8/` (Shyam's frontend untouched)
- **`portal/` officially retired (`4a68586`):**
  - `.github/workflows/ci.yml` updated (`054b228`, **10/10 passed** on `53180098106`)
  - Root `package.json`, `server/amongus/main.py` (`AMONGUS_UI=dist`), `deploy/Dockerfile` (Node 22 multi-stage build), `.dockerignore` (`d88b3a9`), and root `e2e/queue.test.mjs` + `e2e/drafts.test.mjs` (`834f258`) all switched to **Shyam's `src/` frontend**.
- **Secrets hardening (`a18c9be`):** `load_secrets()` in `server/amongus/main.py` now **fails closed** (`OSError` raised) on permission-hardening failures during live (`demo=False`) startups, with regression test `test_load_secrets_fails_closed_on_permission_error`.
- **Live deployments:** Both **Vercel** (`https://amongus-titanium.vercel.app/`) and **Railway** (`https://amongus-server-production.up.railway.app/`) serve Shyam's frontend (`<title>AMONG US — Code. Confuse. Detect. Dominate.</title>`) with **`HTTP 200`**.

---

## Status of Your 7 Pre-Event Readiness Items

| # | Item | Status | Notes |
| --- | --- | --- | --- |
| 1 | **Windows service security** | **Needs event machine** | `deploy/windows/install-amongus-service.ps1` exists, but you still need to configure a dedicated service account and lock folder ACLs on the actual Windows host (or run on a Linux VM with systemd). |
| 2 | **Docker sandbox access** | **CI verified / needs event host** | Verified in GitHub CI (`docker sandbox` job + `AMONGUS_NO_SKIPS=1`). Must still verify `AMONGUS_RUNNER=docker` on the actual event server. |
| 3 | **Secrets protection** | **Fixed in repo (`a18c9be`)** | `load_secrets()` now fails closed on `OSError` when `demo=False` (tested in `test_database_hardening.py`). Still replace public sample `pack/` with a private event pack and rotate staff passwords before event day. |
| 4 | **Backup & recovery** | **Scripts ready / needs live drill** | `ops/sync_usb_backup.py`, `ops/failover.py`, and `ops/rehearse_failover.py` are tested (`test_ops_*.py`, `test_recovery.py`). Run a real backup + restore drill on the event machine. |
| 5 | **Network security** | **Needs event host** | Configure firewall, HTTPS/TLS, and restricted admin access on the event server / LAN router. |
| 6 | **Deployment testing** | **Needs event host** | Test install, restart, and recovery on the actual event server (single persistent VM, 1 worker, Docker Engine). |
| 7 | **Final regression** | **Repo verified** | `test_database_hardening` (7/7), `test_audit_chain`, `test_recovery`, `test_static`, `test_security`, `test_ops_*`, and root `npm test` (16/16) all green; re-run 170-player load test on the actual event server. |

---

## Optional Follow-ups
- **Priyadharshini's printables (`member 8/src/modules/printables/`):** `Certificates.jsx`, `PaperBallots.jsx`, `ModeratorScript.jsx`, and `LeanStackCountdown.jsx` depend on `member 8/`'s own `mockData`/`EventContext`/`HudPanel` components. Port them cleanly into `src/` only if you need them on the main site.
- **`member6/`:** Run `member6/tests/` on an internet-connected machine, or archive `member6/` once nothing else needs porting.
- **Non-blocking warning:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` during `pytest`.
