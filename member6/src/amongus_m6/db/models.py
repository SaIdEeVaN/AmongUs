"""SQLAlchemy 2.0 ORM models for Member 6 persistent storage (SQLite WAL & PostgreSQL).

All Member 6 tables use opaque string IDs (event_id, round_id, team_id, zone_id)
without hard foreign keys to Member 1's external tables so the database works both
standalone and alongside a future shared PostgreSQL instance (`scoring` schema).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from amongus_m6.db.base import Base
from amongus_m6.db.types import ExactDecimal, UTCDateTime


class SubmissionORM(Base):
    """Persisted submission archive metadata and lifecycle status."""

    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("event_id", "team_id", "idempotency_key", name="uq_sub_team_idem"),
        UniqueConstraint("event_id", "round_id", "server_sequence", name="uq_sub_round_seq"),
        CheckConstraint("compressed_bytes > 0", name="compressed_pos"),
        CheckConstraint("uncompressed_bytes > 0", name="uncompressed_pos"),
        CheckConstraint("file_count > 0", name="file_count_pos"),
        CheckConstraint("server_sequence >= 1", name="server_seq_pos"),
        Index(
            "ix_submissions_round_team_time", "event_id", "round_id", "team_id", "received_at_utc"
        ),
        Index("ix_submissions_round_zone_status", "event_id", "round_id", "zone_id", "status"),
    )

    submission_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    round_id: Mapped[str] = mapped_column(String(64), nullable=False)
    team_id: Mapped[str] = mapped_column(String(64), nullable=False)
    zone_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    archive_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    compressed_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uncompressed_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_count: Mapped[int] = mapped_column(Integer, nullable=False)
    manifest_version: Mapped[str] = mapped_column(String(64), nullable=False)
    is_reactor_check: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    client_commit_sha: Mapped[str | None] = mapped_column(String(40), nullable=True)
    received_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    server_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)


class SubmissionJobORM(Base):
    """Durable scoring queue job supporting lease heartbeats and crash recovery."""

    __tablename__ = "submission_jobs"
    __table_args__ = (
        CheckConstraint("attempt_count >= 0", name="attempt_nonneg"),
        CheckConstraint("max_attempts >= 1", name="max_attempts_pos"),
        CheckConstraint("runs_required >= 1", name="runs_required_pos"),
        CheckConstraint(
            "status NOT IN ('leased', 'running') OR "
            "(worker_id IS NOT NULL AND lease_token IS NOT NULL "
            "AND lease_expires_at_utc IS NOT NULL)",
            name="active_lease_fields",
        ),
        Index("ix_jobs_claim_order", "status", "priority_lane", "enqueued_at_utc"),
        Index("ix_jobs_lease_expiry", "status", "lease_expires_at_utc"),
        Index("ix_jobs_retry_ready", "status", "next_attempt_at_utc"),
        Index("ix_jobs_submission_id", "submission_id"),
    )

    job_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    submission_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("submissions.submission_id", ondelete="RESTRICT"),
        nullable=False,
    )
    round_id: Mapped[str] = mapped_column(String(64), nullable=False)
    team_id: Mapped[str] = mapped_column(String(64), nullable=False)
    priority_lane: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    runs_required: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lease_token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lease_expires_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    next_attempt_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    enqueued_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    started_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    completed_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)


class TestResultORM(Base):
    """Per-test sandbox outcome and optional judge flaky-test override."""

    __tablename__ = "test_results"
    __table_args__ = (
        UniqueConstraint("submission_id", "test_id", "run_number", name="uq_test_run"),
        CheckConstraint("run_number >= 1 AND run_number <= 9", name="run_number_range"),
        CheckConstraint("duration_ms >= 0", name="duration_nonneg"),
        CheckConstraint(
            "NOT overridden OR (override_outcome IS NOT NULL AND override_reason IS NOT NULL "
            "AND length(trim(override_reason)) >= 3 AND overridden_by IS NOT NULL "
            "AND overridden_at_utc IS NOT NULL)",
            name="override_fields_required",
        ),
        Index("ix_test_results_submission", "submission_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("submissions.submission_id", ondelete="RESTRICT"),
        nullable=False,
    )
    test_id: Mapped[str] = mapped_column(String(256), nullable=False)
    visibility: Mapped[str] = mapped_column(String(32), nullable=False)
    bug_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    run_number: Mapped[int] = mapped_column(Integer, nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    is_median_selected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_double_time_marked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    overridden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    override_outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    override_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    overridden_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    overridden_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class ScoreTransactionORM(Base):
    """Append-only centralized points ledger table (UPDATE/DELETE blocked by trigger)."""

    __tablename__ = "score_transactions"
    __table_args__ = (
        UniqueConstraint("event_id", "idempotency_key", name="uq_score_tx_idem"),
        CheckConstraint("length(trim(reason)) >= 3", name="reason_nonempty"),
        CheckConstraint(
            "event_type != 'reversal' OR reverses_transaction_id IS NOT NULL",
            name="reversal_ref_required",
        ),
        Index("ix_score_tx_event_team_time", "event_id", "team_id", "created_at_utc"),
        Index("ix_score_tx_event_round_team", "event_id", "round_id", "team_id"),
        Index("ix_score_tx_event_team_type", "event_id", "team_id", "event_type"),
        Index("ix_score_tx_reverses", "reverses_transaction_id"),
    )

    transaction_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    round_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    team_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_system: Mapped[str] = mapped_column(String(64), nullable=False)
    points_delta: Mapped[Decimal] = mapped_column(ExactDecimal(12, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reference_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reverses_transaction_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("score_transactions.transaction_id", ondelete="RESTRICT"),
        nullable=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class BallotORM(Base):
    """Persisted voting ballot enforcing one vote per team per round."""

    __tablename__ = "ballots"
    __table_args__ = (
        UniqueConstraint("event_id", "round_id", "voter_team_id", name="uq_ballot_voter_round"),
        UniqueConstraint("event_id", "idempotency_key", name="uq_ballot_idem"),
        CheckConstraint(
            "(is_skip AND suspect_team_id IS NULL) "
            "OR (NOT is_skip AND suspect_team_id IS NOT NULL)",
            name="skip_xor_suspect",
        ),
        CheckConstraint(
            "suspect_team_id IS NULL OR suspect_team_id != voter_team_id",
            name="no_self_vote",
        ),
        Index("ix_ballots_event_round_zone", "event_id", "round_id", "zone_id"),
    )

    ballot_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    round_id: Mapped[str] = mapped_column(String(64), nullable=False)
    zone_id: Mapped[str] = mapped_column(String(64), nullable=False)
    voter_team_id: Mapped[str] = mapped_column(String(64), nullable=False)
    suspect_team_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_skip: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    module_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    drop_window: Mapped[str | None] = mapped_column(String(16), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    cast_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class VoteResultORM(Base):
    """Persisted zone vote tally result."""

    __tablename__ = "vote_results"
    __table_args__ = (
        UniqueConstraint("event_id", "round_id", "zone_id", name="uq_vote_result_zone_round"),
        CheckConstraint("total_valid_votes >= 0", name="valid_votes_nonneg"),
        CheckConstraint("skip_votes >= 0", name="skip_votes_nonneg"),
        CheckConstraint("skip_votes <= total_valid_votes", name="skip_lte_total"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    round_id: Mapped[str] = mapped_column(String(64), nullable=False)
    zone_id: Mapped[str] = mapped_column(String(64), nullable=False)
    total_valid_votes: Mapped[int] = mapped_column(Integer, nullable=False)
    skip_votes: Mapped[int] = mapped_column(Integer, nullable=False)
    vote_counts_json: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False)
    one_third_threshold_met: Mapped[bool] = mapped_column(Boolean, nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    selected_team_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tallied_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class EjectionORM(Base):
    """Persisted moderator-confirmed ejection record per round/zone."""

    __tablename__ = "ejections"
    __table_args__ = (
        UniqueConstraint("event_id", "round_id", "zone_id", name="uq_ejection_zone_round"),
        CheckConstraint(
            "confirmation_status != 'rejected' OR "
            "(rejection_reason IS NOT NULL AND length(trim(rejection_reason)) >= 3)",
            name="reject_reason_required",
        ),
        CheckConstraint(
            "confirmation_status = 'confirmed' OR revealed_role IS NULL",
            name="role_only_when_confirmed",
        ),
    )

    ejection_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    round_id: Mapped[str] = mapped_column(String(64), nullable=False)
    zone_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_team_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    vote_outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    confirmation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    confirmed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confirmed_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    revealed_role: Mapped[str | None] = mapped_column(String(32), nullable=True)


class AuditEventORM(Base):
    """Append-only hash-chain-ready audit event table (UPDATE/DELETE blocked by trigger)."""

    __tablename__ = "audit_events"
    __table_args__ = (
        UniqueConstraint("event_id", "seq", name="uq_audit_event_seq"),
        CheckConstraint("seq >= 1", name="seq_pos"),
        Index("ix_audit_event_time", "event_id", "occurred_at_utc"),
        Index("ix_audit_event_action", "event_id", "action"),
        Index("ix_audit_event_resource", "event_id", "resource_type", "resource_id"),
    )

    audit_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    prev_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entry_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    occurred_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class IdempotencyKeyORM(Base):
    """Generic idempotency receipt table preventing duplicate state changes on retry."""

    __tablename__ = "idempotency_keys"
    __table_args__ = (
        UniqueConstraint("scope", "idempotency_key", name="uq_idem_scope_key"),
        CheckConstraint("status_code >= 100 AND status_code <= 599", name="status_code_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scope: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class TieBreakRulingORM(Base):
    """Persisted immutable judge tie-break ruling ordered newest-first on reads."""

    __tablename__ = "tie_break_rulings"
    __table_args__ = (
        UniqueConstraint("event_id", "idempotency_key", name="uq_tie_break_idem"),
        CheckConstraint("length(trim(reason)) >= 3", name="tb_reason_nonempty"),
        Index("ix_tie_break_event_time", "event_id", "created_at_utc"),
    )

    ruling_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tied_team_ids_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    ordered_winner_ids_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    decided_by: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


# Exported unused imports cleanup guard handled below; keep module clean.
__all__ = [
    "AuditEventORM",
    "BallotORM",
    "EjectionORM",
    "IdempotencyKeyORM",
    "ScoreTransactionORM",
    "SubmissionJobORM",
    "SubmissionORM",
    "TestResultORM",
    "TieBreakRulingORM",
    "VoteResultORM",
]
