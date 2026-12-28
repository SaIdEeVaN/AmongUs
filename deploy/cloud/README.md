# Cloud deployment (single authoritative Python server)

## Important topology constraint

The event engine is deliberately a **single-writer process**: one clock loop, one scoring queue, one WebSocket hub and one SQLite database. Do not run multiple Uvicorn/Gunicorn workers, replicas, autoscaling instances, serverless functions, or put SQLite on NFS/object storage. Those configurations can split the clock, duplicate phase transitions, or corrupt/lose writes. Cloud hosting here means one persistent Linux VM with a durable block volume, TLS reverse proxy, and an independent backup target. Scale the VM vertically and tune the bounded scoring/compile queues; do not horizontally scale this process.

For true multi-instance horizontal scaling, the architecture must first migrate to a network database (e.g. PostgreSQL), distributed job queue, shared session store, and leader election for the event clock. That is a separate, tested migration—not a deployment toggle.

## Provisioning requirements

- One Linux VM, initially 4 vCPU / 8 GB RAM for rehearsal; size from measured scoring and compiler workload.
- Persistent block volume mounted at `/var/lib/amongus` (ext4 or xfs; not NFS).
- Docker Engine installed and enabled. The application user must be able to invoke Docker because the sandbox runner starts isolated containers. Treat Docker-group membership as root-equivalent access.
- TLS reverse proxy (Caddy or nginx) terminating HTTPS and forwarding to `127.0.0.1:8000`; preserve WebSocket upgrades and write exactly one trusted `X-Forwarded-For` hop.
- Independent off-host backups mounted at `/mnt/standby/amongus` (or another durable target). A second directory on the same VM/disk is not disaster recovery.
- Private, event-specific content pack in `/opt/amongus/pack`; do not deploy the sample pack for a real event.

## Install

1. Create a dedicated `amongus` OS account and persistent directories; clone the approved release into `/opt/amongus`.
2. Install Python 3.11+, Git, Docker Engine, and build tools required by the sandbox image.
3. Create `/opt/amongus/.venv`; run `pip install -e '.[dev]'` (or install runtime dependencies plus the pinned production lock file).
4. Build and verify the sandbox image from the same release: `docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox:latest .` then `docker image inspect amongus-sandbox:latest`.
5. Mount the independent backup volume at `/mnt/standby`, create `/mnt/standby/amongus`, then copy `amongus.env.example` to `/etc/amongus/amongus.env`; set ownership `root:amongus` and mode `0640`. Set the app data path to the mounted persistent volume. Configure the reverse proxy and TLS before exposing the VM.
6. Install `amongus.service` into `/etc/systemd/system/`, enable it, then start it. It runs exactly one process and restarts after an unclean exit.
7. Probe `https://EVENT_HOST/api/ready`. It must return HTTP 200 with WAL, foreign keys enabled, and a passing SQLite quick-check. `/api/health` is liveness, not readiness.
8. Verify staff credentials from the owner-only `secrets.json`, immediately rotate them through the staff account workflow, and store a sealed offline copy. Do not print credentials into CI logs.

## Operational rules

- Keep the event database, secrets file, submissions and backups on durable storage with restrictive permissions. The service uses `synchronous=FULL` in cloud mode.
- Keep one app instance and one worker. Do not let a platform autoscaler create a second copy.
- Ensure the reverse proxy is the only network path to port 8000; firewall the app port and SSH appropriately.
- Configure off-host encrypted backups and monitor backup age. Practice restoring to a fresh VM with the same release, content pack and secrets file before event day.
- Monitor `/api/ready`, process restarts, disk free space, memory, CPU, Docker availability, pending scoring queue, and last successful off-host backup.
- Run the 170-player / portal-load rehearsal from the repository runbook against the actual VM size. The local test suite is not a substitute for this.
- A restart is not automatic failover. On VM loss, fence/stop the old primary, restore the newest verified backup and matching secrets/pack on the standby, then point the proxy/DNS at the recovered instance. Never run primary and standby simultaneously against separate SQLite copies.

## Rollback

Keep the previous application release and sandbox image. Stop the service before switching code or restoring data. Back up the current data directory, deploy the previous tested release, run `/api/ready`, then resume the event only after an organizer verifies the clock and latest audit entries.
