# Integration Contracts (PROVISIONAL)

> **Status:** PROVISIONAL — derived from the *Among Us Live Event: member work allocation* PDF (Dec 21, 2026) and the project specification. Do not replace mock adapters with live integrations until both module owners sign off on exact payload shapes, auth headers, and error codes.

| Peer | Direction | Port in `integrations/ports/` | Contract Summary |
| --- | --- | --- | --- |
| **Member 1** (Platform Core, Data, Access) | Pull / Shared DB | `IdentityAndTeamPort` | Team session token verification, roles (`crewmate`, `detective`, `impostor`, staff roles), zone split (5 zones), status (`active`/`ejected`/`ghost`), `hint_tokens_used`. Also calls **Member 6's points ledger function** for Hint Token (`-5 pts`) and Cheating ladder penalty (`-20 pts`). |
| **Member 2** (Round Engine & Live Events) | Inbound trigger + Outbound event | `RoundLifecyclePort` | 30-min round clock: drops `04:00`/`09:00`/`14:00`, clue draft `20:00`, hard stop `22:00` (triggers auto-submit & scoring), voting `27:30–29:00` (triggers tally at `29:00`), Double Time flag (R5), Reactor Meltdown on-demand fix check + resolution (`-10` Crewmate unfixed / `+10` first 3 fixers posted to Member 6 ledger). Receives confirmed ejection result from Member 6. |
| **Member 3** (Sabotage Pipeline & Clues) | Inbound / Pull | `SabotageEventsPort` | `sabotage_events` (module, drop window, change type, tier `minor`/`major`/`critical`, heat, author, `is_cascade`, `is_red_herring`, `is_reactor`). Also calls Member 6's ledger for Smear Tip (`-15 pts`). |
| **Member 4** (`ship` CLI & Deployment) | Inbound multipart | `SubmissionPackagePort` | Auto-submit ZIP at `22:00` and manual retrying `ship submit` with `Idempotency-Key`. Server runs Docker sandbox on the 16 GB event host. |
| **Member 5** (Orbit Mart Content) | Pull / Bundle | `TestManifestPort` | Orbit Mart 5 modules (`billing`, `inventory`, `accounts`, `shipping`, `reports`), R1–R5 releases, organic bugs (severity 1–3), ~15 visible + ~30 hidden tests per release, R5 Double Time test marker, 40 patches, Reactor tests, Red Herrings, Cascade pairs, manifest hashes. |
| **Member 7** (Team Portal Frontend) | Exposed REST | `TeamPortalContractPort` | Upload status, ballots, scores by category/round, leaderboards. **Strict anti-spoiler DTOs** — never expose roles, hidden-test IDs, or unreleased Impostor authorship. |
| **Member 8** (Projector, Mod & Admin Consoles) | Exposed REST | `AdminConsoleContractPort` | Projector leaderboard (zero roles before finale!), Moderator ejection confirmation (tally + 1/3 floor), Admin adjustments w/ mandatory reason, strategy score (max 10), flaky-test override, role-leak voiding, health metrics (queue length), CSV exports, certificates. |

## Phase 2 Detailed Interface Documents
- [Proposed Member 7 Team Portal Contract (PROVISIONAL)](member7_portal_contract.md)
- [Proposed Member 8 Projector/Moderator/Admin Contract (PROVISIONAL)](member8_admin_contract.md)
- Canonical validated models: `src/amongus_m6/domain/contracts.py` (all 16 required models)
- Identifier & enum standards: `src/amongus_m6/domain/identifiers.py` and `src/amongus_m6/domain/enums.py`
- Mock Member 1–5 adapters: `src/amongus_m6/integrations/mocks/__init__.py`

## Note on Stable Identifiers (Phase 2 Upgrade)
In Phase 1, `round_id` was provisionally typed as `int`. Phase 2 standardizes `RoundId`, `TeamId`, `ParticipantId`, `ZoneId`, `EventId`, and entity IDs as validated opaque strings (`^[A-Za-z0-9][A-Za-z0-9._:-]{1,63}$`), paired with `round_number: int` (`1..5`) on `GameRound` and `TeamScore`. This keeps Member 6 compatible whether Member 1/2 emits UUIDs, slugs (`"round-1"`), or stringified integer keys.

## Shared Ledger Entrypoint Requirement
Per the allocation PDF (page 8), Member 6 exposes **one centralized points ledger function/API** used by Members 1, 2, 3, and 8 for all adjustments (Hint Token cost, Smear Tip cost, Reactor penalty & bonus, sanctions, manual judge adjustments, strategy scores, overrides, and role-leak voids), every one with a mandatory non-empty `reason` and audit trail.
