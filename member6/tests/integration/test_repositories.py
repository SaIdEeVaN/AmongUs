"""Integration tests for repositories, restart survival, concurrency, and append-only guards."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from amongus_m6.core.config import Settings
from amongus_m6.core.errors import ConflictError
from amongus_m6.db import DatabaseManager, create_db_engine
from amongus_m6.domain.contracts import (
    AuditEvent,
    Ballot,
    Ejection,
    ScoreTransaction,
    Submission,
    SubmissionJob,
    TestResult,
    VoteResult,
)
from amongus_m6.domain.enums import (
    AuditAction,
    DropWindow,
    EjectionConfirmationStatus,
    EjectionOutcome,
    JobPriorityLane,
    JobStatus,
    LedgerSourceSystem,
    OrbitMartModule,
    ScoringEventType,
    SubmissionSource,
    SubmissionStatus,
    TeamRole,
    TestOutcome,
    TestVisibility,
)
from amongus_m6.repositories import (
    AuditEventRepository,
    IdempotencyReceipt,
    IdempotencyRepository,
    ScoreLedgerRepository,
    SubmissionRepository,
    VotingRepository,
)

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_T0 = datetime(2026, 12, 27, 11, 0, 0, tzinfo=UTC)
_SHA = "c" * 64


def _open_migrated_db(db_path: Path) -> DatabaseManager:
    db_url = f"sqlite:///{db_path}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    engine = create_db_engine(Settings(_env_file=None, database_url=db_url))  # type: ignore[call-arg]
    return DatabaseManager(engine)


def _reopen_db(db_path: Path) -> DatabaseManager:
    db_url = f"sqlite:///{db_path}"
    engine = create_db_engine(Settings(_env_file=None, database_url=db_url))  # type: ignore[call-arg]
    return DatabaseManager(engine)


def test_submission_job_test_result_persistence_and_restart_survival(tmp_path: Path) -> None:
    db_path = tmp_path / "persist.db"
    db = _open_migrated_db(db_path)
    try:
        with db.write_transaction() as session:
            repo = SubmissionRepository(session)
            seq = repo.next_server_sequence("evt-2026", "round-1")
            assert seq == 1

            sub = Submission(
                submission_id="sub-1",
                event_id="evt-2026",
                round_id="round-1",
                team_id="team-01",
                zone_id="zone-1",
                source=SubmissionSource.SHIP_CLI_MANUAL,
                status=SubmissionStatus.RECEIVED,
                archive_sha256=_SHA,
                compressed_bytes=2048,
                uncompressed_bytes=8192,
                file_count=6,
                manifest_version="1.0-provisional",
                idempotency_key="idem-sub-1",
                received_at_utc=_T0,
                server_sequence=seq,
            )
            repo.create_submission(sub)
            repo.update_submission_status("sub-1", SubmissionStatus.QUEUED)
            repo.create_job(
                SubmissionJob(
                    job_id="job-1",
                    submission_id="sub-1",
                    round_id="round-1",
                    team_id="team-01",
                    priority_lane=JobPriorityLane.STANDARD_SUBMISSION,
                    status=JobStatus.PENDING,
                    enqueued_at_utc=_T0,
                )
            )
            repo.lease_job(
                "job-1",
                worker_id="worker-1",
                lease_token="lease-1",
                lease_expires_at_utc=_T0 + timedelta(seconds=60),
                started_at_utc=_T0 + timedelta(seconds=1),
            )
            repo.complete_job("job-1", completed_at_utc=_T0 + timedelta(seconds=10))
            repo.add_test_result(
                TestResult(
                    submission_id="sub-1",
                    test_id="tests/hidden/test_a.py::test_1",
                    visibility=TestVisibility.HIDDEN,
                    bug_id="bug-1",
                    run_number=2,
                    outcome=TestOutcome.PASSED,
                    duration_ms=250,
                    is_median_selected=True,
                )
            )
    finally:
        db.dispose()

    # Simulate application restart by opening a brand new engine against the same WAL file.
    reopened = _reopen_db(db_path)
    try:
        with reopened.read_session() as session:
            repo = SubmissionRepository(session)
            loaded_sub = repo.get_submission("sub-1")
            assert loaded_sub is not None
            assert loaded_sub.status == SubmissionStatus.QUEUED
            assert loaded_sub.received_at_utc == _T0
            assert loaded_sub.received_at_utc.tzinfo == UTC

            by_idem = repo.get_submission_by_idempotency(
                event_id="evt-2026",
                team_id="team-01",
                idempotency_key="idem-sub-1",
            )
            assert by_idem is not None and by_idem.submission_id == "sub-1"

            job = repo.get_job("job-1")
            assert job is not None
            assert job.status == JobStatus.COMPLETED
            assert job.attempt_count == 1
            assert repo.count_pending_jobs() == 0

            results = repo.list_test_results("sub-1")
            assert len(results) == 1
            assert results[0].outcome == TestOutcome.PASSED
            assert repo.next_server_sequence("evt-2026", "round-1") == 2

        with pytest.raises(ConflictError), reopened.write_transaction() as session:
            SubmissionRepository(session).create_submission(
                Submission(
                    submission_id="sub-dup",
                    event_id="evt-2026",
                    round_id="round-1",
                    team_id="team-01",
                    zone_id="zone-1",
                    source=SubmissionSource.SHIP_CLI_MANUAL,
                    status=SubmissionStatus.RECEIVED,
                    archive_sha256=_SHA,
                    compressed_bytes=100,
                    uncompressed_bytes=200,
                    file_count=1,
                    manifest_version="1.0-provisional",
                    idempotency_key="idem-sub-1",
                    received_at_utc=_T0,
                    server_sequence=2,
                )
            )
    finally:
        reopened.dispose()


def test_ledger_exact_decimals_duplicates_and_append_only_triggers(tmp_path: Path) -> None:
    db = _open_migrated_db(tmp_path / "ledger.db")
    try:
        tx1 = ScoreTransaction(
            transaction_id="tx-1",
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-01",
            event_type=ScoringEventType.SABOTAGE_BUG_FIX,
            source_system=LedgerSourceSystem.MEMBER_6_SCORING,
            points_delta=Decimal("7.50"),
            reason="Ghost sabotage fix (50% of 15)",
            actor_id="scorer",
            idempotency_key="idem-tx-1",
            created_at_utc=_T0,
        )
        tx2 = ScoreTransaction(
            transaction_id="tx-2",
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-01",
            event_type=ScoringEventType.SABOTAGE_FIRST_THREE_BONUS,
            source_system=LedgerSourceSystem.MEMBER_6_SCORING,
            points_delta=Decimal("2.50"),
            reason="First three fixer ghost bonus",
            actor_id="scorer",
            idempotency_key="idem-tx-2",
            created_at_utc=_T0 + timedelta(seconds=1),
        )
        tx3 = ScoreTransaction(
            transaction_id="tx-3",
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-01",
            event_type=ScoringEventType.HINT_TOKEN_COST,
            source_system=LedgerSourceSystem.MEMBER_1_PLATFORM,
            points_delta=Decimal("-5.00"),
            reason="Purchased Hint Token in round 1",
            actor_id="member-1",
            idempotency_key="idem-tx-3",
            created_at_utc=_T0 + timedelta(seconds=2),
        )
        tx4 = ScoreTransaction(
            transaction_id="tx-4",
            event_id="evt-2026",
            round_id="round-5",
            team_id="team-01",
            event_type=ScoringEventType.JUDGE_STRATEGY_SCORE,
            source_system=LedgerSourceSystem.MEMBER_8_JUDGE_ADMIN,
            points_delta=Decimal("6.00"),
            reason="Strong endgame coordination",
            actor_id="judge-1",
            idempotency_key="idem-tx-4",
            created_at_utc=_T0 + timedelta(seconds=3),
        )

        with db.write_transaction() as session:
            repo = ScoreLedgerRepository(session)
            for tx in (tx1, tx2, tx3, tx4):
                repo.append(tx)

        with db.read_session() as session:
            repo = ScoreLedgerRepository(session)
            assert repo.sum_team_points(event_id="evt-2026", team_id="team-01") == Decimal("11.00")
            assert repo.sum_team_strategy_points(event_id="evt-2026", team_id="team-01") == Decimal(
                "6.00"
            )
            loaded = repo.get_by_idempotency_key(event_id="evt-2026", idempotency_key="idem-tx-1")
            assert loaded is not None and loaded.points_delta == Decimal("7.50")

        # Duplicate idempotency key rejected
        with pytest.raises(ConflictError), db.write_transaction() as session:
            ScoreLedgerRepository(session).append(
                tx1.model_copy(update={"transaction_id": "tx-dup"})
            )

        # Raw UPDATE and DELETE blocked by SQLite append-only triggers
        with pytest.raises(IntegrityError, match="append-only"), db.write_transaction() as session:
            session.execute(
                text(
                    "UPDATE score_transactions SET points_delta = '999.00' "
                    "WHERE transaction_id = 'tx-1'"
                )
            )

        with pytest.raises(IntegrityError, match="append-only"), db.write_transaction() as session:
            session.execute(text("DELETE FROM score_transactions WHERE transaction_id = 'tx-1'"))

        # Raw blank reason rejected by DB CHECK constraint
        with pytest.raises(IntegrityError), db.write_transaction() as session:
            session.execute(
                text(
                    "INSERT INTO score_transactions "
                    "(transaction_id, event_id, round_id, team_id, event_type, source_system, "
                    "points_delta, reason, actor_id, reference_id, reverses_transaction_id, "
                    "idempotency_key, created_at_utc) VALUES "
                    "('tx-bad', 'evt-2026', 'round-1', 'team-01', 'manual_adjustment', "
                    "'member_8_judge_admin', '1.00', '   ', 'judge-1', NULL, NULL, "
                    "'idem-bad', '2026-12-27 11:00:00')"
                )
            )
    finally:
        db.dispose()


def test_voting_ejection_audit_and_idempotency_persistence(tmp_path: Path) -> None:
    db = _open_migrated_db(tmp_path / "voting.db")
    try:
        ballot = Ballot(
            ballot_id="bal-1",
            event_id="evt-2026",
            round_id="round-1",
            zone_id="zone-1",
            voter_team_id="team-01",
            suspect_team_id="team-02",
            module_id=OrbitMartModule.BILLING,
            drop_window=DropWindow.W_04_00,
            idempotency_key="idem-bal-1",
            cast_at_utc=_T0,
        )
        with db.write_transaction() as session:
            vrepo = VotingRepository(session)
            vrepo.save_ballot(ballot)
            vrepo.save_vote_result(
                VoteResult(
                    event_id="evt-2026",
                    round_id="round-1",
                    zone_id="zone-1",
                    total_valid_votes=1,
                    skip_votes=0,
                    vote_counts_by_team={"team-02": 1},
                    one_third_threshold_met=True,
                    outcome=EjectionOutcome.CANDIDATE_SELECTED,
                    selected_team_id="team-02",
                    tallied_at_utc=_T0,
                )
            )
            vrepo.upsert_ejection(
                Ejection(
                    ejection_id="ej-1",
                    event_id="evt-2026",
                    round_id="round-1",
                    zone_id="zone-1",
                    target_team_id="team-02",
                    vote_outcome=EjectionOutcome.CANDIDATE_SELECTED,
                    confirmation_status=EjectionConfirmationStatus.PENDING_CONFIRMATION,
                )
            )
            vrepo.upsert_ejection(
                Ejection(
                    ejection_id="ej-1",
                    event_id="evt-2026",
                    round_id="round-1",
                    zone_id="zone-1",
                    target_team_id="team-02",
                    vote_outcome=EjectionOutcome.CANDIDATE_SELECTED,
                    confirmation_status=EjectionConfirmationStatus.CONFIRMED,
                    confirmed_by="mod-1",
                    confirmed_at_utc=_T0 + timedelta(seconds=5),
                    revealed_role=TeamRole.IMPOSTOR,
                )
            )

            arepo = AuditEventRepository(session)
            arepo.append(
                AuditEvent(
                    audit_id="aud-1",
                    event_id="evt-2026",
                    action=AuditAction.BALLOT_CAST,
                    actor_id="team-01",
                    actor_role="team_crewmate",
                    resource_type="ballot",
                    resource_id="bal-1",
                    entry_hash="d" * 64,
                    occurred_at_utc=_T0,
                )
            )
            arepo.append(
                AuditEvent(
                    audit_id="aud-2",
                    event_id="evt-2026",
                    action=AuditAction.EJECTION_CONFIRMED,
                    actor_id="mod-1",
                    actor_role="zone_moderator",
                    resource_type="ejection",
                    resource_id="ej-1",
                    prev_hash="d" * 64,
                    entry_hash="e" * 64,
                    occurred_at_utc=_T0 + timedelta(seconds=5),
                )
            )

            irepo = IdempotencyRepository(session)
            irepo.record(
                IdempotencyReceipt(
                    scope="ballots",
                    idempotency_key="idem-bal-1",
                    request_sha256=_SHA,
                    resource_id="bal-1",
                    status_code=201,
                    created_at_utc=_T0,
                )
            )

        # Duplicate vote by same team in same round rejected
        with pytest.raises(ConflictError), db.write_transaction() as session:
            VotingRepository(session).save_ballot(
                ballot.model_copy(update={"ballot_id": "bal-2", "idempotency_key": "idem-bal-2"})
            )

        # Duplicate idempotency key rejected
        with pytest.raises(ConflictError), db.write_transaction() as session:
            IdempotencyRepository(session).record(
                IdempotencyReceipt(
                    scope="ballots",
                    idempotency_key="idem-bal-1",
                    request_sha256=_SHA,
                    resource_id="bal-2",
                    status_code=201,
                    created_at_utc=_T0,
                )
            )

        with db.read_session() as session:
            vrepo = VotingRepository(session)
            assert (
                len(
                    vrepo.list_zone_ballots(
                        event_id="evt-2026", round_id="round-1", zone_id="zone-1"
                    )
                )
                == 1
            )
            vr = vrepo.get_vote_result(event_id="evt-2026", round_id="round-1", zone_id="zone-1")
            assert vr is not None and vr.selected_team_id == "team-02"
            ej = vrepo.get_ejection(event_id="evt-2026", round_id="round-1", zone_id="zone-1")
            assert ej is not None and ej.revealed_role == TeamRole.IMPOSTOR

            arepo = AuditEventRepository(session)
            seq, latest_hash = arepo.get_latest_hash_and_seq("evt-2026")
            assert (seq, latest_hash) == (2, "e" * 64)
            assert len(arepo.list_events(event_id="evt-2026")) == 2

            receipt = IdempotencyRepository(session).get(
                scope="ballots", idempotency_key="idem-bal-1"
            )
            assert receipt is not None and receipt.resource_id == "bal-1"

        # Audit append-only trigger check
        with pytest.raises(IntegrityError, match="append-only"), db.write_transaction() as session:
            session.execute(text("DELETE FROM audit_events WHERE audit_id = 'aud-1'"))
    finally:
        db.dispose()


def test_concurrent_reads_and_controlled_writes_under_sqlite_wal(tmp_path: Path) -> None:
    db = _open_migrated_db(tmp_path / "concurrent.db")
    try:
        total_writes = 25

        def _writer(idx: int) -> None:
            with db.write_transaction() as session:
                ScoreLedgerRepository(session).append(
                    ScoreTransaction(
                        transaction_id=f"tx-c-{idx:03d}",
                        event_id="evt-2026",
                        round_id="round-1",
                        team_id="team-01",
                        event_type=ScoringEventType.ORGANIC_BUG_FIX,
                        source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                        points_delta=Decimal("10.00"),
                        reason=f"Concurrent organic fix #{idx}",
                        actor_id="worker-pool",
                        idempotency_key=f"idem-c-{idx:03d}",
                        created_at_utc=_T0 + timedelta(milliseconds=idx),
                    )
                )

        def _reader(_: int) -> Decimal:
            total = Decimal("0.00")
            for _ in range(5):
                with db.read_session() as session:
                    total = ScoreLedgerRepository(session).sum_team_points(
                        event_id="evt-2026", team_id="team-01"
                    )
            return total

        with ThreadPoolExecutor(max_workers=12) as pool:
            write_futures = [pool.submit(_writer, i) for i in range(total_writes)]
            read_futures = [pool.submit(_reader, i) for i in range(8)]
            for fut in write_futures:
                fut.result()
            reader_totals = [fut.result() for fut in read_futures]

        assert all(val % Decimal("10.00") == Decimal("0.00") for val in reader_totals)
        with db.read_session() as session:
            final_total = ScoreLedgerRepository(session).sum_team_points(
                event_id="evt-2026", team_id="team-01"
            )
        assert final_total == Decimal("250.00")
    finally:
        db.dispose()


def test_write_transaction_rolls_back_on_error(tmp_path: Path) -> None:
    db = _open_migrated_db(tmp_path / "rollback.db")
    try:
        with pytest.raises(RuntimeError, match="boom"), db.write_transaction() as session:
            ScoreLedgerRepository(session).append(
                ScoreTransaction(
                    transaction_id="tx-rb",
                    event_id="evt-2026",
                    round_id="round-1",
                    team_id="team-01",
                    event_type=ScoringEventType.ORGANIC_BUG_FIX,
                    source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                    points_delta=Decimal("10.00"),
                    reason="Should roll back cleanly",
                    actor_id="worker",
                    idempotency_key="idem-rollback-01",
                    created_at_utc=_T0,
                )
            )
            raise RuntimeError("boom")

        with db.read_session() as session:
            assert ScoreLedgerRepository(session).get_by_id("tx-rb") is None
    finally:
        db.dispose()
