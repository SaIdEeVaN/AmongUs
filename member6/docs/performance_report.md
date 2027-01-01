# Load and Performance Report — Among Us Live (Member 6)

> **Honesty notice:** All measurements below were collected against a **single-process `uvicorn`** instance backed by **SQLite WAL (`PRAGMA synchronous=FULL`)** on the laptop hardware listed below. Because no Docker daemon was running on this host (`/var/run/docker.sock` absent), scoring-worker throughput uses an explicitly labeled **simulated 3-run sandbox delay** (`3 × 1.5 s = 4.5 s/submission`) rather than live Docker containers. **Do not extrapolate single-process SQLite WAL latency numbers directly to live multi-container Docker scoring without re-running `pytest -m docker` and `load_tests/locustfile.py` on the target event hardware.**

## 1. Test Hardware & Environment
| Component | Specification |
| --- | --- |
| CPU | Intel Core i7-7700HQ @ 2.80 GHz (`4` physical cores / `8` threads) |
| Memory | `15 GiB` RAM (`9.0 GiB` available), `4.0 GiB` swap |
| Storage | `432 GB` SATA SSD partition (`/dev/sda2`, `290 GB` free) |
| Runtime | Linux, Python `3.12.16`, `uvicorn 0.58.0`, SQLite WAL (`synchronous=FULL`) |
| Docker | **Not running** during benchmark (simulated sandbox used for worker tests) |
| Dataset Seed | `5` zones × `15` teams = `75` teams, `150` authenticated tokens, `600` baseline ledger transactions |

## 2. Reproducible Load-Test Scripts
- **[`load_tests/locustfile.py`](../load_tests/locustfile.py):** Standard Locust `HttpUser` script (`ParticipantUser` + `AdminMonitorUser`) ready to run wherever Locust is installed (`locust -f load_tests/locustfile.py --host http://127.0.0.1:8000 --users 150 --spawn-rate 25 --run-time 60s --headless`).
- **[`load_tests/bench_server.py`](../load_tests/bench_server.py):** Standalone benchmark app wrapper seeding `75` teams, `150` tokens, `round-2` (`ACTIVE_CODING` for uploads), `round-3` (`VOTING` for ballots), and `600` ledger rows without altering production code.
- **[`load_tests/run_benchmark.py`](../load_tests/run_benchmark.py):** Zero-extra-dependency async `httpx` + real `uvicorn` TCP harness measuring `25`, `50`, `100`, `150`, and `150 + 75-team hard-stop burst` alongside `/proc/<pid>` CPU% and RSS, server restart persistence, `12`-submission scoring, and worker crash recovery. Raw output saved in [`load_tests/latest_results.json`](../load_tests/latest_results.json).

## 3. Profiling & Optimization Progression
Workload per virtual user: aggressive synthetic `50 ms` think time (`40%` team leaderboard, `10%` zone leaderboard, `20%` own team score, `10%` ZIP upload, `10%` queue metrics, `10%` audit events).

| Run | Architecture Change | 25 Users RPS / p50 | 50 Users RPS / p50 | 100 Users RPS / p50 | 150 Users RPS / p50 | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| 1 (Baseline) | Full ORM + Pydantic per ledger row, 4× `BaseHTTPMiddleware`, `round-2` wrong phase (`409`), stdout pipe filled on burst | `78.87` / `273.6 ms` | `73.95` / `539.0 ms` | `56.60` / `1439.0 ms` | `43.00` / `2432.5 ms` | Bottlenecked + burst pipe stall |
| 2 | Added `list_event_score_rows()` (zero ORM/Pydantic on reads, quantize once/team) + converted all 4 middlewares to **pure ASGI** + fixed round phases & log file | **`302.03`** / **`26.3 ms`** | `201.07` / `116.3 ms` | `84.66` / `519.8 ms` | `87.34` / `797.8 ms` | **`3.8×` faster** at 25 users; `lb_teams` `22.16 → 6.35 ms` |
| 3 (Reverted) | Converted *all* routes to `def` threadpool | `76.96` / `325.6 ms` (`268%` CPU) | `66.94` / `642.5 ms` | `54.73` / `1169.4 ms` | `49.39` / `2130.4 ms` | **Regressed** due to Python 3.12 GIL spin-lock contention |
| **4 (Kept)** | **`async def` fast routes + `anyio.to_thread.run_sync` for upload `fsync` ONLY** + pure ASGI + lean SQL rows | `287.42` / `26.3 ms` | **`213.98`** / **`109.7 ms`** | **`95.21`** / **`436.4 ms`** | **`91.01`** / **`793.7 ms`** | **Best overall at 50/100/150 users** |

Micro-benchmark per single request (`TestClient`, before → after Run 2):
- `GET /leaderboards/teams`: `22.16 ms → 6.35 ms` (`3.5×`)
- `GET /leaderboards/zones`: `22.42 ms → 5.38 ms` (`4.2×`)
- `GET /teams/{id}/score`: `5.88 ms → 4.43 ms` (`1.3×`)
- `GET /admin/queue/metrics`: `5.33 ms → 4.08 ms` (`1.3×`)
- `GET /admin/audit-events`: `4.85 ms → 3.50 ms` (`1.4×`)
- `GET /system/info`: `3.54 ms → 2.30 ms` (`1.5×`)

## 4. Final Benchmark Results (Run 4 — Kept)
| Stage | Reqs | RPS | Unexpected `5xx` | Status Counts | p50 | p95 | p99 | CPU (1-core eq.) | Peak RSS |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `users_25` | 1,751 | 287.42 | `0` (`0.0%`) | `200`: 1,576, `202`: 175 | 26.33 ms | 97.94 ms | 129.62 ms | 99.97% | 100.16 MB |
| `users_50` | 1,356 | 213.98 | `0` (`0.0%`) | `200`: 1,218, `202`: 138 | 109.71 ms | 486.16 ms | 758.19 ms | 77.48% | 103.79 MB |
| `users_100` | 608 | 95.21 | `0` (`0.0%`) | `200`: 540, `202`: 68 | 436.42 ms | 3,241.55 ms | 4,690.16 ms | 37.58% | 105.39 MB |
| `users_150` | 782 | 91.01 | `0` (`0.0%`) | `200`: 705, `202`: 77 | 793.68 ms | 5,145.80 ms | 5,992.83 ms | 38.41% | 108.91 MB |
| `users_150_burst` (+75 uploads + 75 ballots) | 780 | 89.92 | `0` (`0.0%`) | `200`: 575, `201`: 75, `202`: 42, `429`: 88 | 1,054.77 ms | 6,309.76 ms | 7,306.83 ms | 37.81% | 110.75 MB |

> The `88` HTTP `429` responses in `users_150_burst` are **intentional queue-full backpressure** once the durable queue reached `max_queue_depth=500` (`active_depth=500` verified before restart). All `75/75` simultaneous ballots returned `201 Created`. Zero `5xx` errors, zero `OperationalError` busy crashes, and zero duplicate jobs occurred.

### Endpoint Latency Highlights at `users_150_burst`
- `BURST POST /rounds/{id}/ballots` (`n=75`): `p50=416.32 ms`, `p95=2,286.39 ms`, `p99=2,999.01 ms`
- `BURST POST /submissions/upload` (`n=75`): `p50=4,672.41 ms`, `p95=6,749.24 ms`, `p99=6,948.50 ms`
- `GET /leaderboards/teams` (`n=261`): `p50=859.06 ms`, `p95=6,080.11 ms`, `p99=7,306.83 ms`
- `GET /teams/{id}/score` (`n=134`): `p50=763.10 ms`, `p95=6,654.42 ms`, `p99=7,696.14 ms`

## 5. Worker, Restart & Recovery Scenarios
| Scenario | Result | Notes |
| --- | --- | --- |
| **12 submissions scored (`4` workers)** | **`13.59 s`** (`< 180 s` target) | Simulated `3 × 1.5 s = 4.5 s/sub`; `12` unique, `0` duplicates, `12` ledger tx, `99.32%` theoretical worker utilization, max queue wait `9.07 s`, p95 completion `13.57 s`. Worst-case `20 s` timeout × `3` runs mathematical bound with `4` workers = `12 / 4 × 60 s = 180 s`. |
| **Worker restart during scoring** | **PASS** | `2` expired leases reclaimed, `4/4` jobs recovered and processed, `0` duplicates. |
| **Server restart with queued jobs** | **PASS** | `uvicorn` terminated and restarted on same SQLite WAL DB: `active_depth_before=500`, `active_depth_after=500`, **zero lost jobs**. |
| **Database lock / busy failures** | **`0` failed jobs** | Short `BEGIN IMMEDIATE` write transactions + `RLock` + `busy_timeout=5000` prevented lock-timeout failures across all bursts. |

## 6. Bottleneck Analysis
1. **Primary bottleneck (100–150 synthetic burst): Single-writer SQLite WAL `fsync` serialization.** Notice CPU *dropped* from `99.97%` (`25` users) to `37.81%` (`150 + burst`): `~62%` of wall time was spent waiting on `PRAGMA synchronous=FULL` `fdatasync()` + ZIP staging `os.fsync()` under constant `10%` upload traffic (`~10–15 uploads/s` continuously vs realistic `~1–5/min/team`).
2. **Secondary bottleneck: Single-process `uvicorn` (`1` worker).** CPU peaks on one core (`~287–302 RPS` ceiling on reads); memory stays minimal (`110.75 MB` peak RSS).
3. **Resolved bottleneck: ORM/Pydantic hydration on leaderboard reads.** Eliminated `12,000` Pydantic validations per `20` requests (`lb_teams` `22.16 → 6.35 ms`).
4. **Resolved bottleneck: Starlette `BaseHTTPMiddleware` task-group nesting.** Replaced all 4 middlewares with pure ASGI implementations.

## 7. Capacity Assessment & Recommendations
- **Does single-process SQLite WAL on this i7-7700HQ handle 150 real human participants?**
  - **Functionally yes (0% `5xx`, zero lost jobs, `111 MB` RSS), with tail-latency caveat under continuous upload saturation.** Real event traffic (participants polling leaderboards every `3–5 s` ≈ `30–50 RPS` total + occasional uploads, plus one `75`-team burst at `22:00`) sits well inside the measured `214–287 RPS` (`p50 ~26–110 ms`) envelope outside the hard-stop burst.
  - **During the `22:00` 75-team simultaneous hard-stop upload burst**, single-process SQLite WAL exhibited `p95 ~6.7 s` on uploads. That is acceptable for an auto-submit deadline (all `75` succeed or receive retryable `429`), **not** sub-second interactive SLA.
- **Recommended production upgrades for comfortable `< 250 ms` p95 at 150 users + bursts:**
  1. Switch `DATABASE_URL` to **PostgreSQL 16** (MVCC concurrent writes, removes SQLite single-writer lock).
  2. Run **`uvicorn --workers 4`** (behind Caddy/nginx) with **Redis-backed rate limiting**.
  3. Add client-side jitter (`0–10 s`) on `ship` CLI `22:00` auto-submit and `5 s` backoff on `429` (`Retry-After`).
  4. Consider a short-lived (`1–2 s`) read-through cache on `/leaderboards/teams` if ledger grows past `5,000+` transactions.
  5. Isolate Docker scoring workers on a **separate VM/laptop** with `gVisor` or `Kata` microVMs.

## 8. Recommended Hardware Requirements (75 Teams / 150 Connections)
| Tier | Role | CPU | RAM | Storage | Notes |
| --- | --- | --- | --- | --- | --- |
| Minimum (LAN SQLite WAL) | API + DB combined | 4 cores | 8 GB | NVMe SSD | Single `uvicorn`, `12` subs `< 3 min` only if Docker runs fast (`< 15 s/run`) |
| **Recommended (Live Event)** | API + PostgreSQL host | 4–8 vCPU | 16 GB | NVMe SSD | `uvicorn --workers 4`, Postgres 16, Redis, 60 s backups to USB + standby |
| **Recommended (Sandbox Worker)** | Dedicated Docker worker host | 4–8 vCPU | 16 GB | 100 GB SSD | 4–8 concurrent `256m / 1 CPU` containers, gVisor/Kata preferred, no API secrets |
| Standby Failover | Identical spare laptop | 4 cores | 16 GB | SSD | `< 3 min` failover from verified `.db` + `.sha256` snapshots |
