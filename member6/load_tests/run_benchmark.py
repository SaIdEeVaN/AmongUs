#!/usr/bin/env python3
"""Self-contained Phase 15 load, burst, worker, and restart benchmark harness.

Launches a real uvicorn HTTP server on localhost against a temporary SQLite WAL DB,
drives 25 / 50 / 100 / 150 / 150+burst concurrent authenticated virtual users via async
httpx, samples server CPU% and RSS from /proc, and runs:
  1. 12 submissions scored in < 3 min (4 workers, calibrated simulated sandbox)
  2. Worker restart during scoring (expired lease recovery, zero lost/duplicate scores)
  3. Server restart with queued jobs (durable DB survival across uvicorn SIGTERM/restart)
  4. 75-team hard-stop submission burst + simultaneous voting/tally/leaderboard/admin wave

NOTE: Live Docker daemon is not running in this environment, so scoring workers use an
explicitly labeled simulated 3-run sandbox delay rather than live container execution.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from amongus_m6.core.clock import SystemClock  # noqa: E402
from amongus_m6.core.config import Settings  # noqa: E402
from amongus_m6.core.container import build_container  # noqa: E402
from amongus_m6.domain.contracts import ScoreTransaction, Submission, SubmissionJob  # noqa: E402
from amongus_m6.domain.enums import (  # noqa: E402
    JobPriorityLane,
    JobStatus,
    LedgerSourceSystem,
    ScoringEventType,
    SubmissionSource,
    SubmissionStatus,
)
from amongus_m6.queue.db_queue import DbQueueAdapter  # noqa: E402
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository  # noqa: E402
from amongus_m6.repositories.submission_repo import SubmissionRepository  # noqa: E402
from amongus_m6.workers.scoring_worker import (  # noqa: E402
    JobProcessingOutcome,
    ScoringWorkerPool,
    WorkerConfig,
)

EVENT_ID = "evt-load-15"
ROUND_ID = "round-2"
TEAM_COUNT = 75


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _make_zip(salt: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("orbit_mart/billing.py", f"def calc(x):\n    # {salt}\n    return x\n".encode())
    return buf.getvalue()


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, int(round((pct / 100.0) * (len(sorted_vals) - 1))))
    return round(sorted_vals[idx], 2)


def _read_proc_rss_mb(pid: int) -> float:
    try:
        for line in Path(f"/proc/{pid}/status").read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                return round(int(line.split()[1]) / 1024.0, 2)
    except OSError:
        return 0.0
    return 0.0


def _read_proc_cpu_ticks(pid: int) -> int:
    try:
        parts = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").split(") ", 1)[1].split()
        # utime (index 11) + stime (index 12) after comm
        return int(parts[11]) + int(parts[12])
    except (OSError, IndexError, ValueError):
        return 0


def _start_uvicorn(work_dir: Path, port: int, *, upload_limit: int = 100) -> subprocess.Popen[str]:
    env = os.environ.copy()
    env["BENCH_WORK_DIR"] = str(work_dir)
    env["BENCH_UPLOAD_LIMIT"] = str(upload_limit)
    env["BENCH_API_LIMIT"] = "5000"
    env["PYTHONPATH"] = f"{REPO_ROOT}:{REPO_ROOT / 'src'}"
    log_file = work_dir / f"uvicorn-{port}.log"
    fh = log_file.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            str(REPO_ROOT / ".venv" / "bin" / "uvicorn"),
            "load_tests.bench_server:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
            "--no-access-log",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=fh,
        stderr=subprocess.STDOUT,
        text=True,
    )
    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            fh.close()
            stderr = log_file.read_text(encoding="utf-8") if log_file.exists() else ""
            raise RuntimeError(f"uvicorn exited early ({proc.returncode}): {stderr}")
        try:
            r = httpx.get(f"http://127.0.0.1:{port}/health/ready", timeout=1.0)
            if r.status_code == 200:
                fh.close()
                return proc
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    fh.close()
    proc.terminate()
    raise RuntimeError("uvicorn failed to become ready in 20s")


def _stop_uvicorn(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5.0)


@dataclass
class StageStats:
    name: str
    concurrency: int
    duration_s: float
    total_requests: int
    rps: float
    error_count: int
    error_rate_pct: float
    status_counts: dict[str, int]
    p50_ms: float
    p95_ms: float
    p99_ms: float
    max_ms: float
    cpu_pct_single_core_equiv: float
    peak_rss_mb: float
    by_endpoint: dict[str, dict[str, Any]]


async def _run_http_stage(
    *,
    base_url: str,
    server_pid: int,
    name: str,
    concurrency: int,
    duration_s: float,
    include_hard_stop_burst: bool = False,
) -> StageStats:
    latencies: list[float] = []
    by_ep: dict[str, list[float]] = {}
    statuses: Counter[str] = Counter()
    errors = 0
    peak_rss = _read_proc_rss_mb(server_pid)
    clk_tck = os.sysconf("SC_CLK_TCK")
    cpu_start = _read_proc_cpu_ticks(server_pid)
    t_start = time.perf_counter()
    stop_at = t_start + duration_s
    limits = httpx.Limits(max_connections=max(200, concurrency * 2), max_keepalive_connections=concurrency)

    sample_zip = _make_zip(f"stage-{name}")
    lock = asyncio.Lock()

    async def record(ep: str, elapsed_ms: float, status: str, is_err: bool) -> None:
        nonlocal errors
        async with lock:
            latencies.append(elapsed_ms)
            by_ep.setdefault(ep, []).append(elapsed_ms)
            statuses[status] += 1
            if is_err:
                errors += 1

    async def user_loop(client: httpx.AsyncClient, uid: int) -> None:
        team_num = (uid % TEAM_COUNT) + 1
        member_num = 1 if (uid // TEAM_COUNT) % 2 == 0 else 2
        team_id = f"team-{team_num:02d}"
        hdr = {"Authorization": f"Bearer tok-{team_id}-m{member_num}"}
        admin_hdr = {"Authorization": "Bearer tok-admin"}
        step = uid % 10
        while time.perf_counter() < stop_at:
            op = step % 10
            step += 1
            t0 = time.perf_counter()
            ep = ""
            try:
                if op in (0, 1, 2, 3):
                    ep = "GET /leaderboards/teams"
                    r = await client.get(
                        f"{base_url}/api/v1/leaderboards/teams?event_id={EVENT_ID}&page=1&page_size=25",
                        headers=hdr,
                    )
                elif op == 4:
                    ep = "GET /leaderboards/zones"
                    r = await client.get(
                        f"{base_url}/api/v1/leaderboards/zones?event_id={EVENT_ID}",
                        headers=hdr,
                    )
                elif op in (5, 6):
                    ep = "GET /teams/{id}/score"
                    r = await client.get(
                        f"{base_url}/api/v1/teams/{team_id}/score?event_id={EVENT_ID}",
                        headers=hdr,
                    )
                elif op == 7:
                    ep = "POST /submissions/upload"
                    idem = f"b-{name}-{uid}-{uuid.uuid4().hex[:10]}"
                    r = await client.post(
                        f"{base_url}/api/v1/submissions/upload",
                        headers={**hdr, "Idempotency-Key": idem},
                        data={"round_id": ROUND_ID, "source": "ship_cli_manual"},
                        files={"file": ("sub.zip", _make_zip(idem), "application/zip")},
                    )
                elif op == 8:
                    ep = "GET /admin/queue/metrics"
                    r = await client.get(
                        f"{base_url}/api/v1/admin/queue/metrics",
                        headers=admin_hdr,
                    )
                else:
                    ep = "GET /admin/audit-events"
                    r = await client.get(
                        f"{base_url}/api/v1/admin/audit-events?event_id={EVENT_ID}&limit=25",
                        headers=admin_hdr,
                    )
                elapsed = (time.perf_counter() - t0) * 1000.0
                ok = r.status_code < 400
                await record(ep, elapsed, str(r.status_code), not ok)
            except Exception as exc:
                elapsed = (time.perf_counter() - t0) * 1000.0
                await record(ep or "exc", elapsed, type(exc).__name__, True)
            await asyncio.sleep(0.05)

    async def burst_uploads(client: httpx.AsyncClient) -> None:
        # Simulate 75 teams simultaneously uploading at the 22:00 hard stop + voting wave.
        async def one_team(team_idx: int) -> None:
            team_id = f"team-{team_idx + 1:02d}"
            hdr = {"Authorization": f"Bearer tok-{team_id}-m1"}
            idem = f"burst-{uuid.uuid4().hex[:12]}"
            t0 = time.perf_counter()
            try:
                r = await client.post(
                    f"{base_url}/api/v1/submissions/upload",
                    headers={**hdr, "Idempotency-Key": idem},
                    data={"round_id": ROUND_ID, "source": "ship_cli_auto_hard_stop"},
                    files={"file": ("hardstop.zip", sample_zip, "application/zip")},
                )
                elapsed = (time.perf_counter() - t0) * 1000.0
                await record("BURST POST /submissions/upload", elapsed, str(r.status_code), r.status_code >= 400)
            except Exception as exc:
                elapsed = (time.perf_counter() - t0) * 1000.0
                await record("BURST POST /submissions/upload", elapsed, type(exc).__name__, True)

            t1 = time.perf_counter()
            try:
                rv = await client.post(
                    f"{base_url}/api/v1/rounds/round-3/ballots",
                    headers=hdr,
                    json={
                        "event_id": EVENT_ID,
                        "is_skip": True,
                        "idempotency_key": f"burst-bal-{team_id}-{uuid.uuid4().hex[:8]}",
                    },
                )
                # 409 expected if this team already voted in an earlier stage; track separately.
                err = rv.status_code not in (201, 409)
                await record(
                    "BURST POST /rounds/{id}/ballots",
                    (time.perf_counter() - t1) * 1000.0,
                    str(rv.status_code),
                    err,
                )
            except Exception as exc:
                await record(
                    "BURST POST /rounds/{id}/ballots",
                    (time.perf_counter() - t1) * 1000.0,
                    type(exc).__name__,
                    True,
                )

        await asyncio.gather(*(one_team(i) for i in range(TEAM_COUNT)))

    async def monitor_rss() -> None:
        nonlocal peak_rss
        while time.perf_counter() < stop_at:
            rss = _read_proc_rss_mb(server_pid)
            if rss > peak_rss:
                peak_rss = rss
            await asyncio.sleep(0.25)

    async with httpx.AsyncClient(timeout=15.0, limits=limits) as client:
        tasks = [asyncio.create_task(user_loop(client, i)) for i in range(concurrency)]
        tasks.append(asyncio.create_task(monitor_rss()))
        if include_hard_stop_burst:
            await asyncio.sleep(1.0)
            await burst_uploads(client)
        await asyncio.gather(*tasks)

    total_wall = time.perf_counter() - t_start
    cpu_end = _read_proc_cpu_ticks(server_pid)
    cpu_pct = round(((cpu_end - cpu_start) / clk_tck) / total_wall * 100.0, 2)
    latencies.sort()
    ep_summary: dict[str, dict[str, Any]] = {}
    for ep, vals in sorted(by_ep.items()):
        vals.sort()
        ep_summary[ep] = {
            "count": len(vals),
            "p50_ms": _percentile(vals, 50),
            "p95_ms": _percentile(vals, 95),
            "p99_ms": _percentile(vals, 99),
            "max_ms": round(vals[-1], 2),
        }

    total_reqs = len(latencies)
    return StageStats(
        name=name,
        concurrency=concurrency,
        duration_s=round(total_wall, 2),
        total_requests=total_reqs,
        rps=round(total_reqs / total_wall, 2) if total_wall > 0 else 0.0,
        error_count=errors,
        error_rate_pct=round((errors / total_reqs) * 100.0, 2) if total_reqs else 0.0,
        status_counts=dict(sorted(statuses.items())),
        p50_ms=_percentile(latencies, 50),
        p95_ms=_percentile(latencies, 95),
        p99_ms=_percentile(latencies, 99),
        max_ms=round(latencies[-1], 2) if latencies else 0.0,
        cpu_pct_single_core_equiv=cpu_pct,
        peak_rss_mb=peak_rss,
        by_endpoint=ep_summary,
    )


def _run_worker_benchmarks(work_dir: Path) -> dict[str, Any]:
    """Measure 12-submission scoring (< 3 min) and worker crash recovery on real SQLite WAL."""
    db_file = work_dir / "worker_bench.db"
    cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="testing",
        log_level="WARNING",
        database_url=f"sqlite:///{db_file}",
        staging_dir=str(work_dir / "w_staging"),
    )
    from alembic import command
    from alembic.config import Config

    alembic_cfg = Config(str(REPO_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    command.upgrade(alembic_cfg, "head")

    clock = SystemClock()
    container = build_container(cfg, clock=clock)
    results: dict[str, Any] = {}
    try:
        queue = DbQueueAdapter(container.db, max_queue_depth=500)
        now = clock.now_utc()
        with container.db.write_transaction() as session:
            sub_repo = SubmissionRepository(session)
            for idx in range(12):
                sid = f"sub-w12-{idx + 1:02d}"
                sub_repo.create_submission(
                    Submission(
                        submission_id=sid,
                        event_id=EVENT_ID,
                        round_id=ROUND_ID,
                        team_id=f"team-{idx + 1:02d}",
                        zone_id="zone-1",
                        source=SubmissionSource.SHIP_CLI_AUTO_HARD_STOP,
                        status=SubmissionStatus.QUEUED,
                        archive_sha256="a" * 64,
                        compressed_bytes=256,
                        uncompressed_bytes=512,
                        file_count=1,
                        manifest_version="1.0-bench",
                        idempotency_key=f"idem-w12-{idx + 1:02d}",
                        received_at_utc=now,
                        server_sequence=idx + 1,
                    )
                )
                sub_repo.create_job(
                    SubmissionJob(
                        job_id=f"job-w12-{idx + 1:02d}",
                        submission_id=sid,
                        round_id=ROUND_ID,
                        team_id=f"team-{idx + 1:02d}",
                        priority_lane=JobPriorityLane.STANDARD_SUBMISSION,
                        status=JobStatus.PENDING,
                        enqueued_at_utc=now,
                    )
                )

        # Simulate realistic 3-run sandbox delay: 1.5 s per run x 3 runs = 4.5 s / submission.
        completion_times: list[float] = []
        queue_waits: list[float] = []
        enqueued_wall = time.perf_counter()
        seen_jobs: list[str] = []

        class _SimulatedSandboxProcessor:
            def __init__(self, delay_per_sub_s: float) -> None:
                self._delay = delay_per_sub_s

            def process(self, job: SubmissionJob) -> JobProcessingOutcome:
                queue_waits.append((time.perf_counter() - enqueued_wall) * 1000.0)
                time.sleep(self._delay)
                seen_jobs.append(job.job_id)
                completion_times.append((time.perf_counter() - enqueued_wall) * 1000.0)
                tx = ScoreTransaction(
                    transaction_id=f"tx-{job.job_id}",
                    event_id=EVENT_ID,
                    round_id=job.round_id,
                    team_id=job.team_id,
                    event_type=ScoringEventType.ORGANIC_BUG_FIX,
                    source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                    points_delta=Decimal("20.00"),
                    reason="Simulated 3-run benchmark score",
                    actor_id="worker-bench",
                    idempotency_key=f"idem-score-{job.job_id}",
                    created_at_utc=clock.now_utc(),
                )
                return JobProcessingOutcome(
                    succeeded=True, score_transactions=(tx,), event_id=EVENT_ID
                )

        t0 = time.perf_counter()
        pool = ScoringWorkerPool(
            db=container.db,
            queue=queue,
            processor=_SimulatedSandboxProcessor(delay_per_sub_s=4.5),
            clock=clock,
            config=WorkerConfig(worker_count=4, poll_interval_seconds=0.02),
        )
        pool.start()
        try:
            deadline = time.monotonic() + 60.0
            while len(seen_jobs) < 12 and time.monotonic() < deadline:
                time.sleep(0.05)
        finally:
            pool.stop(drain_timeout_seconds=10.0)
        elapsed_12 = time.perf_counter() - t0
        unique_12 = len(set(seen_jobs))
        with container.db.read_session() as session:
            tx_count = len(ScoreLedgerRepository(session).list_event_transactions(event_id=EVENT_ID))
        results["twelve_submissions_4_workers"] = {
            "simulated_per_submission_s": 4.5,
            "simulated_note": "3 runs x 1.5s/run simulated (Docker daemon not running locally)",
            "total_wall_seconds": round(elapsed_12, 2),
            "under_3_min_target": elapsed_12 < 180.0,
            "jobs_processed": len(seen_jobs),
            "unique_jobs": unique_12,
            "duplicate_jobs": len(seen_jobs) - unique_12,
            "ledger_transactions_persisted": tx_count,
            "theoretical_utilization_pct": round(((12 * 4.5) / (4 * elapsed_12)) * 100.0, 2),
            "max_queue_wait_ms": round(max(queue_waits), 2) if queue_waits else 0.0,
            "p95_completion_ms": _percentile(sorted(completion_times), 95),
        }

        # Worker restart / crash recovery test during scoring.
        with container.db.write_transaction() as session:
            sub_repo = SubmissionRepository(session)
            for idx in range(12, 16):
                sid = f"sub-wrec-{idx + 1:02d}"
                sub_repo.create_submission(
                    Submission(
                        submission_id=sid,
                        event_id=EVENT_ID,
                        round_id=ROUND_ID,
                        team_id=f"team-{idx + 1:02d}",
                        zone_id="zone-1",
                        source=SubmissionSource.SHIP_CLI_MANUAL,
                        status=SubmissionStatus.QUEUED,
                        archive_sha256="b" * 64,
                        compressed_bytes=256,
                        uncompressed_bytes=512,
                        file_count=1,
                        manifest_version="1.0-bench",
                        idempotency_key=f"idem-wrec-{idx + 1:02d}",
                        received_at_utc=now,
                        server_sequence=idx + 1,
                    )
                )
                sub_repo.create_job(
                    SubmissionJob(
                        job_id=f"job-wrec-{idx + 1:02d}",
                        submission_id=sid,
                        round_id=ROUND_ID,
                        team_id=f"team-{idx + 1:02d}",
                        priority_lane=JobPriorityLane.STANDARD_SUBMISSION,
                        status=JobStatus.PENDING,
                        enqueued_at_utc=now,
                    )
                )

        # Worker 1 claims 2 jobs with short expired lease then dies without finishing.
        for _ in range(2):
            queue.claim_next_job(
                worker_id="crashed-worker",
                lease_ttl_seconds=0.1,
                now_utc=clock.now_utc() - timedelta(seconds=5),
            )
        recovered = queue.recover_expired_leases(now_utc=clock.now_utc())
        rec_jobs: list[str] = []

        class _FastRecProcessor:
            def process(self, job: SubmissionJob) -> JobProcessingOutcome:
                time.sleep(0.1)
                rec_jobs.append(job.job_id)
                tx = ScoreTransaction(
                    transaction_id=f"tx-{job.job_id}",
                    event_id=EVENT_ID,
                    round_id=job.round_id,
                    team_id=job.team_id,
                    event_type=ScoringEventType.ORGANIC_BUG_FIX,
                    source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                    points_delta=Decimal("10.00"),
                    reason="Recovered job score",
                    actor_id="worker-restart",
                    idempotency_key=f"idem-score-{job.job_id}",
                    created_at_utc=clock.now_utc(),
                )
                return JobProcessingOutcome(
                    succeeded=True, score_transactions=(tx,), event_id=EVENT_ID
                )

        rec_pool = ScoringWorkerPool(
            db=container.db,
            queue=queue,
            processor=_FastRecProcessor(),
            clock=clock,
            config=WorkerConfig(worker_count=4, poll_interval_seconds=0.02),
        )
        rec_pool.start()
        try:
            deadline = time.monotonic() + 10.0
            while len(rec_jobs) < 4 and time.monotonic() < deadline:
                time.sleep(0.05)
        finally:
            rec_pool.stop(drain_timeout_seconds=5.0)
        results["worker_restart_recovery"] = {
            "expired_leases_reclaimed": recovered,
            "recovered_jobs_processed": len(rec_jobs),
            "unique_recovered_jobs": len(set(rec_jobs)),
            "duplicate_recovered_jobs": len(rec_jobs) - len(set(rec_jobs)),
        }
    finally:
        container.dispose()
    return results


def main() -> int:
    work_dir = Path(tempfile.mkdtemp(prefix="amongus_bench_"))
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    proc = _start_uvicorn(work_dir, port)
    report: dict[str, Any] = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "server_mode": "uvicorn single-process (1 worker) against SQLite WAL",
        "sandbox_mode": "simulated (Docker daemon not running in this environment)",
        "stages": [],
    }
    try:
        for name, conc, dur, burst in (
            ("users_25", 25, 6.0, False),
            ("users_50", 50, 6.0, False),
            ("users_100", 100, 6.0, False),
            ("users_150", 150, 8.0, False),
            ("users_150_burst", 150, 8.0, True),
        ):
            stats = asyncio.run(
                _run_http_stage(
                    base_url=base_url,
                    server_pid=proc.pid,
                    name=name,
                    concurrency=conc,
                    duration_s=dur,
                    include_hard_stop_burst=burst,
                )
            )
            report["stages"].append(stats.__dict__)
            print(
                f"[{name}] reqs={stats.total_requests} rps={stats.rps} "
                f"err={stats.error_rate_pct}% p50={stats.p50_ms}ms "
                f"p95={stats.p95_ms}ms p99={stats.p99_ms}ms "
                f"cpu={stats.cpu_pct_single_core_equiv}% rss={stats.peak_rss_mb}MB "
                f"statuses={stats.status_counts}",
                flush=True,
            )

        # Server restart persistence check with queued jobs intact.
        before_q = httpx.get(
            f"{base_url}/api/v1/admin/queue/metrics",
            headers={"Authorization": "Bearer tok-admin"},
            timeout=10.0,
        ).json()
        _stop_uvicorn(proc)
        proc = _start_uvicorn(work_dir, port)
        after_q = httpx.get(
            f"{base_url}/api/v1/admin/queue/metrics",
            headers={"Authorization": "Bearer tok-admin"},
            timeout=10.0,
        ).json()
        report["server_restart_queue_persistence"] = {
            "active_depth_before": before_q["active_depth"],
            "active_depth_after": after_q["active_depth"],
            "zero_lost_jobs": before_q["active_depth"] == after_q["active_depth"],
        }
        print(
            f"[server_restart] before={before_q['active_depth']} "
            f"after={after_q['active_depth']}",
            flush=True,
        )
    finally:
        _stop_uvicorn(proc)

    report["workers"] = _run_worker_benchmarks(work_dir)
    print(f"[workers] {json.dumps(report['workers'])}", flush=True)

    out_path = REPO_ROOT / "load_tests" / "latest_results.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    shutil.rmtree(work_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
