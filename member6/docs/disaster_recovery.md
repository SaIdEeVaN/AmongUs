# Disaster Recovery & Failover Runbook — Among Us Live (Member 6)

Target recovery objectives for live events (75 teams / 150 connections):
- **RPO (Recovery Point Objective):** `<= 60 s` (online SQLite WAL backup cadence)
- **RTO (Recovery Time Objective):** `< 3 min` (standby host startup from latest verified snapshot)

## 1. Automated Online Backups (SQLite WAL)
Use `amongus_m6.db.backup.backup_sqlite_database()` — it invokes SQLite's online `Connection.backup()` API so live readers/writers are never blocked or corrupted, runs `PRAGMA integrity_check` before atomic rename (`0600`), writes a `.sha256` sidecar, and prunes old snapshots:

```python
from amongus_m6.db.backup import backup_sqlite_database

result = backup_sqlite_database(
    source_path="./data/amongus_m6.db",
    backup_dir="/mnt/usb_backup/amongus_m6",
    retention=60,  # 1 hour of 60-second snapshots
)
print(result.backup_path, result.sha256)
```

Schedule every 60 s via systemd timer/cron on the primary server, syncing each verified snapshot and `.sha256` sidecar to **both** the standby laptop and an offline USB drive.

For **PostgreSQL** production deployments, run `pg_basebackup` / scheduled `pg_dump --format=custom` with WAL archiving enabled instead of SQLite file backups.

## 2. Standby Failover Procedure (`< 3 min`)
1. **Confirm primary is unreachable** and prevent split-brain (stop primary API/workers or disconnect primary LAN port).
2. **Verify latest backup snapshot** on the standby host:
   ```bash
   .venv/bin/python -c "from amongus_m6.db.backup import verify_sqlite_backup; print(verify_sqlite_backup('/mnt/usb_backup/amongus_m6/<latest>.db'))"
   ```
   Must return `(True, 'ok')`. If corrupted, fall back to the preceding snapshot.
3. **Copy snapshot into standby data directory** (`0600` perms, remove stale `-wal`/`-shm` files from any crashed older copy) and ensure staged submission ZIPs (`./data/staging`) are synced.
4. **Run Alembic check** (no-op if schema matches): `.venv/bin/alembic upgrade head`.
5. **Start API and scoring workers** on the standby IP (or reassign the venue static IP).
6. **Verify readiness & audit-chain integrity**:
   - `GET /health/ready` must return `200` (`database=ok`, `queue=ok`).
   - Run `AuditService.verify_chain()` against the active `event_id` to verify tamper-free continuity.
   - Run `DbQueueAdapter.recover_expired_leases()` (also executed automatically by the worker pool reaper) so any job in flight during the crash is reclaimed and processed **once** (idempotent ledger keys prevent double scoring).

## 3. Database / Disk Failure Recovery
- **Transient DB unavailability:** Readiness probe (`/health/ready`) returns `503` without leaking DSNs/credentials. Once the DB recovers, the probe automatically returns `200` and workers resume claiming jobs after exponential backoff.
- **Corrupt primary DB:** Do NOT overwrite in place. Quarantine the corrupt DB file + `-wal`/`-shm` for post-mortem forensics, then restore the latest SHA-256-verified snapshot per Section 2.

## 4. Graceful Shutdown
- FastAPI lifespan disposes DB engine pools cleanly when stopping (`SIGTERM`).
- `ScoringWorkerPool.stop(drain_timeout_seconds=15.0)` stops claiming new jobs, waits for in-flight jobs to persist idempotent ledger transactions, and stops heartbeat/reaper threads cleanly. Any unfinished lease expires and is recovered safely on restart.

## 5. Offline Manual Fallback Handover
If the scoring server or network fails completely during a round:
1. **Submissions:** Collect team code folders via USB drop and run `score.py --usb-dir ... --manifest ... --hidden-tests-dir ...` on a **Docker-enabled isolated judge laptop**. Never run untrusted code directly on the host (`score.py` refuses host execution with exit code `2`).
2. **Voting:** Activate the zone Google Form fallback (suspect team or `Skip`, module, time window). When the server returns, import with `POST /api/v1/admin/votes/import-forms-csv` (use `dry_run: true` first) and export the formula-safe tally sheet via `GET /api/v1/admin/votes/export.csv`.
3. **Audit & Reconciliation:** After recovery, verify every team balance with `LedgerService.reconcile_team_balance()` and verify `calculation_sha256` reproducibility on `/api/v1/prizes` and `/api/v1/certificates`.
