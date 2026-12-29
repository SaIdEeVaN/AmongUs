# Integration Endpoints Guide & Example Payloads (All 7 Peer Modules)

> **Status:** All cross-member peer contracts are **PROVISIONAL** until mutually signed off with Members 1–5, 7, and 8. Live Member 6 endpoints currently execute against replaceable mock adapters in `src/amongus_m6/integrations/mocks/`. Full machine-readable OpenAPI schema: [openapi.json](openapi.json).

Base URL prefix: `/api/v1` | Auth header: `Authorization: Bearer <session-token>` | Errors: RFC 7807 `application/problem+json`.

---

## 1. Health & System Metadata (Public, Rate-Limit Exempt on `/health*`)

### `GET /health/ready`
Response `200 OK`:
```json
{
  "status": "ready",
  "service": "amongus-m6",
  "version": "0.1.0",
  "timestamp_utc": "2026-12-28T10:00:00+00:00",
  "checks": [
    {"name": "database", "status": "ok", "required": true},
    {"name": "queue", "status": "ok", "required": true},
    {"name": "sandbox", "status": "disabled", "required": false}
  ]
}
```

---

## 2. Member 4 (`ship` CLI) & Member 7 (Team Portal) — Submissions

### `POST /api/v1/submissions/upload` — **LIVE (mock-backed)**
`multipart/form-data` with header `Idempotency-Key: sub-r2-team01-001`, fields `round_id`, `source`, `is_reactor_check` (default `false`), optional `client_commit_sha`, and `file` (`*.zip`).

Response `202 Accepted`:
```json
{
  "submission_id": "sub-7a3c9e10b2d44f6a",
  "job_id": "job-41f90e2c8a1b4d7c",
  "status": "queued",
  "priority_lane": "standard_submission",
  "status_url": "/api/v1/jobs/job-41f90e2c8a1b4d7c",
  "received_at_utc": "2026-12-28T10:21:55+00:00"
}
```

### `GET /api/v1/submissions/{submission_id}` — **LIVE**
```json
{
  "submission_id": "sub-7a3c9e10b2d44f6a",
  "event_id": "evt-2026",
  "round_id": "round-2",
  "team_id": "team-01",
  "zone_id": "zone-1",
  "source": "ship_cli_manual",
  "status": "queued",
  "archive_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "is_reactor_check": false,
  "received_at_utc": "2026-12-28T10:21:55+00:00"
}
```

### `GET /api/v1/jobs/{job_id}` — **LIVE**
```json
{
  "job_id": "job-41f90e2c8a1b4d7c",
  "submission_id": "sub-7a3c9e10b2d44f6a",
  "round_id": "round-2",
  "priority_lane": "standard_submission",
  "status": "completed",
  "attempt_count": 1,
  "max_attempts": 3,
  "enqueued_at_utc": "2026-12-28T10:21:55+00:00",
  "started_at_utc": "2026-12-28T10:21:56+00:00",
  "completed_at_utc": "2026-12-28T10:22:09+00:00"
}
```

### `POST /api/v1/submissions/{submission_id}/cancel` — **LIVE**
Request: `{"reason": "Superseded by newer commit before scoring started"}` → `200 OK` (`SubmissionResponse` with `"status": "cancelled"`).

### `POST /api/v1/submissions` & `POST /api/v1/reactor-checks` — **PROVISIONAL (`501`)**
Metadata-only intake and external Reactor webhook contracts retained for Member 2/4/7 alignment. Example `POST /api/v1/reactor-checks` request:
```json
{
  "event_id": "evt-2026",
  "round_id": "round-3",
  "sabotage_id": "sab-r3-z1-001",
  "archive_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "idempotency_key": "rx-check-team01-001"
}
```

---

## 3. Members 1, 2, 3 & 8 — Centralized Points Ledger & Scores

### `POST /api/v1/ledger/transactions` — **LIVE (`ADMIN`/`JUDGE`/`SERVICE_INTERNAL`)**
Request:
```json
{
  "event_id": "evt-2026",
  "round_id": "round-2",
  "team_id": "team-04",
  "event_type": "hint_token_cost",
  "source_system": "member_1_platform",
  "points_delta": "-5.00",
  "reason": "Hint Token purchase (-5 pts)",
  "reference_id": "hint-r2-team04",
  "idempotency_key": "m1-hint-r2-team04-001"
}
```
Response `201 Created`:
```json
{
  "transaction_id": "tx-9e4f21c38a7b4f90",
  "event_id": "evt-2026",
  "round_id": "round-2",
  "team_id": "team-04",
  "event_type": "hint_token_cost",
  "source_system": "member_1_platform",
  "points_delta": "-5.00",
  "reason": "Hint Token purchase (-5 pts)",
  "reference_id": "hint-r2-team04",
  "reverses_transaction_id": null,
  "created_at_utc": "2026-12-28T10:12:00+00:00"
}
```

### `GET /api/v1/teams/{team_id}/score?event_id=evt-2026` — **LIVE (Owner Team / `ADMIN` / `JUDGE`)**
```json
{
  "team_id": "team-04",
  "event_id": "evt-2026",
  "total_points": "55.00",
  "round_breakdown": {"1": "30.00", "2": "25.00"},
  "category_breakdown": {
    "organic_bug_fix": "40.00",
    "all_visible_green": "10.00",
    "lint_clean": "10.00",
    "hint_token_cost": "-5.00"
  },
  "computed_at_utc": "2026-12-28T10:25:00+00:00"
}
```

### `POST /api/v1/judge/strategy-scores` — **LIVE (`ADMIN`/`JUDGE`, max `10.00`/game)**
Request:
```json
{
  "event_id": "evt-2026",
  "team_id": "team-01",
  "points": "6.00",
  "reason": "Strong Reactor timing and misdirection",
  "idempotency_key": "strat-team01-001"
}
```
Response `201 Created`: `ScoreTransactionResponse` (`"event_type": "judge_strategy_score"`).

### `POST /api/v1/judge/overrides/tests` — **LIVE (`ADMIN`/`JUDGE`)**
Request:
```json
{
  "submission_id": "sub-7a3c9e10b2d44f6a",
  "test_id": "tests/test_billing.py::test_tax",
  "override_outcome": "passed",
  "reason": "Confirmed flaky clock fixture on runner",
  "idempotency_key": "ov-sub7a3-tax-001"
}
```
Response `200 OK`:
```json
{
  "submission_id": "sub-7a3c9e10b2d44f6a",
  "test_id": "tests/test_billing.py::test_tax",
  "visibility": "hidden",
  "bug_id": "bug-org-2",
  "run_number": 2,
  "outcome": "failed",
  "duration_ms": 200,
  "is_median_selected": true,
  "is_double_time_marked": false,
  "overridden": true,
  "override_outcome": "passed",
  "override_reason": "Confirmed flaky clock fixture on runner"
}
```

### `POST /api/v1/admin/ledger/role-leak-void` — **LIVE (`ADMIN` only)**
Request:
```json
{
  "event_id": "evt-2026",
  "team_id": "team-04",
  "scope": "round",
  "round_id": "round-2",
  "reason": "Role leaked in discussion chat",
  "idempotency_key": "void-r2-team04-001"
}
```
Response `201 Created`: array of compensating `ScoreTransactionResponse` (`"event_type": "role_leak_void"`).

---

## 4. Members 2, 7 & 8 — Voting, Tally & Ejection Confirmation

### `POST /api/v1/rounds/{round_id}/ballots` — **LIVE (Active Team, `[27:30, 29:00)` UTC)**
Request:
```json
{
  "event_id": "evt-2026",
  "suspect_team_id": "team-01",
  "is_skip": false,
  "module_id": "billing",
  "drop_window": "09:00",
  "idempotency_key": "ballot-r3-team05-001"
}
```
Response `201 Created`:
```json
{
  "ballot_id": "bal-18c2e7d0a4b94c12",
  "round_id": "round-3",
  "zone_id": "zone-1",
  "is_skip": false,
  "suspect_team_id": "team-01",
  "module_id": "billing",
  "drop_window": "09:00",
  "cast_at_utc": "2026-12-28T10:28:15+00:00"
}
```

### `POST /api/v1/rounds/{round_id}/tally?event_id=evt-2026&zone_id=zone-1` — **LIVE (Staff / `SERVICE_INTERNAL`)**
Response `200 OK`:
```json
{
  "event_id": "evt-2026",
  "round_id": "round-3",
  "zone_id": "zone-1",
  "total_valid_votes": 14,
  "skip_votes": 6,
  "vote_counts_by_team": {"team-01": 8},
  "one_third_threshold_met": true,
  "outcome": "candidate_selected",
  "selected_team_id": "team-01",
  "tallied_at_utc": "2026-12-28T10:29:01+00:00"
}
```

### `GET /api/v1/rounds/{round_id}/vote-result?event_id=evt-2026&zone_id=zone-1` — **LIVE (Staff)**
Returns `VoteResultResponse` (same JSON shape as tally above).

### `POST /api/v1/moderator/rounds/{round_id}/ejection/confirm` — **LIVE (`ADMIN` / zone `MODERATOR`)**
Request (`"decision": "confirm"` or `"reject"` with mandatory `"reason"`):
```json
{
  "event_id": "evt-2026",
  "zone_id": "zone-1",
  "decision": "confirm",
  "idempotency_key": "conf-r3-z1-001"
}
```
Response `200 OK`:
```json
{
  "ejection_id": "ej-3d4e5f6a7b8c9d0e",
  "round_id": "round-3",
  "zone_id": "zone-1",
  "target_team_id": "team-01",
  "vote_outcome": "candidate_selected",
  "confirmation_status": "confirmed",
  "confirmed_at_utc": "2026-12-28T10:29:30+00:00",
  "revealed_role": "impostor"
}
```

---

## 5. Members 7 & 8 — Leaderboards, Prizes, Certificates & Tie-Breaks

### `GET /api/v1/leaderboards/teams?event_id=evt-2026&page=1&page_size=25` — **LIVE (Public Anti-Spoiler)**
```json
{
  "items": [
    {
      "rank": 1,
      "team_id": "team-21",
      "team_name": "Team 21",
      "zone_id": "zone-1",
      "total_points": "125.00",
      "tie_break_status": "resolved"
    }
  ],
  "total": 75,
  "page": 1,
  "page_size": 25,
  "has_next": true
}
```

### `GET /api/v1/leaderboards/zones?event_id=evt-2026&aggregation=sum&page=1&page_size=50` — **LIVE (Public)**
```json
{
  "items": [
    {
      "rank": 1,
      "zone_id": "zone-1",
      "team_count": 15,
      "aggregate_points": "485.00",
      "aggregation_method": "sum"
    }
  ],
  "total": 5,
  "page": 1,
  "page_size": 50,
  "has_next": false
}
```

### `GET /api/v1/leaderboards/teams/revealed?event_id=evt-2026` — **LIVE (`ADMIN`/`JUDGE`)**
Adds `revealed_role`, `tie_break_reason`, `round_5_hidden_tests_passed`, `hint_tokens_used`, `rounds_survived`.

### `GET /api/v1/prizes?event_id=evt-2026` — **LIVE (`ADMIN`/`JUDGE`)**
```json
{
  "event_id": "evt-2026",
  "active_impostor_count": 2,
  "total_impostor_count": 15,
  "surviving_impostor_share": "0.133333",
  "bracket": "crewmate_dominant",
  "winners": [
    {"place": 1, "target_role": "crewmate", "team_id": "team-21", "tie_break_status": "resolved", "amount": "5000.00", "currency": null},
    {"place": 2, "target_role": "crewmate", "team_id": "team-16", "tie_break_status": "resolved", "amount": "3000.00", "currency": null},
    {"place": 3, "target_role": "crewmate", "team_id": null, "tie_break_status": "pending_judge", "amount": "2000.00", "currency": null}
  ],
  "tied_candidates_by_place": {"3": ["team-22", "team-23"]},
  "calculation_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "evaluated_at_utc": "2026-12-28T13:00:00+00:00"
}
```

### `GET /api/v1/certificates?event_id=evt-2026` — **LIVE (`ADMIN`/`JUDGE`)**
```json
[
  {
    "certificate_kind": "top_team_in_zone",
    "team_id": "team-21",
    "team_name": "Team 21",
    "zone_id": "zone-1",
    "tie_break_status": "resolved",
    "total_points": "125.00"
  },
  {
    "certificate_kind": "best_detective",
    "team_id": "team-16",
    "team_name": "Team 16",
    "zone_id": "zone-1",
    "tie_break_status": "resolved",
    "total_points": "95.00"
  }
]
```

### `POST /api/v1/judge/tie-breaks/resolve` — **LIVE (`ADMIN`/`JUDGE`)**
Request:
```json
{
  "event_id": "evt-2026",
  "tied_team_ids": ["team-22", "team-23"],
  "ordered_winner_ids": ["team-23", "team-22"],
  "reason": "Cleaner commit history reviewed by panel",
  "idempotency_key": "tbr-r5-001"
}
```
Response `200 OK`: `LeaderboardEntryRevealed` for `"team-23"` with `"tie_break_status": "judge_resolved"`.

### CSV Downloads — **LIVE (`ADMIN`/`JUDGE`)**
- `GET /api/v1/prizes/export.csv?event_id=evt-2026` (`text/csv`, `X-Calculation-SHA256`)
- `GET /api/v1/certificates/export.csv?event_id=evt-2026` (`text/csv`, `X-Calculation-SHA256`)

---

## 6. Member 8 — Audit Log, Queue Metrics & Google Forms/Sheets Fallbacks

### `GET /api/v1/admin/queue/metrics` — **LIVE (`ADMIN`/`JUDGE`/`MODERATOR`)**
```json
{
  "counts_by_status": {"completed": 68, "pending": 7},
  "counts_by_lane_active": {"standard_submission": 7},
  "active_depth": 7,
  "max_queue_depth": 500,
  "utilization_ratio": 0.014,
  "oldest_pending_age_seconds": 3.4
}
```

### `GET /api/v1/admin/audit-events?event_id=evt-2026&limit=50` — **LIVE (`ADMIN`/`JUDGE`)**
```json
[
  {
    "audit_id": "aud-4b7c1e9f0a2d4c88",
    "event_id": "evt-2026",
    "action": "role_leak_voided",
    "actor_id": "admin-1",
    "actor_role": "admin",
    "resource_type": "score_transaction",
    "resource_id": "tx-9e4f21c38a7b4f90",
    "reason": "Role leaked in discussion chat",
    "request_id": "1a2b3c4d",
    "metadata": {"team_id": "team-04", "points_delta": "-15.00"},
    "occurred_at_utc": "2026-12-28T11:02:00+00:00"
  }
]
```

### `POST /api/v1/admin/votes/import-forms-csv` — **LIVE (`ADMIN`/`JUDGE`/zone `MODERATOR`)**
Request:
```json
{
  "event_id": "evt-2026",
  "round_id": "round-4",
  "zone_id": "zone-2",
  "csv_text": "voter_team_id,suspect_team_id,module_id,drop_window\nteam-02,team-07,billing,09:00\nteam-07,Skip,,\n",
  "dry_run": false
}
```
Response `201 Created`:
```json
{
  "event_id": "evt-2026",
  "round_id": "round-4",
  "zone_id": "zone-2",
  "imported_count": 2,
  "skipped_existing_count": 0,
  "dry_run": false,
  "ballot_ids": ["bal-gf-0123456789abcdef01234567", "bal-gf-fedcba9876543210fedcba98"]
}
```

### `GET /api/v1/admin/votes/export.csv?event_id=evt-2026&round_id=round-4&zone_id=zone-2` — **LIVE (`ADMIN`/`JUDGE`/zone `MODERATOR`)**
Returns formula-safe Google Sheets-compatible `text/csv` with `total_valid_votes`, `skip_votes`, `one_third_threshold_met`, `tally_outcome`, and `selected_team_id`.

---

## 7. Members 2 & 3 — Provisional Internal Peer Webhooks (`501 Not Implemented`)

### `POST /api/v1/internal/rounds/start` — **PROVISIONAL (`501`)**
```json
{
  "event_id": "evt-2026",
  "round_id": "round-5",
  "round_number": 5,
  "title": "Final Showdown",
  "chaos_card": "double_time",
  "is_double_time": true,
  "started_at_utc": "2026-12-28T12:00:00+00:00",
  "hard_stop_at_utc": "2026-12-28T12:22:00+00:00",
  "voting_open_at_utc": "2026-12-28T12:27:30+00:00",
  "voting_close_at_utc": "2026-12-28T12:29:00+00:00",
  "round_end_at_utc": "2026-12-28T12:30:00+00:00",
  "idempotency_key": "m2-start-r5-001"
}
```

### `POST /api/v1/internal/rounds/{round_id}/end` — **PROVISIONAL (`501`)**
```json
{
  "event_id": "evt-2026",
  "trigger_type": "hard_stop_score",
  "triggered_at_utc": "2026-12-28T12:22:00+00:00",
  "idempotency_key": "m2-end-r5-hs-001"
}
```

### `POST /api/v1/internal/sabotages` — **PROVISIONAL (`501`)**
```json
{
  "sabotage_id": "sab-r4-z1-002",
  "event_id": "evt-2026",
  "round_id": "round-4",
  "zone_id": "zone-1",
  "impostor_team_id": "team-01",
  "module_id": "billing",
  "drop_window": "09:00",
  "tier": "major",
  "change_type": "wrong_rounding",
  "heat": 2,
  "hidden_test_ids": ["tests/test_sab_billing.py::test_round"],
  "is_cascade": false,
  "is_red_herring": false,
  "is_reactor": false,
  "is_last_stand": false,
  "dropped_at_utc": "2026-12-28T11:09:00+00:00",
  "idempotency_key": "m3-sab-r4-z1-002"
}
```
