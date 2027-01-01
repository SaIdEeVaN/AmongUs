# Pre-Event Prerequisites & Checklist — AmongUs Live

*Saved on standalone `to-do-list` branch (excluded from `main`'s auto-sync).*

Complete every section below **before event day** so the live run goes smoothly without surprises.

---

## 1. Server, Runner & Docker Environment

- [ ] **Always use Docker scoring for the live event:**
  - Linux server env: `AMONGUS_RUNNER=docker`
  - Windows service script (`deploy/windows/install-amongus-service.ps1`): **`-Runner docker`** (default)
  - **Never use `local`** for a live event (no sandbox isolation — participants could execute arbitrary code on the host).
  - **Never use `lite`** for a real event (does not score submitted code).
- [ ] **Pick the right Docker runtime:**
  - **Linux server (AWS EC2 / Azure VM / Linux laptop):** Install **Docker Engine** (`docker.io` / `docker-ce`), enable on boot (`sudo systemctl enable --now docker`), and add the app user to the `docker` group (`sudo usermod -aG docker amongus`).
  - **Windows event laptop (or local fallback):** Install **Docker Desktop** with the **WSL 2** backend and enable auto-start on sign-in.
- [ ] **Build or load the sandbox image ahead of time:**
  ```bash
  docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox:latest .
  docker image inspect amongus-sandbox:latest
  ```
  *(On an offline Windows laptop, save/load it from USB via `docker load -i amongus-sandbox.tar`.)*
- [ ] **Single-process rule:** Run **exactly 1 VM / 1 worker** (no serverless, no autoscaling, no multi-replica — single-writer SQLite + one clock loop + one WebSocket hub).
- [ ] **Verify health & readiness after startup:**
  - `/api/health` returns HTTP `200` with `"runner":"docker"`.
  - `/api/ready` returns HTTP `200` (`journal_mode: wal`, `foreign_keys: true`, quick-check passing).

---

## 2. Cloud Hosting, Quotas & Cost Guards

- [ ] **Primary (AWS Mumbai `ap-south-1`, ₹15,000 credits):** `c6i.2xlarge` (8 vCPU / 16 GB) or `m6i.2xlarge` (8 vCPU / 32 GB) running Ubuntu 24.04.
- [ ] **Standby (Azure Central India, ₹9,000+ credits):** Keep untouched as disaster-recovery target (never run both simultaneously against separate SQLite DBs).
- [ ] **Check vCPU quotas** in your target region **2–3 days before the event**.
- [ ] **Set billing/budget alerts** immediately (AWS Billing Alarm / Azure Budget Alert).
- [ ] **Stop / Deallocate when idle:** Always **Stop (EC2)** or **Stop (Deallocate) (Azure)** in the cloud console after rehearsal — OS `shutdown` inside Ubuntu still bills on Azure.

---

## 3. Networking, TLS & Firewall

- [ ] Put **Caddy or Nginx** in front of `127.0.0.1:8000` with:
  - HTTPS / TLS enabled
  - WebSocket upgrade headers preserved
  - Single trusted `X-Forwarded-For` hop + `AMONGUS_TRUST_PROXY=1`
- [ ] **Keep port `8000` closed** in the firewall / Security Group / NSG. Open only `22` (key-only SSH), `80`, and `443`.
- [ ] **Campus Wi-Fi NAT check:** 150 students on one college IP share one NAT address — confirm `AMONGUS_WS_PER_IP` (default `250`) and per-IP rate limits in `guard.py` accommodate all players + stale tabs.

---

## 4. Storage, Backups & Failover

- [ ] Provision a **64–128 GB SSD** for `/var/lib/amongus` and Docker data (default 30 GB OS disk can fill up mid-event).
- [ ] Configure **independent off-host backups** (e.g., encrypted S3 bucket on AWS, or USB drive via `ops/sync_usb_backup.py` every 60s on LAN).
- [ ] Run a **timed failover rehearsal** using `ops/rehearse_failover.py` and verify `ops/failover.py` restores cleanly onto a standby.
- [ ] Keep a **local laptop + Docker LAN backup plan** ready in case campus internet or cloud has an outage.

---

## 5. Security & Private Content Pack

- [ ] Replace the **public GitHub sample `pack/`** with your **private event content pack** (participants can read the public repo's hidden tests and sabotage patches).
- [ ] Verify staff credentials in `secrets.json`, **rotate all staff passwords**, and store an offline copy securely.
- [ ] Never print `secrets.json`, staff passwords, or SSH private keys in logs or chat.
- [ ] Run one **hostile submission test** against the Docker runner to verify network drop (`--network=none`), memory/PID limits, and timeout containment.

---

## 6. App Alignment & Rules Sign-Off

- [ ] Confirm **one frontend source of truth** (`portal/` vs. Shyam's unmerged root `src/` prototype changes) before event day.
- [ ] Keep Vercel pointed at **`Root Directory: portal`, `Build Command: npm run build`, `Output Directory: dist`** so `/api/*` proxies to Railway and SPA routes return `200` (not `404`).
- [ ] Lock down remaining prize/scoring rules (band prize amounts, reactor bonus stacking, etc.) in `docs/DECISIONS.md` / `member6/docs/ambiguities.md`.
- [ ] Decide whether any remaining `member6/` utilities are needed; keep `server/amongus/` as the single authoritative backend.

---

## 7. Participant Laptops, Offline Kits & Rehearsal

- [ ] Pre-build per-round offline release zips with `ops/build_usb_releases.py` (backup in case Wi-Fi drops).
- [ ] Prepare Windows organizer/participant offline setup kit (`ops/setup_laptop_offline.ps1`, `nssm.exe` if using Windows service, `ops/collect_doctor.py`).
- [ ] Distribute the **locked VS Code profile** (`docs/member4/VSCODE_PROFILE.md` / `docs/member4/vscode-profile-settings.json`).
- [ ] Review **LAN IP plan** (`docs/member4/LAN_CONFIG.md`) and **Discord setup** (`docs/member4/DISCORD_SETUP.md`).
- [ ] **2–3 days before event:** Run a full **150-player burst rehearsal** (real Docker runner + simultaneous Java, C++, C, and Python submissions) on the exact event VM/laptop to measure real deadline queue times.
- [ ] Verify every team can register, log in, edit code, receive a sabotage patch, submit, and see results on a desktop and phone width.
- [ ] Stop (Deallocate) the cloud VM after rehearsal and bring it back up 1–2 hours before event start for final pre-flight checks.
