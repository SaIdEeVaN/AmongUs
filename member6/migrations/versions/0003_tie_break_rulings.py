"""Add tie_break_rulings table for immutable judge tie-break decisions.

Revision ID: 0003_tie_break_rulings
Revises: 0002_job_backoff_column
Create Date: 2026-12-28
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

from amongus_m6.db.types import UTCDateTime

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0003_tie_break_rulings"
down_revision: str | None = "0002_job_backoff_column"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tie_break_rulings",
        sa.Column("ruling_id", sa.String(length=64), primary_key=True),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("tied_team_ids_json", sa.JSON(), nullable=False),
        sa.Column("ordered_winner_ids_json", sa.JSON(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("decided_by", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("created_at_utc", UTCDateTime(), nullable=False),
        sa.UniqueConstraint("event_id", "idempotency_key", name="uq_tie_break_idem"),
        sa.CheckConstraint("length(trim(reason)) >= 3", name="tb_reason_nonempty"),
    )
    op.create_index(
        "ix_tie_break_event_time",
        "tie_break_rulings",
        ["event_id", "created_at_utc"],
    )


def downgrade() -> None:
    op.drop_index("ix_tie_break_event_time", table_name="tie_break_rulings")
    op.drop_table("tie_break_rulings")
