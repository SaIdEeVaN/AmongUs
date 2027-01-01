# Proposed Member 8 Interface — Projector, Moderator & Admin Console (PROVISIONAL)

> **Status:** PROVISIONAL — do not treat as frozen until Member 8, Member 1 (staff RBAC), and Member 2 (round engine) confirm final contracts.

## Role & Anti-Spoiler Matrix
- **Global Projector (`readonly_projector`):** May call **only** `GET /api/v1/leaderboards/teams` and `GET /api/v1/leaderboards/zones` before the finale. **Zero role fields exist in `LeaderboardEntryPublic`**, enforcing the allocation PDF requirement (*"check that the projector carries no role before the finale"*).
- **Zone Moderator (`zone_moderator`):** Confirms or rejects tallied ejections in their zone, reads zone vote tallies, and monitors queue health.
- **Judge (`judge`):** Posts flaky-test overrides, judge strategy scores (cumulative max 10/game), manual ledger adjustments, tie-break resolutions, and reads audit logs.
- **Head Game Master / Admin (`head_game_master`, `admin`):** Role-leak point voiding, finale leaderboard reveal, prize evaluation, certificate feed, full audit log, and exports.

Every mutating privileged endpoint requires a mandatory non-empty `reason` (min 3 non-whitespace chars, no control chars) and `idempotency_key`.

## Proposed Endpoints (`/api/v1`)

| Method & Path | Purpose | Request Schema | Response Schema | Required Role |
| --- | --- | --- | --- | --- |
| `POST /api/v1/ledger/transactions` | Single centralized ledger posting endpoint (also used by Members 1–3) | `ScoreTransactionCreateRequest` | `201` `ScoreTransactionResponse` | `judge` / `admin` / `service_internal` |
| `POST /api/v1/judge/overrides/tests` | Override a flaky test result | `FlakyTestOverrideRequest` | `200` `TestResultJudgeResponse` | `judge` |
| `POST /api/v1/judge/strategy-scores` | Award strategy score (`0 < pts <= 10`, cap 10/game) | `StrategyScoreRequest` | `201` `ScoreTransactionResponse` | `judge` |
| `POST /api/v1/admin/ledger/role-leak-void` | Void role-based points after role leak | `RoleLeakVoidRequest` | `201` `ScoreTransactionResponse[]` | `admin` / `head_game_master` |
| `GET /api/v1/rounds/{round_id}/vote-result` | Inspect zone tally and 1/3 floor status | query `zone_id` | `200` `VoteResultResponse` | `zone_moderator` / `judge` / `admin` |
| `POST /api/v1/moderator/rounds/{round_id}/ejection/confirm` | Confirm or reject ejection (reason required on reject) | `EjectionConfirmRequest` | `200` `EjectionResponse` | `zone_moderator` / `head_game_master` |
| `GET /api/v1/leaderboards/teams` | Projector live leaderboard (no roles) | query params | `200` `LeaderboardEntryPublic[]` | `readonly_projector` / staff |
| `GET /api/v1/leaderboards/teams/revealed` | Finale reveal wall (roles revealed) | query `event_id` | `200` `LeaderboardEntryRevealed[]` | `admin` / `judge` (post-finale only) |
| `GET /api/v1/prizes` | Evaluate post-round-5 prize rule bracket | query `event_id` | `200` `PrizeResultResponse` | `admin` / `judge` |
| `GET /api/v1/certificates` | Certificate list (top per zone + best Detective) | query `event_id` | `200` `CertificateEntryResponse[]` | `admin` / `judge` |
| `POST /api/v1/judge/tie-breaks/resolve` | Record judge ruling on remaining tie | `TieBreakResolutionRequest` | `200` `LeaderboardEntryRevealed` | `judge` |
| `GET /api/v1/admin/audit-events` | Query append-only audit log | query `event_id`, `limit` | `200` `AuditEventResponse[]` | `admin` / `judge` |
| `GET /api/v1/jobs/{job_id}` | Inspect queue job status | path param | `200` `SubmissionJobResponse` | staff |

## Internal Peer Endpoints (Members 2 & 3 → Member 6)
- `POST /api/v1/internal/rounds/start` (`RoundStartRequest`)
- `POST /api/v1/internal/rounds/{round_id}/end` (`RoundEndTriggerRequest` — `hard_stop_score` at `22:00` or `vote_tally` at `29:00`)
- `POST /api/v1/internal/sabotages` (`SabotageEventIngestRequest`)

## Current Phase 2 Behavior
All endpoints validate payloads strictly (`422 application/problem+json` on invalid input) and return `501 application/problem+json` until Phases 3–5 implement execution and persistence. Auth middleware wiring arrives alongside Member 1 contract sign-off.
