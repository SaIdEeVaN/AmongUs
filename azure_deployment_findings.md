# Azure Deployment Findings & Risk Analysis — AmongUs Live

*Saved on standalone `to-do-list` branch (excluded from `main`'s auto-sync).*

---

## 1. Cost & Credit Breakdown (₹9,000+ Azure Credits)

Approximate Linux on-demand pricing in **Central India** (lowest latency for India):

| VM Size | Specs | Hourly Rate | 24/7 Monthly | ~18–24 hrs (Rehearsal + Event) |
| --- | --- | --- | --- | --- |
| `Standard_D4s_v5` | 4 vCPU, 16 GB RAM | ~$0.202/hr (~₹17–18/hr) | ~₹12,500–₹13,500 | ~₹300–₹450 compute |
| `Standard_D8s_v5` | 8 vCPU, 32 GB RAM | ~$0.404/hr (~₹34–36/hr) | ~₹25,000 | ~₹600–₹850 compute |

Additional fixed/minor costs:
- **Managed SSD disk** (64–128 GB): ~₹400–₹1,000/mo
- **Public IP**: ~₹250–₹300/mo
- **Egress / bandwidth**: minor for event traffic

### Realistic Total Spend
- **Smart usage** (VM on only for rehearsal + event day, ~18–24 hrs total):
  - `D4s_v5`: **~₹800–₹1,500 total** (keeps **₹7,500+**)
  - `D8s_v5`: **~₹1,200–₹2,000 total** (keeps **₹7,000+**)
- **Mistake usage** (left running 24/7):
  - `D4s_v5` wipes out ₹9k+ in **~3 weeks**.
  - `D8s_v5` wipes out ₹9k+ in **~10–11 days**.

> **Important:** Running `sudo shutdown` inside Ubuntu **still bills you** on Azure. Always click **Stop (Deallocate)** in the Azure Portal when done testing.

---

## 2. Final Verdict: Azure vs. AWS

- **Use your existing Azure credits** — don't pay out of pocket for AWS.
- Both Azure VM (`Central India`) and AWS EC2 (`ap-south-1` Mumbai) behave identically for this architecture.
- **Strictly use one persistent Linux VM (Ubuntu 24.04)** following `deploy/cloud/README.md` on `main`.
- **Never use** Azure App Service, Azure Container Apps, AKS, Azure Functions, AWS Lambda, or autoscaling — the backend is a **single-writer SQLite** process with one clock loop, one scoring queue, and one WebSocket hub.

---

## 3. 150-Player Load & Compiling Analysis

| Workload | Where it runs | Impact on VM |
| --- | --- | --- |
| Portal / WebSockets / live updates | FastAPI server | Low — `170-player load smoke` already proves this is light |
| Python visible tests | Student browser (Pyodide) | Zero server load |
| Python hidden tests | Server Docker sandbox | Moderate burst load |
| Java / C++ / C compile + score | Server Docker sandbox | **Main bottleneck** at deadline spikes |

- When 150 players hit **Submit** simultaneously (e.g., right before the 22:00 hard stop), `server/amongus/` **won't crash** — it buffers jobs in its bounded scoring/compile queue.
- **`Standard_D4s_v5` (4 vCPU / 16 GB):** Good for rehearsal and normal play; expect **15–60s+ queue waits** during heavy deadline bursts.
- **`Standard_D8s_v5` (8 vCPU / 32 GB):** Recommended sweet spot for a live 150-player event — faster burst drain and comfortable RAM headroom for concurrent 256 MB Docker containers.

---

## 4. Using an AI Agent with an Azure Connector

### What it *can* automate
- Provision the Ubuntu 24.04 VM (`D8s_v5` or `D4s_v5`), Managed Disk, Public IP, and NSG rules.
- Install Docker Engine, Python venv, build `deploy/sandbox.Dockerfile` (`amongus-sandbox`), configure Caddy/Nginx (HTTPS + WebSocket upgrades + `X-Forwarded-For`), and install `amongus.service`.
- Set up off-host backup storage and verify `/api/ready`.

### What it *cannot* bypass
- Azure student/free-tier vCPU quota limits (often capped at 4 vCPUs per region).
- The single-VM, single-worker architecture requirement.
- Replacing the public sample `pack/` with a private event pack, rotating staff credentials, or resolving the frontend split (`portal/` vs. root `src/` prototype).

### Exact prompt to give the Azure-connected agent
> Deploy this repo to **one Ubuntu 24.04 Azure VM** in `Central India` following `deploy/cloud/README.md` strictly (single worker, persistent Managed Disk at `/var/lib/amongus`, Docker Engine for `amongus-sandbox`, Caddy/Nginx TLS with WebSocket upgrade, off-host backup). Do **not** use App Service, Container Apps, AKS, Functions, or autoscaling.

---

## 5. Catches & Worst-Case Scenarios

1. **Silent credit burn (most common):** Forgetting to **Stop (Deallocate)** the VM in Azure Portal after setup/rehearsal.
2. **Wrong `AMONGUS_RUNNER` in `.env` (critical security/scoring risk):**
   - `lite` → runs no submitted code (nothing gets scored).
   - `local` → **unsafe for live events**; any team can execute arbitrary code directly on your Azure VM and probe files, env vars, or Azure Instance Metadata Service (`169.254.169.254`).
   - Must be **`AMONGUS_RUNNER=docker`** (verify `"runner":"docker"` in `/api/health`).
3. **Single point of failure & disk full:** Because there is only 1 VM, an OOM crash, reboot, or full OS disk (default Ubuntu disk is often `30 GB`) from Docker images/logs/submissions freezes the whole event until restored from off-host backup.
4. **Wrong Azure service:** Deploying to App Service, Container Apps, AKS, or multi-replica setups splits the round clock and risks SQLite corruption/lost writes.
5. **College Wi-Fi NAT / reverse-proxy misconfig:** All 150 students on campus Wi-Fi may share **1 public IP**.
   - Ensure Caddy/Nginx passes `X-Forwarded-For` cleanly with `AMONGUS_TRUST_PROXY=1`.
   - Keep `AMONGUS_WS_PER_IP` high enough (`250` default fits 150 players; watch stale tabs).
   - Keep port `8000` **closed** in the NSG; allow only `22` (key-only SSH), `80`, and `443`.
6. **Event-morning quota / capacity block:** Upgrading `D4s_v5` → `D8s_v5` on event morning in `Central India` can fail due to a 4-vCPU quota cap or temporary regional capacity shortage.
7. **Public `pack/` & secret leaks:**
   - Do **not** deploy the public GitHub sample `pack/` for the real event — participants can read hidden tests and sabotage patches.
   - Never let an AI print `secrets.json`, staff passwords, or SSH private keys into chat logs.

---

## 6. Pre-Event Safety Checklist

- [ ] Set **Azure Budget Alerts** (e.g., ₹1,500 and ₹4,000) immediately upon creating resources.
- [ ] Check vCPU quota in `Central India` **days before the event** if targeting `Standard_D8s_v5`.
- [ ] Resize OS/data disk generously (`64–128 GB` SSD) so Docker layers + submissions never fill disk.
- [ ] Confirm `/api/ready` returns HTTP `200` (WAL, foreign keys, passing SQLite quick-check).
- [ ] Confirm `/api/health` shows `"runner":"docker"` and run a hostile-submission isolation test.
- [ ] Verify NSG keeps port `8000` closed (`22` key-only, `80`, `443` only).
- [ ] Replace sample `pack/` with private event pack and rotate staff credentials.
- [ ] Run a **150-player burst rehearsal** (real Docker runner + simultaneous Java/C++/Python submits) 2–3 days before the event, then **Stop (Deallocate)** the VM until event day.
- [ ] Drill restoring from off-host backup to a fresh VM once.
- [ ] Keep a **local laptop + Docker LAN backup plan** ready in case campus internet or Azure hiccups.

---

## 7. AWS Credits Update (₹15,000 AWS + ₹9,000+ Azure = ~₹24,000+ Total)

Approximate Linux on-demand pricing in **AWS Mumbai (`ap-south-1`)**:

| Instance | Specs | Hourly Rate | ~20 hrs (Rehearsal + Event) | 24/7 Monthly |
| --- | --- | --- | --- | --- |
| `m6i.xlarge` | 4 vCPU, 16 GB RAM | ~₹16/hr | ~₹320 | ~₹11,700 |
| `c6i.2xlarge` | 8 vCPU, 16 GB RAM *(compute-optimized)* | ~\$0.34/hr (~₹29–30/hr) | ~₹600 | ~₹21,500 |
| `m6i.2xlarge` | 8 vCPU, 32 GB RAM | ~\$0.404/hr (~₹34–36/hr) | ~₹700 | ~₹25,000 |

*(Plus small EBS SSD + Elastic IP + light egress — realistic total for rehearsal + event day is **~₹1,000–₹1,800**.)*

### Updated Primary + Standby Verdict
- **Primary (AWS `ap-south-1` Mumbai, ₹15,000 credits):**
  - Pick **`c6i.2xlarge` (8 vCPU / 16 GB)** for fast Java/C++/C compile bursts, or **`m6i.2xlarge`** for extra 32 GB RAM headroom.
  - Store encrypted off-host backups in **S3**.
  - **Stop** the EC2 instance in the AWS Console when idle (not just OS shutdown).
  - Set an **AWS Billing Alarm** immediately and verify `c6i`/`m6i` vCPU quota in `ap-south-1` days before event day.
  - Keep Security Group port **`8000` closed** (`22` key-only, `80`, `443` only).
- **Standby (Azure `Central India`, ₹9,000+ untouched):**
  - Do **not** run both clouds simultaneously against separate SQLite databases.
  - Keep Azure strictly as a disaster-recovery target — spin up and restore from S3 backup only if AWS hits a regional/account/quota outage.

