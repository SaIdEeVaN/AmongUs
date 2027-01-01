"""Initial Member 6 persistent schema with constraints, indexes, and append-only triggers.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from amongus_m6.db.types import ExactDecimal, UTCDateTime

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _install_append_only_triggers(table_name: str) -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_no_update
            BEFORE UPDATE ON {table_name}
            BEGIN
                SELECT RAISE(ABORT, '{table_name} is append-only: updates are forbidden');
            END;
            """
        )
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_no_delete
            BEFORE DELETE ON {table_name}
            BEGIN
                SELECT RAISE(ABORT, '{table_name} is append-only: deletes are forbidden');
            END;
            """
        )
    elif dialect == "postgresql":
        op.execute(
            f"""
            CREATE OR REPLACE FUNCTION fn_{table_name}_append_only()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION '{table_name} is append-only: % is forbidden', TG_OP;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_no_modify
            BEFORE UPDATE OR DELETE ON {table_name}
            FOR EACH ROW EXECUTE FUNCTION fn_{table_name}_append_only();
            """
        )


def _drop_append_only_triggers(table_name: str) -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table_name}_no_update;")
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table_name}_no_delete;")
    elif dialect == "postgresql":
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table_name}_no_modify ON {table_name};")
        op.execute(f"DROP FUNCTION IF EXISTS fn_{table_name}_append_only();")


def upgrade() -> None:
    op.create_table(
        "submissions",
        sa.Column("submission_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("round_id", sa.String(length=64), nullable=False),
        sa.Column("team_id", sa.String(length=64), nullable=False),
        sa.Column("zone_id", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("archive_sha256", sa.String(length=64), nullable=False),
        sa.Column("compressed_bytes", sa.Integer(), nullable=False),
        sa.Column("uncompressed_bytes", sa.Integer(), nullable=False),
        sa.Column("file_count", sa.Integer(), nullable=False),
        sa.Column("manifest_version", sa.String(length=64), nullable=False),
        sa.Column("is_reactor_check", sa.Boolean(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("client_commit_sha", sa.String(length=40), nullable=True),
        sa.Column("received_at_utc", UTCDateTime(), nullable=False),
        sa.Column("server_sequence", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("compressed_bytes > 0", name=op.f("ck_submissions_compressed_pos")),
        sa.CheckConstraint("uncompressed_bytes > 0", name=op.f("ck_submissions_uncompressed_pos")),
        sa.CheckConstraint("file_count > 0", name=op.f("ck_submissions_file_count_pos")),
        sa.CheckConstraint("server_sequence >= 1", name=op.f("ck_submissions_server_seq_pos")),
        sa.PrimaryKeyConstraint("submission_id", name=op.f("pk_submissions")),
        sa.UniqueConstraint("event_id", "team_id", "idempotency_key", name="uq_sub_team_idem"),
        sa.UniqueConstraint("event_id", "round_id", "server_sequence", name="uq_sub_round_seq"),
    )
    op.create_index(
        "ix_submissions_round_team_time",
        "submissions",
        ["event_id", "round_id", "team_id", "received_at_utc"],
    )
    op.create_index(
        "ix_submissions_round_zone_status",
        "submissions",
        ["event_id", "round_id", "zone_id", "status"],
    )

    op.create_table(
        "submission_jobs",
        sa.Column("job_id", sa.String(length=64), nullable=False),
        sa.Column("submission_id", sa.String(length=64), nullable=False),
        sa.Column("round_id", sa.String(length=64), nullable=False),
        sa.Column("team_id", sa.String(length=64), nullable=False),
        sa.Column("priority_lane", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("runs_required", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.String(length=64), nullable=True),
        sa.Column("lease_token", sa.String(length=64), nullable=True),
        sa.Column("lease_expires_at_utc", UTCDateTime(), nullable=True),
        sa.Column("enqueued_at_utc", UTCDateTime(), nullable=False),
        sa.Column("started_at_utc", UTCDateTime(), nullable=True),
        sa.Column("completed_at_utc", UTCDateTime(), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.CheckConstraint("attempt_count >= 0", name=op.f("ck_submission_jobs_attempt_nonneg")),
        sa.CheckConstraint("max_attempts >= 1", name=op.f("ck_submission_jobs_max_attempts_pos")),
        sa.CheckConstraint("runs_required >= 1", name=op.f("ck_submission_jobs_runs_required_pos")),
        sa.CheckConstraint(
            "status NOT IN ('leased', 'running') OR "
            "(worker_id IS NOT NULL AND lease_token IS NOT NULL AND lease_expires_at_utc IS NOT NULL)",
            name=op.f("ck_submission_jobs_active_lease_fields"),
        ),
        sa.ForeignKeyConstraint(
            ["submission_id"],
            ["submissions.submission_id"],
            name=op.f("fk_submission_jobs_submission_id_submissions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("job_id", name=op.f("pk_submission_jobs")),
    )
    op.create_index(
        "ix_jobs_claim_order",
        "submission_jobs",
        ["status", "priority_lane", "enqueued_at_utc"],
    )
    op.create_index(
        "ix_jobs_lease_expiry",
        "submission_jobs",
        ["status", "lease_expires_at_utc"],
    )
    op.create_index("ix_jobs_submission_id", "submission_jobs", ["submission_id"])

    op.create_table(
        "test_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.String(length=64), nullable=False),
        sa.Column("test_id", sa.String(length=256), nullable=False),
        sa.Column("visibility", sa.String(length=32), nullable=False),
        sa.Column("bug_id", sa.String(length=64), nullable=True),
        sa.Column("run_number", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("is_median_selected", sa.Boolean(), nullable=False),
        sa.Column("is_double_time_marked", sa.Boolean(), nullable=False),
        sa.Column("overridden", sa.Boolean(), nullable=False),
        sa.Column("override_outcome", sa.String(length=32), nullable=True),
        sa.Column("override_reason", sa.String(length=500), nullable=True),
        sa.Column("overridden_by", sa.String(length=64), nullable=True),
        sa.Column("overridden_at_utc", UTCDateTime(), nullable=True),
        sa.CheckConstraint(
            "run_number >= 1 AND run_number <= 9",
            name=op.f("ck_test_results_run_number_range"),
        ),
        sa.CheckConstraint("duration_ms >= 0", name=op.f("ck_test_results_duration_nonneg")),
        sa.CheckConstraint(
            "NOT overridden OR (override_outcome IS NOT NULL AND override_reason IS NOT NULL "
            "AND length(trim(override_reason)) >= 3 AND overridden_by IS NOT NULL "
            "AND overridden_at_utc IS NOT NULL)",
            name=op.f("ck_test_results_override_fields_required"),
        ),
        sa.ForeignKeyConstraint(
            ["submission_id"],
            ["submissions.submission_id"],
            name=op.f("fk_test_results_submission_id_submissions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_test_results")),
        sa.UniqueConstraint("submission_id", "test_id", "run_number", name="uq_test_run"),
    )
    op.create_index("ix_test_results_submission", "test_results", ["submission_id"])

    op.create_table(
        "score_transactions",
        sa.Column("transaction_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("round_id", sa.String(length=64), nullable=True),
        sa.Column("team_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("source_system", sa.String(length=64), nullable=False),
        sa.Column("points_delta", ExactDecimal(12, 2), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("reference_id", sa.String(length=64), nullable=True),
        sa.Column("reverses_transaction_id", sa.String(length=64), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("created_at_utc", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "length(trim(reason)) >= 3",
            name=op.f("ck_score_transactions_reason_nonempty"),
        ),
        sa.CheckConstraint(
            "event_type != 'reversal' OR reverses_transaction_id IS NOT NULL",
            name=op.f("ck_score_transactions_reversal_ref_required"),
        ),
        sa.ForeignKeyConstraint(
            ["reverses_transaction_id"],
            ["score_transactions.transaction_id"],
            name=op.f("fk_score_transactions_reverses_transaction_id_score_transactions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("transaction_id", name=op.f("pk_score_transactions")),
        sa.UniqueConstraint("event_id", "idempotency_key", name="uq_score_tx_idem"),
    )
    op.create_index(
        "ix_score_tx_event_team_time",
        "score_transactions",
        ["event_id", "team_id", "created_at_utc"],
    )
    op.create_index(
        "ix_score_tx_event_round_team",
        "score_transactions",
        ["event_id", "round_id", "team_id"],
    )
    op.create_index(
        "ix_score_tx_event_team_type",
        "score_transactions",
        ["event_id", "team_id", "event_type"],
    )
    op.create_index(
        "ix_score_tx_reverses",
        "score_transactions",
        ["reverses_transaction_id"],
    )
    _install_append_only_triggers("score_transactions")

    op.create_table(
        "ballots",
        sa.Column("ballot_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("round_id", sa.String(length=64), nullable=False),
        sa.Column("zone_id", sa.String(length=64), nullable=False),
        sa.Column("voter_team_id", sa.String(length=64), nullable=False),
        sa.Column("suspect_team_id", sa.String(length=64), nullable=True),
        sa.Column("is_skip", sa.Boolean(), nullable=False),
        sa.Column("module_id", sa.String(length=32), nullable=True),
        sa.Column("drop_window", sa.String(length=16), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("cast_at_utc", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "(is_skip AND suspect_team_id IS NULL) OR (NOT is_skip AND suspect_team_id IS NOT NULL)",
            name=op.f("ck_ballots_skip_xor_suspect"),
        ),
        sa.CheckConstraint(
            "suspect_team_id IS NULL OR suspect_team_id != voter_team_id",
            name=op.f("ck_ballots_no_self_vote"),
        ),
        sa.PrimaryKeyConstraint("ballot_id", name=op.f("pk_ballots")),
        sa.UniqueConstraint("event_id", "round_id", "voter_team_id", name="uq_ballot_voter_round"),
        sa.UniqueConstraint("event_id", "idempotency_key", name="uq_ballot_idem"),
    )
    op.create_index("ix_ballots_event_round_zone", "ballots", ["event_id", "round_id", "zone_id"])

    op.create_table(
        "vote_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("round_id", sa.String(length=64), nullable=False),
        sa.Column("zone_id", sa.String(length=64), nullable=False),
        sa.Column("total_valid_votes", sa.Integer(), nullable=False),
        sa.Column("skip_votes", sa.Integer(), nullable=False),
        sa.Column("vote_counts_json", sa.JSON(), nullable=False),
        sa.Column("one_third_threshold_met", sa.Boolean(), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("selected_team_id", sa.String(length=64), nullable=True),
        sa.Column("tallied_at_utc", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "total_valid_votes >= 0", name=op.f("ck_vote_results_valid_votes_nonneg")
        ),
        sa.CheckConstraint("skip_votes >= 0", name=op.f("ck_vote_results_skip_votes_nonneg")),
        sa.CheckConstraint(
            "skip_votes <= total_valid_votes",
            name=op.f("ck_vote_results_skip_lte_total"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vote_results")),
        sa.UniqueConstraint("event_id", "round_id", "zone_id", name="uq_vote_result_zone_round"),
    )

    op.create_table(
        "ejections",
        sa.Column("ejection_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("round_id", sa.String(length=64), nullable=False),
        sa.Column("zone_id", sa.String(length=64), nullable=False),
        sa.Column("target_team_id", sa.String(length=64), nullable=True),
        sa.Column("vote_outcome", sa.String(length=32), nullable=False),
        sa.Column("confirmation_status", sa.String(length=32), nullable=False),
        sa.Column("confirmed_by", sa.String(length=64), nullable=True),
        sa.Column("confirmed_at_utc", UTCDateTime(), nullable=True),
        sa.Column("rejection_reason", sa.String(length=500), nullable=True),
        sa.Column("revealed_role", sa.String(length=32), nullable=True),
        sa.CheckConstraint(
            "confirmation_status != 'rejected' OR "
            "(rejection_reason IS NOT NULL AND length(trim(rejection_reason)) >= 3)",
            name=op.f("ck_ejections_reject_reason_required"),
        ),
        sa.CheckConstraint(
            "confirmation_status = 'confirmed' OR revealed_role IS NULL",
            name=op.f("ck_ejections_role_only_when_confirmed"),
        ),
        sa.PrimaryKeyConstraint("ejection_id", name=op.f("pk_ejections")),
        sa.UniqueConstraint("event_id", "round_id", "zone_id", name="uq_ejection_zone_round"),
    )

    op.create_table(
        "audit_events",
        sa.Column("audit_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("actor_role", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("prev_hash", sa.String(length=64), nullable=True),
        sa.Column("entry_hash", sa.String(length=64), nullable=True),
        sa.Column("occurred_at_utc", UTCDateTime(), nullable=False),
        sa.CheckConstraint("seq >= 1", name=op.f("ck_audit_events_seq_pos")),
        sa.PrimaryKeyConstraint("audit_id", name=op.f("pk_audit_events")),
        sa.UniqueConstraint("event_id", "seq", name="uq_audit_event_seq"),
    )
    op.create_index("ix_audit_event_time", "audit_events", ["event_id", "occurred_at_utc"])
    op.create_index("ix_audit_event_action", "audit_events", ["event_id", "action"])
    op.create_index(
        "ix_audit_event_resource",
        "audit_events",
        ["event_id", "resource_type", "resource_id"],
    )
    _install_append_only_triggers("audit_events")

    op.create_table(
        "idempotency_keys",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("scope", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_sha256", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("created_at_utc", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "status_code >= 100 AND status_code <= 599",
            name=op.f("ck_idempotency_keys_status_code_range"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_idempotency_keys")),
        sa.UniqueConstraint("scope", "idempotency_key", name="uq_idem_scope_key"),
    )


def downgrade() -> None:
    op.drop_table("idempotency_keys")
    _drop_append_only_triggers("audit_events")
    op.drop_index("ix_audit_event_resource", table_name="audit_events")
    op.drop_index("ix_audit_event_action", table_name="audit_events")
    op.drop_index("ix_audit_event_time", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_table("ejections")
    op.drop_table("vote_results")
    op.drop_index("ix_ballots_event_round_zone", table_name="ballots")
    op.drop_table("ballots")
    _drop_append_only_triggers("score_transactions")
    op.drop_index("ix_score_tx_reverses", table_name="score_transactions")
    op.drop_index("ix_score_tx_event_team_type", table_name="score_transactions")
    op.drop_index("ix_score_tx_event_round_team", table_name="score_transactions")
    op.drop_index("ix_score_tx_event_team_time", table_name="score_transactions")
    op.drop_table("score_transactions")
    op.drop_index("ix_test_results_submission", table_name="test_results")
    op.drop_table("test_results")
    op.drop_index("ix_jobs_submission_id", table_name="submission_jobs")
    op.drop_index("ix_jobs_lease_expiry", table_name="submission_jobs")
    op.drop_index("ix_jobs_claim_order", table_name="submission_jobs")
    op.drop_table("submission_jobs")
    op.drop_index("ix_submissions_round_zone_status", table_name="submissions")
    op.drop_index("ix_submissions_round_team_time", table_name="submissions")
    op.drop_table("submissions")
