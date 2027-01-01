# Member 6 technical readiness audit

## 1. Executive Summary

Submit this as a standalone development milestone. Hold integration acceptance and live use. The strongest evidence covers deterministic game rules, SQLite persistence and local service behavior. The largest gap is between receiving a ZIP and committing the correct final score from real event data. The supplied production configuration cannot start that workflow.

The workspace has no Git metadata. I copied application, tests, migrations, sandbox, scripts, documentation and configuration to a temporary directory, used the repository Python 3.12.16 environment and isolated test databases, and left application code and event data unchanged. This is a correctness and defensive control review. It excludes offensive vulnerability discovery, escape attempts and security certification. No sibling deployments or original allocation PDF were supplied.

### Fresh verification

|Check|Observed result|
|---|---|
|python -m pytest --cov=amongus_m6 --cov-branch|222 passed, 4 skipped, 0 failures in 18.85 s. Includes API, RBAC, ledger, simulation, queue, fallback and backup suites.|
|Coverage JSON|5,732/6,135 statements (93.43%), **1,078/1,372 branches (78.57%)**. Combined 90.72% clears configured 80% gate. README labels combined coverage as branch coverage.|
|ruff check src tests and ruff format --check src tests|Both exit 0. Root CLI, scripts and harness outside these targets.|
|python -m mypy --strict|Success across 87 source files.|
|python -m bandit -c pyproject.toml -r src|Zero reported issues, zero skipped files. Limited to static rules in src.|
|OpenAPI|Parsed docs/openapi.json equals amongus_m6.main.app.openapi(). Five handlers still explicitly defer work.|
|Alembic|SQLite upgrade, downgrade and re-upgrade passed through 0004. PostgreSQL dialect generation only.|
|Extra SQLite ballot experiment|Used tests/integration/test_voting_service.py::_setup_voting on a new DB, 12 barrier-synchronized threads calling cast_ballot for team-01 against team-00 in round-2 with distinct keys. One accepted, 11 ConflictError. Single process, mock identity, fixed clock.|
|docker compose config -q|Development passed. Production example failed without required INTERNAL_SERVICE_TOKEN. With disposable DATABASE_URL, REDIS_URL and INTERNAL_SERVICE_TOKEN interpolation passed. No images started.|
|Live Docker|NOT RUN. docker info and ps could not reach /var/run/docker.sock. All four skips in tests/security/test_docker_sandbox_live.py at lines 74, 92, 105 and 118.|
|Live PostgreSQL and Redis|NOT RUN. pg_isready returned no response, no local TCP listeners observed on 5432 or 6379, no redis-cli or designated test endpoints. No live SKIP LOCKED, Redis, PostgreSQL restore or multi-process result.|

## 2. Readiness Scorecard

Scores weight delivery through the actual runtime alongside local correctness. They are engineering judgments, not completion percentages.

|Area|/10|Basis|
|---|---:|---|
|Sandbox|5|ZIP checks, runner and lease code tested locally. Missing deployed consumer and isolation evidence.|
|Scoring|7|Good arithmetic coverage. Default worker context omits event awards.|
|Ledger|7|Append-only SQLite, compensation and contention tests. Cross-process serialization outstanding.|
|Voting|7|Local eligibility, tally, moderation and duplicate tests. Callback recovery unproven.|
|Leaderboards|6|Separated DTOs and persisted metrics. Survival share always zero in normal metrics loader.|
|Prizes|7|Exact bracket boundaries, vacant slots, fingerprints. Winners depend on incomplete metrics and policy.|
|API quality|6|Snapshot matches and validation tested. Five deferred handlers and opaque round ID mismatch.|
|Security|5|Defensive defaults, RBAC and static checks. Live identity and execution boundary unverified.|
|Performance|4|Synthetic burst has multi-second tails and 110 rejections.|
|Database|6|SQLite migrations and recovery exercised. Production driver and live concurrency outstanding.|
|Integration readiness|3|Provisional ports, mock construction and no peer acceptance.|
|Operational readiness|3|SQLite runbook and monitoring basics. Production boot, worker host and failover unproved.|

## 3. Feature Verification Matrix

Implementation paths below start at `src/amongus_m6/` unless identified as repository root. Test keys refer to exact file stems in the evidence index at the end. PASS means the stated local behavior has implementation and executed evidence. PARTIAL identifies a narrower test, policy dependency or missing runtime link. FAIL identifies a concrete implementation conflict. NOT RUN marks absent execution evidence. NOT IMPLEMENTED marks missing behavior. Related tests on incomplete rows cover only the indicated component.

|Expected behavior|Implementation file and symbol|Test key|Result|Limit or observation|
|---|---|---|---|---|
|Authenticated ZIP upload, replay and queue admission|services/submission_service.py submit_archive|submission_service, worker_pool|PASS|Local key and archive digest reuse, depth guard.|
|Traversal, unsafe entries, expansion limits and allowlist|sandbox/zip_validator.py validate_submission_zip, _normalize_member_path, _check_unix_mode|zip_validator|PASS|Local fixtures only.|
|Pristine test packaging and hidden data protection|sandbox/bundle_builder.py build_sandbox_bundle, root sandbox/harness/run_tests.py main|bundle_builder, api_contracts|PARTIAL|Bundle and DTO checks do not establish runtime confidentiality.|
|Network off, read-only FS, 256 MB, 1 CPU, 128 PIDs, 20 s timeout|sandbox/docker_runner.py build_run_argv, execute_bundle|docker_runner, seccomp_and_dockerfile|PARTIAL|Argument and process tests only.|
|Live isolation and limit enforcement|same runner, root sandbox/Dockerfile.runner|docker_sandbox_live|NOT RUN|All four skipped.|
|Four workers, durable retries, backoff, lease recovery|workers/scoring_worker.py start, _worker_loop, queue/db_queue.py claim_next_job, recover_expired_leases|worker_pool, security_and_reliability|PARTIAL|Local pool works. No shipped worker start path.|
|Three-run median|domain/scoring/median.py aggregate_median_of_three, services/scoring_integration.py score_submission|scoring/median, scoring_integration|PASS|Per-test majority with simulated execution.|
|Reactor verification|services/scoring_integration.py run_reactor_fix_check, api/v1/contracts/submissions.py request_reactor_check|scoring_integration, api_contracts|PARTIAL|Service defaults to three runs. HTTP returns 501.|
|Reasoned flaky override|services/admin_service.py override_flaky_test|admin_apis|PARTIAL|Audited result edit. No automatic ledger correction here.|
|Organic 10 × severity, sabotage +15|domain/scoring/crewmate.py score_organic_bug_fixes, score_sabotage_fixes|scoring/crewmate_scoring|PASS|Per eligible test and sabotage claim.|
|First three in zone +5|same score_sabotage_fixes, services/scoring_integration.py score_submission|scoring/crewmate_scoring, scoring_integration|PARTIAL|Requires supplied ranks.|
|Visible green +5, clean lint +5, survival +5|domain/scoring/crewmate.py calculate_crewmate_round_items, sandbox/lint_checker.py check_submission|scoring/crewmate_scoring, lint_checker|PARTIAL|Local rules pass. Baseline and survival need authoritative input.|
|Ghost 50%, Detective as crew|domain/scoring/ghost.py calculate_ghost_round_items, domain/scoring/crewmate.py calculate_detective_round_items|scoring/ghost_and_detective_scoring|PASS|Half fix credit, bonus scope provisional.|
|R5 marked Double Time|domain/scoring/crewmate.py score_organic_bug_fixes, score_sabotage_fixes|scoring/crewmate_scoring, scoring/impostor_scoring|PASS|Local multiplier, needs actual manifest.|
|Impostor 10/20/35 × share, floor 0.3, cascade ×1.5|domain/scoring/impostor.py sabotage_base_points, calculate_survival_share, calculate_impostor_round_items|scoring/impostor_scoring|PASS|Formula given explicit counts and flags.|
|Impostor +20 survival, +15 crew ejection, half organic|same calculate_impostor_round_items|scoring/impostor_scoring|PARTIAL|Local rules only. No production event context.|
|Precision, duplicate line items and stacking|domain/scoring/scoring_rules.py quantize_points, quantize_share, domain/scoring/calculator.py _dedupe_line_items|scoring/calculator, scoring/impostor_scoring|PARTIAL|Decimal half-up at 2 and 6 places. Final submission and Reactor stacking unresolved.|
|Strategy cap 10/game and role-leak compensation|services/ledger_service.py _post_in_session, award_strategy_score, void_role_leak_points|ledger_service|PASS|SQLite concurrent cap and repeated void tests.|
|Immutable transactions, mandatory reasons, RBAC, replay and reversal|services/ledger_service.py post_transaction, reverse_transaction, repositories/ledger_repo.py append, root migrations/versions/0001_initial_schema.py upgrade|ledger_service, repositories, security_and_reliability|PASS|Local service and DB protections.|
|Chain continuity and tamper detection|services/audit_service.py append_in_session, verify_chain|audit_chain_full|PASS|550 audit events. Chain covers audit records, no independent external checkpoint demonstrated.|
|Concurrent PostgreSQL ledger and queue|db/session.py write_transaction, queue/db_queue.py claim_next_job|migrations, remediation_guards|NOT RUN|Offline SQL checks only.|
|27:30 inclusive to 29:00 exclusive, one active voter per team, exclude ejected|domain/voting.py is_voting_window_open, services/voting_service.py cast_ballot|voting_engine, voting_service|PASS|Also passed extra duplicate experiment.|
|Skip, ties, one-third floor|domain/voting.py tally_ballots, meets_one_third_floor|voting_engine, voting_service|PASS|Valid ballots including Skip form denominator.|
|Correct +20, evidence +5, exclude Red Herring|domain/voting.py calculate_voting_bonuses|voting_engine|PASS|Policy assumptions in §8.|
|Moderator confirm or reject|services/voting_service.py confirm_or_reject_ejection|voting_service|PARTIAL|Mock notification only.|
|Public spoiler filtering, zones, restricted reveal|api/v1/contracts/rankings.py get_public_team_leaderboard, get_zone_leaderboard, get_revealed_team_leaderboard|api_contracts, ranking_service|PASS|Local schemas and roles. No projector test.|
|Crew and Impostor comparator|domain/rankings.py _same_role_tie_key|rankings_engine|PASS|Explicit metric inputs.|
|Persisted tie metrics|services/metrics_service.py load_event_tie_break_metrics|persisted_tie_break_metrics|FAIL|Impostor share forced to zero.|
|Judge ruling and persistence|services/prize_service.py resolve_tie_break, root migrations/versions/0004_tie_break_append_only_triggers.py upgrade|prize_service, migrations|PASS|Local equal-score ruling and immutable storage.|
|Three prize brackets, unknown amounts left empty|domain/prizes.py determine_prize_bracket, _bracket_slot_plan, evaluate_prizes|prizes_engine, prize_service|PASS|Boundaries, shortages and unresolved ties covered with supplied data.|
|Top zone and Best Detective|domain/prizes.py generate_certificate_list|prizes_engine|PARTIAL|Working default policy awaits approval.|
|Safe CSV and SHA-256 fingerprint|domain/prizes.py sanitize_csv_cell, render_prizes_csv, render_certificates_csv, _canonical_input_digest|prizes_engine|PASS|Calculation inputs fingerprinted. No signing guarantee.|
|USB manual scoring|root score.py main, domain/manual_fallbacks.py pack_usb_submission_folder|manual_fallbacks|PARTIAL|Dry run and mocked sandbox. Live CLI scoring NOT RUN.|
|Forms CSV import and Sheets export|domain/manual_fallbacks.py parse_google_forms_votes_csv, render_votes_sheets_csv, services/admin_service.py import_google_forms_csv|manual_fallbacks, admin_apis|PASS|Local CSV interchange, no external Google session.|
|Round start/end and sabotage ingestion|api/v1/contracts/internal.py trigger_round_start, trigger_round_end, ingest_sabotage_event|api_contracts|NOT IMPLEMENTED|Explicit deferred handlers.|
|Live peer binding and Redis|core/container.py build_container|adapters, config|NOT IMPLEMENTED|Mock adapters and DB queue only. Redis optional if deployment uses DB.|

## 4. Critical Bugs

These findings follow from source unless an execution result is explicitly recorded. Severity reflects event impact. Potential races are review risks pending live verification.

|ID and severity|Evidence and location|Impact and recommended correction|
|---|---|---|
|B1 Critical|core/config.py Settings._validate_invariants forbids production mocks. core/container.py _ensure_adapter_supported rejects non-mocks and build_container constructs mocks, rejects default enabled sandbox and Redis. Root docker-compose.prod.example.yml selects live and Redis, leaves peer defaults and comments out the worker. Root Dockerfile installs base package without pyproject.toml postgres extra.|No supported production startup through this configuration. Implement live adapter injection, install psycopg, select DB queue, supply explicit peer settings and smoke-test the built image with real dependencies. Preserve fail-closed validation.|
|B2 Critical|main.py create_app/lifespan does not launch a consumer. workers/scoring_worker.py start exists separately. sandbox/staging.py save_archive and read_archive use local files. Production API root is read-only with no shared staging volume specified.|Even with startup repaired, uploads need writable storage and the separate worker must retrieve identical bytes. Ship a dedicated worker command, durable artifact transport with digest verification and a submit-to-score canary.|
|B3 Critical|api/v1/contracts/internal.py lines 99,114,126 and api/v1/contracts/submissions.py lines 223,241 raise NotImplementedContractError. tests/contract/test_api_contracts.py::test_valid_contract_payloads_return_501_not_fake_scores explicitly expects deferred behavior.|Start/end, sabotage, metadata-only submit and Reactor cannot be treated as working routes. Implement authenticated, replay-safe triggers and Reactor results. Retire metadata-only intake if Member 4 adopts multipart exclusively.|
|B4 High|services/scoring_integration.py SandboxJobProcessor.process defaults to IntegratedScoringContext with no ranks, no sabotage outcomes, false survival and zero ejections. score_submission uses provided rank lookup.|Valid-looking scores can omit bonuses or entire Impostor awards. Freeze authoritative round inputs at hard stop, compute ordered ranks and finalize post-vote awards separately. Block finalization on missing required facts.|
|B5 High|services/metrics_service.py load_event_tie_break_metrics lines 64–65 and 168 always supply _ZERO_SHARE. domain/rankings.py _same_role_tie_key consumes that field.|Two equal-score Impostors with equal survival rounds lose the next comparison. Store Member 3 outcomes and test a prize decided solely by cumulative share.|
|B6 High|api/v1/contracts/scoring.py get_team_score lines 277–284 extracts the final digit 1–5. docs/integration_contracts.md permits opaque round IDs.|A round called finale disappears from the breakdown. A round-2 record with opaque ID ending in 5 appears in round 5. Resolve via GameRound.round_number and test IDs unrelated to ordinal.|
|B7 High|services/admin_service.py override_flaky_test edits the result and records audit/idempotency data without reconciling points. workers/scoring_worker.py _persist_idempotent_scores silently skips existing keys. domain/scoring/scoring_rules.py build_scoring_idempotency_key scopes by event, round, team, event type and reference.|A changed result can leave old totals. Different submissions can contribute different fixes cumulatively if all jobs post independently. Agree final-versus-best policy, calculate a versioned authoritative result and post compensating deltas. Test pass→fail, fail→pass, retries and two disjoint uploads.|
|B8 High|workers/scoring_worker.py _execute_one_job persists scores before complete_job in separate transactions. _persist_idempotent_scores does not check current lease ownership. services/voting_service.py confirm_or_reject_ejection calls notify_ejection_confirmed after persistence.|A lease transition can leave stale points, or a callback failure can leave peers out of sync. Fence ownership and commit scores plus completion atomically. Store ejection notifications in a transactional outbox with deduplicated delivery and reconciliation.|

## 5. Security Findings

Defensive assurance gaps below are distinct from demonstrated exploitation. B1–B3 and B7–B8 also affect availability and integrity.

|Severity|Control evidence and location|Residual impact and required action|
|---|---|---|
|High|sandbox/docker_runner.py build_run_argv uses UID 65534, no network/IPC, read-only filesystem, dropped capabilities, no new privileges, seccomp and bounded resources. No participant host mount or Docker socket in that argv. Root docker-compose.yml API has no socket. Root sandbox/harness/run_tests.py main executes submitted modules with pristine tests.|Host separation, egress, kernel containment and hidden-test confidentiality remain unverified. Use a dedicated disposable host, restricted runtime and daemon permissions, external egress policy, minimal secrets, protected test storage and staff-only raw results. Require live isolation tests and independent boundary review.|
|High|services/audit_service.py append_in_session reads the latest hash through repositories/audit_repo.py get_latest_hash_and_seq. services/ledger_service.py _post_in_session reads a strategy sum before writing. db/session.py write_transaction serializes SQLite writes locally, delegates PostgreSQL to database transactions.|Concurrent PostgreSQL writers may observe the same head or cap balance. Verify per-event chain serialization and team-level cap locking or serializable retries. Stress multiple processes and verify every chain, sum and reversal after retries. Preserve independent audit checkpoints.|
|High|core/container.py build_container binds mock identity. services/submission_service.py get_submission and get_job, services/admin_service.py _require_zone_access and services/ranking_service.py get_revealed_team_leaderboard rely on trusted identity data.|Live auth, role changes and cross-team or cross-zone object authorization remain unverified. Require Member 1 session expiry, revocation, role and ownership acceptance tests across every object route.|
|Medium|api/middleware.py MaxRequestBodySizeMiddleware.__call__ checks declared length. api/v1/contracts/submissions.py _read_upload_bounded limits file reads. RateLimitMiddleware._allow keeps process-local state.|Total ingress and fleet-wide admission remain deployment dependencies. Enforce streaming byte limits and timeouts at ingress, shared quotas and explicit retry behavior. Measure legitimate shared-network traffic.|
|Medium|db/backup.py backup_sqlite_database and verify_sqlite_backup cover SQLite snapshots. scripts/backup_sqlite.py run_restore_check exercises a local restore path. docs/disaster_recovery.md separately requires staged archives.|A DB-only recovery can strand jobs. Coordinate snapshots with immutable ZIP manifests, restricted off-host storage and measured restore drills including PostgreSQL WAL.|
|Low|core/logging.py _redact_event and _redact_mapping have local logging tests. No deployment log pipeline supplied.|Verify proxy, worker and exception logs omit tokens, uploaded source and hidden results. Restrict retention and access.|

Additional control review found ORM-based ledger reads/writes in repositories/ledger_repo.py append and list_event_score_rows, validated schema settings in core/config.py _validate_database_schema, defensive ZIP validation, upload deduplication, append-only triggers and CSV sanitization. No exhaustive SQL injection, secret leakage or authorization assurance follows from those checks. Compare ledger rows with audit records during recovery. A valid audit chain alone cannot prove that every business event was submitted.

## 6. Performance and Capacity Assessment

Historical evidence only, from load_tests/latest_results.json dated 2026-12-28 04:27 UTC and load_tests/run_benchmark.py. One Uvicorn process, SQLite WAL, simulated sandbox. Each stage lasted only 6.08–9.33 seconds. No fresh live load run.

|Clients|Requests/s|p50 / p95 / p99 ms|Errors|CPU, single-core equivalent|Peak RSS MB|
|---|---:|---|---:|---:|---:|
|25|285.67|27.83 / 100.19 / 130.30|0/1738|100.10%|100.69|
|50|214.33|112.18 / 482.64 / 693.61|0/1338|78.81%|104.02|
|100|98.52|486.78 / 3164.05 / 4503.66|0/622|36.90%|105.02|
|150|113.02|596.48 / 4567.44 / 5760.79|0/1011|45.61%|109.39|
|150 burst|82.71|1315.20 / 6025.18 / 7424.83|110/772 (14.25%)|35.03%|109.89|

All 110 errors were 429. The burst has 75 responses with 201 and 24 with 202. Aggregate status counts cannot distinguish rate limiting from queue pressure per request. The 75 ballot requests had p50/p95/p99 of 517/2862/2987 ms. The 75 burst uploads measured 4780/7425/7495 ms. Team leaderboard p95 reached 4672 ms at 150 and 5581 ms during burst. Falling CPU alongside rising latency warrants tracing lock waits, synchronous work in async routes, pool waits and client scheduling before assigning causality.

The historical restart retained depth 500/500. Two expired leases were reclaimed and four unique recovery jobs processed. The separate four-worker simulation recorded 12 unique completions, 12 ledger entries, no duplicates, 13.61 s elapsed, 9.07 s maximum wait and 99.23% theoretical utilization at 4.5 s/job. This excludes actual image startup, lint, resource contention and hidden test runtime. The fresh five-round simulation also uses substitutes.

**Deadline budget.** With 75 simultaneous jobs and four workers there are 19 waves. At 4.5 seconds each that is 85.5 seconds under ideal scheduling. Three sequential 20-second runs per job can take 1,140 seconds across the batch before overhead. If results are needed between 22:00 and 27:30, the 330-second budget allows about 17.37 seconds per wave including overhead. Even 12 timeout-heavy jobs consume the full three-minute benchmark before overhead. Four concurrent containers alone permit about 1 GiB and four CPU equivalents, excluding host, API, database and worker overhead.

Use SQLite for standalone testing and rehearsed fallback. Require live PostgreSQL validation for the proposed multi-host event design. SQLite single-writer serialization and current tails leave insufficient evidence for sign-off. PostgreSQL alone does not guarantee acceptable latency. Rehearse five rounds, five zones, 75 real ZIPs at cutoff, 150 portal sessions, moderator activity and 75 ballots. Track accepted IDs through final scores, retry 429s within deadlines, measure queue age, worker utilization, resource peaks, lock waits, p99 and reconciliation after forced service restarts. Require no lost accepted work or duplicate awards and committee-approved deadline and latency targets.

## 7. Integration Readiness

All seven contracts are **provisional** in docs/integration_contracts.md. Port definitions are in integrations/ports/__init__.py and mock implementations in integrations/mocks/__init__.py. docs/openapi.json describes Member 6. No signed upstream schemas were supplied. For **each** peer, authentication compatibility is unverified, peer payload compatibility is NOT RUN and end-to-end integration is NOT RUN. Local test coverage is identified separately.

|Member|Schema and adapter status|Local evidence and remaining blocker|
|---|---|---|
|1|IdentityAndTeamPort, domain/contracts.py Team, local ledger API. Mock only.|adapters, ledger_service. Agree bearer/session validation, team status transitions, zone IDs, staff scopes, DB ownership and hint/sanction keys.|
|2|RoundLifecyclePort, api/v1/schemas/internal.py and voting.py. Mock callback.|api_contracts, voting_service. Start/end and Reactor deferred. Agree clock source, hard stop, callback acknowledgement and retry.|
|3|SabotageEventsPort, internal.py ingestion schema, mock list.|scoring_integration. Ingest deferred. Port lacks authoritative survival-share feed. Agree affected cohort, author, IDs, cascade and evidence fields.|
|4|SubmissionPackagePort, api/v1/schemas/submissions.py, working multipart route, mock package provider.|submission_service. Use /api/v1/submissions/upload, not deferred /api/v1/submissions. Confirm Idempotency-Key, file naming, cutoff and 429 retry with ship.|
|5|TestManifestPort and TestManifest, mock bugs and bundles in tests.|bundle_builder, lint_checker, scoring_integration. Validate real releases, normalized test IDs, manifest digests, Ruff baseline, Reactor and R5 marks.|
|7|TeamPortalContractPort version interface, docs/member7_portal_contract.md, local REST DTOs.|api_contracts, ranking_service. Fix B6, verify decimal serialization, status polling, category visibility and ballot errors with portal.|
|8|AdminConsoleContractPort version interface, docs/member8_admin_contract.md and staff REST routes.|admin_apis, prize_service. Validate moderator zone scope, reveal timing, pending ties, adjustment reasons, projector and exports with real accounts.|

The opaque string versus ordinal problem is demonstrable locally. Additional claims about incompatible sibling field names or data types require their actual schemas. Pin example requests, responses, auth headers and error contracts in shared CI before declaring compatibility.

## 8. Specification Ambiguities

Against docs/ambiguities.md, the following defaults need explicit committee approval. Record the decision and a versioned fixture for each.

- **Aggregation and precision.** Per-test two-of-three majority, points rounded half-up to hundredths, shares to millionths. Confirm calculation order and whether total-run median was intended.
- **Survival.** calculate_survival_share uses supplied failing/total counts with a 0.3 floor, including a policy allowing a zero denominator floor. Decide zone versus global, Ghost and Detective participation, and exact 22:00 snapshot.
- **Rank and stacking.** Specify first-three order by receipt or completion, event and zone scope, equal timestamps, Ghost eligibility and resubmission replacement. Reactor has independent +10 and −10 ledger methods alongside generic +15/+5 fix logic. No agreed exclusive or additive rule. Define penalty recipients and one versus three checks.
- **Roles.** Ghosts get half fixes, no survival, first-three or visible/lint awards by default. Impostors receive half organic credit with marked Double Time enabled by policy. Confirm marked sabotage eligibility, bonus exclusions, +15 ejection recipients, strategy eligibility, and whole-game versus round-specific role-leak voiding.
- **Voting.** One immutable ballot, valid-vote denominator including Skip, Skip leading or tying prevents ejection, correct vote can score absent ejection, evidence requires correct suspect and excludes Red Herring. Confirm Last Stand tier handling and whether quorum instead counts all active teams.
- **Standings.** Zone default sum. Crew and Detective use R5 hidden passes descending, hints ascending then earlier final submission. Impostors use rounds survived then cumulative survival share descending. Confirm missing metrics, mixed-role ties, judge precedence and finale release gate.
- **Awards.** Active Impostors divided by all Impostors determines the bracket. At ≥60% slots are Impostor, Impostor, crew. At ≥20% and <60% they are Impostor, crew, crew. Below 20% they are crew at 5,000 / 3,000 / 2,000. Other amounts and currency remain unspecified. Zero Impostors raises an error. Confirm eligibility of non-active but non-disqualified winners, zone certificates including Impostors and Best Detective by ranked score.
- **Ownership.** Agree Member 1 DB boundary, Member 5 baseline distribution and final authority for score corrections before freezing contracts.

## 9. Missing Features and Technical Debt

An operator can run local checks and SQLite recovery exercises. The supplied artifacts do not support an independently recoverable live deployment today.

- Root .env.example defaults to mock, DB queue and disabled sandbox. core/config.py validates deployed secrets and forbids wildcard CORS. Supply managed credentials, exact portal origins, TLS termination, rotation and a tested gateway configuration. No live TLS or CORS verification performed.
- core/container.py check_readiness requires DB and queue and treats disabled sandbox as optional. A healthy API can coexist with zero consumers. Add worker heartbeat age, oldest job, dead letters, scoring completion lag, notification backlog and backup freshness alerts with named owners.
- Root scripts/amongus-backup.service and .timer plus docs/disaster_recovery.md provide a SQLite procedure. The ≤60 s recovery point and <3 min recovery time are targets. PostgreSQL backups, standby promotion, staged ZIP recovery, secret restoration and failback need a timed rehearsal. Freeze writes, reconcile IDs and balances, verify chain and pending notifications, then reopen.
- Replace stale phase messages in core/container.py, correct README coverage terminology, document supported deployment profiles and keep a single versioned rule register. Live Forms/Sheets interoperability and offline score reconciliation require rehearsal.

## 10. Recommended Fix Order

|Priority|Work and exit evidence|
|---|---|
|P0 — Must fix before integration|Resolve score-affecting policies. Repair B1–B8, including live adapter selection, authoritative inputs, worker delivery, score corrections, ordinal mapping and reliable callbacks. Prove one real submission through score, vote, correction, standings and prize on shared fixtures.|
|P1 — Must fix before event deployment|Validate live Docker isolation on dedicated hosts, PostgreSQL contention and lease fencing, real identity, TLS, quota behavior, five-round load, backups and failover. Exercise manual fallback and reconcile every accepted record.|
|P2 — Important improvements|Extend partial branch coverage in worker errors and voting, automate snapshot drift checks, add long-duration trend reporting and operator drills.|
|P3 — Optional improvements|Consider Redis wake-ups only if measured DB polling warrants them. Automate evidence packaging for future releases.|

## 11. Final Readiness Decision

**DEVELOPMENT READY — Independent modules work, but important validation remains.**

The local tests justify submitting the independent backend for engineering review. They cannot establish a working production boot path, a complete live score, correct peer delivery or event capacity. Keep participant traffic and real prize decisions off this build until the P0 and P1 acceptance evidence exists.

### Evidence index for §3

Each key omits the test_ prefix and .py suffix. Names below are exact top-level test functions from the audited files. Parameterization expands the case count. The Docker file contains all four skips. This index identifies related tests, without implying every branch was exercised.

- `tests/contract/test_adapters.py` — `test_mock_adapters_fail_closed_and_implement_contracts`, `test_seeded_mock_member_1_to_5_adapters`, `test_container_rejects_unimplemented_phase_features`
- `tests/contract/test_api_contracts.py` — `test_openapi_documents_all_phase2_contract_routes_and_models`, `test_anti_spoiler_public_schemas_exclude_secret_fields`, `test_valid_contract_payloads_return_501_not_fake_scores`, `test_invalid_contract_payloads_rejected_with_422`
- `tests/integration/test_admin_apis.py` — `test_unauthorized_users_cannot_modify_scores_or_voting`, `test_admin_ledger_strategy_void_and_flaky_override_flows`, `test_google_forms_import_and_sheets_export_flows`
- `tests/integration/test_api_health.py` — `test_health_and_liveness_endpoints`, `test_readiness_endpoint_ready_with_disabled_sandbox`, `test_readiness_returns_503_when_queue_or_sandbox_unavailable`, `test_readiness_returns_503_when_database_fails`, `test_system_info_and_openapi`, `test_docs_disabled_in_production`, `test_request_id_sanitization_and_problem_details`, `test_content_length_middleware_guards`, `test_app_error_and_unexpected_exception_handlers`
- `tests/integration/test_audit_chain_full.py` — `test_full_hash_chain_550_events_and_tamper_detection`
- `tests/integration/test_db_sqlite_wal.py` — `test_sqlite_wal_pragmas_and_directory_creation`, `test_base_metadata_uses_deterministic_naming_convention`
- `tests/integration/test_full_five_round_simulation.py` — `test_full_75_team_150_user_five_round_simulation`
- `tests/integration/test_ledger_service.py` — `test_cross_member_ledger_operations_and_balance_reconciliation`, `test_rbac_enforcement_for_manual_and_privileged_operations`, `test_idempotency_returns_existing_and_rejects_payload_mismatch`, `test_reversal_and_role_leak_voiding_never_mutate_or_double_apply`, `test_concurrent_strategy_cap_duplicate_burst_and_mixed_updates`
- `tests/integration/test_migrations.py` — `test_sqlite_migration_upgrade_downgrade_upgrade`, `test_postgres_offline_migration_generates_valid_dialect_sql`, `test_sqlite_tie_break_rulings_append_only_triggers`
- `tests/integration/test_persisted_tie_break_metrics.py` — `test_http_leaderboards_and_prizes_use_persisted_tie_break_metrics`
- `tests/integration/test_prize_service.py` — `test_prize_certificate_and_export_endpoints_enforce_rbac`, `test_all_three_prize_brackets_over_http`, `test_tie_break_persistence_idempotency_and_csv_exports_audit_chain`
- `tests/integration/test_ranking_service.py` — `test_leaderboards_recalculate_after_corrections_paginate_and_hide_roles`
- `tests/integration/test_repositories.py` — `test_submission_job_test_result_persistence_and_restart_survival`, `test_ledger_exact_decimals_duplicates_and_append_only_triggers`, `test_voting_ejection_audit_and_idempotency_persistence`, `test_concurrent_reads_and_controlled_writes_under_sqlite_wal`, `test_write_transaction_rolls_back_on_error`
- `tests/integration/test_scoring_integration.py` — `test_end_to_end_crewmate_impostor_and_ghost_scoring`, `test_missing_metadata_integrity_error_and_infra_retry`
- `tests/integration/test_submission_service.py` — `test_http_upload_auth_dedupe_isolation_cancel_and_restart_survival`, `test_state_machine_auto_hard_stop_and_lease_recovery`
- `tests/integration/test_voting_service.py` — `test_valid_ejection_duplicate_ejected_late_and_moderator_confirm`, `test_below_threshold_tie_skip_majority_and_moderator_rejection`
- `tests/integration/test_worker_pool.py` — `test_four_workers_process_concurrently_and_dedupe_scores`, `test_priority_lanes_fencing_backoff_crash_recovery_and_dead_letter`, `test_backpressure_non_blocking_upload_and_admin_metrics`
- `tests/security/test_docker_sandbox_live.py` — `test_live_normal_tests_execute`, `test_live_infinite_loop_times_out_and_cleans_up`, `test_live_memory_exhaustion_contained`, `test_live_network_and_host_files_blocked`
- `tests/security/test_security_and_reliability.py` — `test_every_live_protected_endpoint_rejects_unauthenticated_caller`, `test_rate_limits_separate_api_and_uploads_and_exempt_health`, `test_non_reversal_with_reverses_transaction_id_rejected`, `test_sqlite_online_backup_verify_tamper_detection_and_restore`, `test_worker_crash_recovery_reclaims_expired_lease_once`, `test_database_failure_recovery_and_graceful_shutdown`, `test_malformed_zips_and_malicious_python_sandbox_defenses`, `test_unauthorized_roles_cannot_modify_scores_or_voting`
- `tests/unit/scoring/test_calculator.py` — `test_scoring_package_has_no_fastapi_docker_or_sqlalchemy_imports`, `test_calculator_is_deterministic_across_input_ordering`, `test_disqualified_team_scores_zero_and_impostor_routes_correctly`, `test_to_score_transactions_prevents_duplicate_ledger_posting`
- `tests/unit/scoring/test_crewmate_scoring.py` — `test_organic_bug_fix_severity_multiplier`, `test_never_infers_severity_from_test_name`, `test_organic_rejects_non_organic_bug_kind`, `test_sabotage_fix_and_first_three_boundaries`, `test_sabotage_duplicate_and_invalid_rank_guards`, `test_visible_green_lint_clean_and_survival_bonuses`, `test_double_time_applies_only_to_marked_test_in_round_5`
- `tests/unit/scoring/test_ghost_and_detective_scoring.py` — `test_detective_scores_identically_to_crewmate`, `test_ghost_scores_exact_50_percent_on_fix_points`, `test_ghost_policy_toggles_for_ambiguous_bonuses`, `test_ghost_cannot_earn_survival_bonus`
- `tests/unit/scoring/test_impostor_scoring.py` — `test_sabotage_tier_base_points`, `test_survival_share_and_floor`, `test_survival_share_invalid_inputs`, `test_impostor_sabotage_cascade_rounding_invariant`, `test_impostor_minimum_floor_survival_ejection_and_50pct_organic`
- `tests/unit/scoring/test_median.py` — `test_median_of_three_majority_pass_and_flaky_resolution`, `test_missing_test_treated_as_error_not_passed`, `test_integrity_error_propagates_to_all_tests`, `test_empty_runs_rejected`
- `tests/unit/test_backup_scheduler.py` — `test_backup_script_once_mirror_verify_and_restore_check`
- `tests/unit/test_bundle_builder.py` — `test_bundle_overlays_pristine_tests_separately_from_source`, `test_bundle_rejects_unsafe_pristine_test_paths`, `test_bundle_rejects_short_nonce_and_empty_tests`
- `tests/unit/test_clock_and_security.py` — `test_fixed_clock_requires_timezone_and_advances`, `test_system_clock_returns_utc_aware_datetime`, `test_constant_time_equals`, `test_domain_scoring_is_decoupled_from_fastapi_docker_and_db`
- `tests/unit/test_config.py` — `test_default_settings_contain_no_hardcoded_secrets`, `test_valid_production_settings_pass`, `test_production_rejects_unsafe_configuration`, `test_blank_optional_secrets_and_redis_coerce_to_none`, `test_settings_invariants_reject_invalid_values`, `test_get_settings_is_cached_and_strips_trailing_slash`
- `tests/unit/test_docker_runner.py` — `test_build_run_argv_enforces_all_hardening_controls`, `test_sanitized_cli_env_strips_secrets`, `test_normal_execution_parses_framed_outcomes_and_cleans_up`, `test_timeout_kills_and_cleans_up_container`, `test_oom_kill_detected_and_cleaned_up`, `test_missing_or_forged_nonce_returns_integrity_error_and_truncates_output`
- `tests/unit/test_domain_models.py` — `test_team_and_participant_validation`, `test_game_round_validation`, `test_submission_and_job_validation`, `test_test_result_bug_and_sabotage_validation`, `test_ledger_transaction_and_team_score`, `test_ballot_vote_result_and_ejection`, `test_leaderboard_prize_and_audit_validation`
- `tests/unit/test_lint_checker.py` — `test_ruff_lint_checker_clean_and_multiset_diff`, `test_ruff_lint_checker_fails_closed_when_missing_or_timeout`, `test_scoring_integration_runs_lint_checker_pipeline`
- `tests/unit/test_logging.py` — `test_json_logging_includes_metadata_and_redacts_secrets`
- `tests/unit/test_manual_fallbacks.py` — `test_manual_fallbacks_domain_has_no_infra_imports`, `test_google_forms_csv_parser_valid_and_deterministic`, `test_google_forms_csv_parser_rejects_invalid_rows_and_oversize`, `test_render_votes_sheets_csv_sanitizes_formulas`, `test_pack_usb_submission_folder_allowlist_and_symlink_guards`, `test_score_py_dry_run_refuses_host_exec_and_scores_mocked_sandbox`
- `tests/unit/test_prizes_engine.py` — `test_pure_prizes_module_has_no_infra_imports`, `test_determine_prize_bracket_exact_boundaries`, `test_zero_impostors_raises_value_error`, `test_scenario_impostor_high_60_percent_no_invented_amounts`, `test_scenario_balanced_20_to_under_60_no_invented_amounts`, `test_scenario_crewmate_dominant_under_20_exact_5k_3k_2k_no_invented_currency`, `test_unresolved_tie_flags_pending_judge_and_ruling_resolves`, `test_fewer_eligible_teams_leaves_vacant_slot_resolved_none`, `test_certificates_top_per_zone_and_best_detective_with_policy_and_ties`, `test_reproducibility_deduplication_and_csv_formula_sanitization`
- `tests/unit/test_rankings_engine.py` — `test_aggregate_team_scores_deduplicates_and_tracks_rounds`, `test_crewmate_tie_break_order_and_unresolved_judge_flag`, `test_impostor_tie_break_and_cross_role_pending_judge`, `test_zone_leaderboard_duplicate_team_guard_and_pagination`
- `tests/unit/test_remediation_guards.py` — `test_config_enforces_single_process_in_memory_rate_limiting`, `test_recover_expired_leases_uses_skip_locked_on_postgresql`, `test_legacy_api_dependencies_and_cli_main`
- `tests/unit/test_seccomp_and_dockerfile.py` — `test_seccomp_profile_is_strict_allowlist_without_dangerous_syscalls`, `test_sandbox_dockerfile_is_minimal_and_non_root`, `test_compose_files_never_mount_docker_socket_on_api`
- `tests/unit/test_voting_engine.py` — `test_voting_window_boundaries`, `test_exact_one_third_floor`, `test_tally_outcomes_valid_below_threshold_tie_and_skip`, `test_voting_bonuses_and_red_herring_exclusion`
- `tests/unit/test_zip_validator.py` — `test_valid_allowlisted_zip_passes`, `test_zip_validator_blocks_unsafe_entries`, `test_zip_validator_blocks_empty_invalid_oversized_and_bombs`
