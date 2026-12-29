"""Add next_attempt_at_utc column for exponential retry backoff on submission_jobs.

Revision ID: 0002_job_backoff_column
Revises: 0001_initial_schema
Create Date: 2026-12-28
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from amongus_m6.db.types import UTCDateTime

revision: str = "0002_job_backoff_column"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("submission_jobs") as batch_op:
        batch_op.add_column(sa.Column("next_attempt_at_utc", UTCDateTime(), nullable=True))
    op.create_index(
        "ix_jobs_retry_ready",
        "submission_jobs",
        ["status", "next_attempt_at_utc"],
    )


def downgrade() -> None:
    op.drop_index("ix_jobs_retry_ready", table_name="submission_jobs")
    with op.batch_alter_table("submission_jobs") as batch_op:
        batch_op.drop_column("next_attempt_at_utc")
