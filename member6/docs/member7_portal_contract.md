# Proposed Member 7 Interface — Team Portal (PROVISIONAL)

> **Status:** PROVISIONAL — do not treat as frozen until Member 7 (React + Vite + Tailwind frontend) and Member 1 (auth) sign off on exact payload shapes, auth headers, and error codes.

## Security & Anti-Spoiler Guarantees
1. **Authentication:** Every endpoint below (except public non-role leaderboard if enabled) requires the team session token issued by Member 1. Team identity (`team_id`, `zone_id`) is derived strictly from the verified session — never trusted from the request body.
2. **Zero Role Leaks:** Responses on team-facing endpoints use anti-spoiler DTOs (`LeaderboardEntryPublic`, `TestResultPublicResponse`, `TeamScorePublicResponse`) that **structurally omit** `role`, `impostor_team_id`, hidden test names/assertions, and other teams' private votes.
3. **Decimal Precision:** Points and shares are serialized using exact `Decimal` strings (avoiding IEEE 754 JS floating-point drift).
4. **Error Envelope:** All errors use RFC 7807 `application/problem+json` with `request_id`.

## Proposed Endpoints (`/api/v1`)

| Method & Path | Purpose | Request Schema | Response Schema | Auth Scope |
| --- | --- | --- | --- | --- |
| `POST /api/v1/submissions` | Upload/register submission metadata (ZIP multipart added in Phase 3) | `SubmissionIntakeRequest` | `202` `SubmissionAcceptedResponse` | Active/Ghost team |
| `GET /api/v1/submissions/{submission_id}` | Check own submission status | path param | `200` `SubmissionResponse` | Owning team |
| `GET /api/v1/jobs/{job_id}` | Poll durable scoring job status | path param | `200` `SubmissionJobResponse` | Owning team |
| `POST /api/v1/reactor-checks` | Trigger on-demand Reactor fix check | `ReactorCheckRequest` | `202` `SubmissionAcceptedResponse` | Active team in zone |
| `GET /api/v1/teams/{team_id}/score` | View own points breakdown by round & category | path param | `200` `TeamScorePublicResponse` | Owning team (`team_id == caller.team_id`) |
| `POST /api/v1/rounds/{round_id}/ballots` | Cast ballot during `27:30–29:00` window | `BallotCreateRequest` | `201` `BallotReceiptResponse` | Active non-ejected team |
| `GET /api/v1/leaderboards/teams` | View live anti-spoiler team leaderboard (optional `zone_id`) | query params | `200` `LeaderboardEntryPublic[]` | Authenticated team |
| `GET /api/v1/leaderboards/zones` | View live zone standings | query param `event_id` | `200` `ZoneLeaderboardEntry[]` | Authenticated team |

## Example Ballot Request (`POST /api/v1/rounds/round-1/ballots`)
```json
{
  "event_id": "evt-2026",
  "suspect_team_id": "team-07",
  "is_skip": false,
  "module_id": "billing",
  "drop_window": "09:00",
  "idempotency_key": "ballot-r1-team03-001"
}
```
Validation rejects setting both `is_skip: true` and `suspect_team_id`, omitting `suspect_team_id` when `is_skip: false`, self-voting (enforced at service layer), and any unexpected extra field (`extra="forbid"`).

## Current Phase 2 Behavior
All endpoints above are wired into OpenAPI (`/docs`, `/openapi.json`), strictly validate payloads (returning `422 application/problem+json` on invalid input), and return `501 application/problem+json` until persistence/scoring/voting phases are implemented.
