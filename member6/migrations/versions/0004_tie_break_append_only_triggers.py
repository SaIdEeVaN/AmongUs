"""Install DB-level append-only triggers on tie_break_rulings (SQLite & PostgreSQL).

Revision ID: 0004_tie_break_append_only
Revises: 0003_tie_break_rulings
Create Date: 2026-12-28
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

revision: str = "0004_tie_break_append_only"
down_revision: str | None = "0003_tie_break_rulings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE_NAME = "tie_break_rulings"


def upgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        op.execute(
            f"""
            CREATE TRIGGER trg_{_TABLE_NAME}_no_update
            BEFORE UPDATE ON {_TABLE_NAME}
            BEGIN
                SELECT RAISE(ABORT, '{_TABLE_NAME} is append-only: updates are forbidden');
            END;
            """
        )
        op.execute(
            f"""
            CREATE TRIGGER trg_{_TABLE_NAME}_no_delete
            BEFORE DELETE ON {_TABLE_NAME}
            BEGIN
                SELECT RAISE(ABORT, '{_TABLE_NAME} is append-only: deletes are forbidden');
            END;
            """
        )
    elif dialect == "postgresql":
        op.execute(
            f"""
            CREATE OR REPLACE FUNCTION fn_{_TABLE_NAME}_append_only()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION '{_TABLE_NAME} is append-only: % is forbidden', TG_OP;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            f"""
            CREATE TRIGGER trg_{_TABLE_NAME}_no_modify
            BEFORE UPDATE OR DELETE ON {_TABLE_NAME}
            FOR EACH ROW EXECUTE FUNCTION fn_{_TABLE_NAME}_append_only();
            """
        )


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        op.execute(f"DROP TRIGGER IF EXISTS trg_{_TABLE_NAME}_no_update;")
        op.execute(f"DROP TRIGGER IF EXISTS trg_{_TABLE_NAME}_no_delete;")
    elif dialect == "postgresql":
        op.execute(f"DROP TRIGGER IF EXISTS trg_{_TABLE_NAME}_no_modify ON {_TABLE_NAME};")
        op.execute(f"DROP FUNCTION IF EXISTS fn_{_TABLE_NAME}_append_only();")
