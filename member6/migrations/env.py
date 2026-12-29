"""Alembic migration environment configured for SQLite WAL and PostgreSQL."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context

import amongus_m6.db.models  # noqa: F401 — register all ORM tables on Base.metadata
from amongus_m6.core.config import get_settings
from amongus_m6.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_url() -> str:
    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        return configured
    return get_settings().database_url


def run_migrations_offline() -> None:
    """Run migrations in offline SQL generation mode."""
    url = _get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=url.startswith("sqlite"),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in online mode using the configured engine."""
    from sqlalchemy import create_engine

    from amongus_m6.core.config import Settings
    from amongus_m6.db.session import create_db_engine

    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        if configured.startswith("sqlite"):
            connectable = create_db_engine(Settings(_env_file=None, database_url=configured))  # type: ignore[call-arg]
        else:
            connectable = create_engine(configured, future=True)
    else:
        connectable = create_db_engine(get_settings())

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
