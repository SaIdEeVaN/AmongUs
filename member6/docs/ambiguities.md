# Specification Ambiguities & Decisions Register

Tracked from comparing the Master Project Instruction with the *Among Us Live Event: member work allocation* PDF (Dec 21, 2026). **No scoring rule is invented or silently changed.**

## Clarified by the Allocation PDF
- **App & Modules:** Orbit Mart (Python 3.12 + pytest), 5 modules (`billing`, `inventory`, `accounts`, `shipping`, `reports`).
- **Sandbox packages:** `pytest` + `pytest-timeout`, `20 s` timeout per run.
- **Organic bug severity scale:** `1–3` (`10 × severity` per hidden test passed).
- **Hard stop & round schedule:** `22:00` hard stop (survival share measured at `22:00`), voting `27:30–29:00`, tally at `29:00`.
- **Ledger consumers:** Hint Token (`-5`), Smear Tip (`-15`), Reactor Meltdown unfixed (`-10` Crewmates in zone) / first 3 Reactor fixers (`+10`), Cheating sanction (`-20`).
- **Prize tiers (partial amounts):** `S` = share of Impostor teams active after round 5:
  - `S >= 60%`: top Impostor, second Impostor, top Crewmate
  - `20% <= S < 60%`: top Impostor, top Crewmate, second Crewmate
  - `S < 20%`: top three Crewmates (`5,000 / 3,000 / 2,000`)
- **Mock-round benchmark:** 12 submissions scored in under 3 minutes.

## Still Open (Must Resolve Before Implementing Affected Phases)
1. **Median-of-three aggregation (Phase 2):** Median of *total run score* across 3 runs vs *per-test majority vote* (2-of-3 pass)?
2. **Half-point rounding (Phase 3):** Ghost 50% of `+15` (`7.5`), first-3 bonus (`2.5`), or survival-share products — keep exact decimals (`Numeric(12, 2)`) or round?
3. **Survival-share denominator (Phase 3):** All Crewmate teams (incl. Ghosts & Detectives), active Crewmates only, or affected-zone Crewmates only? Behavior when denominator is `0`?
4. **First 3 sabotage fixers (Phase 2/3):** Server-received order vs scoring completion order? Per `(round, sabotage_event, zone)` or per `(round, zone)`? Are Ghosts eligible for the `+5` bonus/slot at 50%?
5. **Ghost & Impostor bonus scope (Phase 3):** Does Ghost 50% apply to visible-green (`+5`), lint (`+5`), and Double Time? Do Impostors earn visible/lint/sabotage-fix bonuses? Who receives `+15` for a Crewmate ejection (all surviving Impostors, all Impostors, or only voters)?
6. **Reactor bonus interaction (Phase 3):** On Reactor Meltdown, Member 2 lists `+10` for first 3 fixers and Member 6 Module 2 lists `+15` sabotage fix + `+5` first 3 fixers — confirm whether Reactor uses **only** `+10` or stacks with sabotage-fix points.
7. **Strategy score & role-leak scope (Phase 3):** Max 10 strategy score for Impostors only or any team? Role-leak voiding clears whole game, current round, or selected entries?
8. **Red Herring & Last Stand scoring (Phase 3):** Confirm Red Herring contributes 0 points and is excluded from evidence-bonus matching; confirm Last Stand free Critical scores normal Critical points (35 × survival share).
9. **Voting edge cases (Phase 4):** Can teams revise ballots before `29:00`? Confirm `Skip` leading/tying results in no ejection. Confirm `+20` is awarded when voting for a true Impostor even without ejection, and whether `+5` evidence bonus requires a correct suspect vote.
10. **Rankings & Prize details (Phase 5):** Zone leaderboard aggregation (sum vs average vs top-N)? Definition of "best Detective"? Can an Impostor win top team per zone? Exact prize amounts/currency for `S >= 60%` and `20% <= S < 60%` tiers?
11. **Lint baseline & Reactor check mode (Phase 2):** Confirm linter (`ruff` recommended), baseline warnings source (Member 5 manifest), and whether on-demand Reactor fix checks run 1× fast or 3× median.
12. **Shared DB vs API ownership (Phase 2):** Confirm whether Member 6 shares Member 1's SQLite WAL DB directly via Member 1's data-access functions or maintains its own `scoring` tables/DB synced through adapters.
