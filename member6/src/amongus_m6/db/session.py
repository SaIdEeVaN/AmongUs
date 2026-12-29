"""SQLAlchemy 2.0 engine, session management, and SQLite/PostgreSQL transaction control."""

from __future__ import annotations

import random
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

if TYPE_CHECKING:
    from collections.abc import Iterator

    from amongus_m6.core.config import Settings

_SQLITE_BUSY_MARKERS = ("database is locked", "database table is locked", "busy")
_MAX_LOCK_RETRIES = 3
_tx_mode = threading.local()


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    if ":memory:" in database_url:
        return
    prefix = "sqlite:///"
    if database_url.startswith(prefix):
        raw_path = database_url[len(prefix) :]
        if raw_path and raw_path != ":memory:":
            Path(raw_path).expanduser().parent.mkdir(parents=True, exist_ok=True)


def _configure_sqlite_pragmas(dbapi_conn: Any, _connection_record: Any) -> None:
    cursor = dbapi_conn.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=FULL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.execute("PRAGMA wal_autocheckpoint=1000;")
    finally:
        cursor.close()


def _is_sqlite_busy_error(exc: OperationalError) -> bool:
    msg = str(exc.orig or exc).lower()
    return any(marker in msg for marker in _SQLITE_BUSY_MARKERS)


def create_db_engine(settings: Settings) -> Engine:
    """Create a configured SQLAlchemy engine for SQLite WAL or PostgreSQL."""
    database_url = settings.database_url
    is_sqlite = database_url.startswith("sqlite")

    engine_kwargs: dict[str, Any] = {
        "echo": settings.db_echo,
        "future": True,
    }

    if is_sqlite:
        _ensure_sqlite_parent_dir(database_url)
        engine_kwargs["connect_args"] = {
            "check_same_thread": False,
            "timeout": 5.0,
        }
    else:
        engine_kwargs["pool_pre_ping"] = True
        engine_kwargs["pool_size"] = settings.db_pool_size
        engine_kwargs["max_overflow"] = settings.db_max_overflow
        if settings.database_schema:
            # Validated against ^[a-z_][a-z0-9_]*$ in Settings.
            engine_kwargs["connect_args"] = {
                "options": f"-csearch_path={settings.database_schema},public"
            }

    engine = create_engine(database_url, **engine_kwargs)

    if is_sqlite:
        # Disable pysqlite implicit BEGIN so explicit BEGIN IMMEDIATE controls write locks.
        @event.listens_for(engine, "connect")
        def _on_sqlite_connect(dbapi_conn: Any, conn_record: Any) -> None:
            dbapi_conn.isolation_level = None
            _configure_sqlite_pragmas(dbapi_conn, conn_record)

        @event.listens_for(engine, "begin")
        def _on_sqlite_begin(conn: Any) -> None:
            # Only write transactions acquire BEGIN IMMEDIATE; reads stay lock-free.
            if getattr(_tx_mode, "immediate", False):
                conn.exec_driver_sql("BEGIN IMMEDIATE")
            else:
                conn.exec_driver_sql("BEGIN")

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a non-expiring sessionmaker bound to the provided engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class DatabaseManager:
    """Controls short write transactions and lock-free concurrent reads across SQLite/Postgres.

    - On SQLite WAL: serializes in-process writers with an RLock and starts write
      transactions with `BEGIN IMMEDIATE` (plus bounded jittered retry for cross-process
      contention). Reads never take the write lock and run concurrently alongside writers.
    - On PostgreSQL: delegates concurrency to MVCC with zero process-local lock.
    """

    def __init__(
        self,
        engine: Engine,
        *,
        session_factory: sessionmaker[Session] | None = None,
        schema: str | None = None,
    ) -> None:
        self.engine = engine
        self.is_sqlite = engine.dialect.name == "sqlite"
        self.session_factory = session_factory or create_session_factory(engine)
        self._schema = schema if not self.is_sqlite else None
        self._write_lock = threading.RLock()

    def _new_session(self) -> Session:
        session = self.session_factory()
        if self._schema:
            session.connection(execution_options={"schema_translate_map": {None: self._schema}})
        return session

    @contextmanager
    def read_session(self) -> Iterator[Session]:
        """Open a short read-only session (never acquires SQLite write lock)."""
        session = self._new_session()
        try:
            yield session
        finally:
            session.close()

    @contextmanager
    def write_transaction(self) -> Iterator[Session]:
        """Open a short atomic write transaction with controlled SQLite write access."""
        if not self.is_sqlite:
            session = self._new_session()
            try:
                with session.begin():
                    yield session
            finally:
                session.close()
            return

        with self._write_lock:
            session = self._new_session()
            prev_mode = getattr(_tx_mode, "immediate", False)
            _tx_mode.immediate = True
            try:
                attempt = 0
                while True:
                    try:
                        session.execute(text("SELECT 1"))
                        break
                    except OperationalError as exc:
                        session.rollback()
                        if not _is_sqlite_busy_error(exc) or attempt >= _MAX_LOCK_RETRIES:
                            raise
                        attempt += 1
                        backoff_s = (0.015 * (2**attempt)) + random.SystemRandom().uniform(
                            0.002, 0.015
                        )
                        time.sleep(backoff_s)

                try:
                    yield session
                    session.commit()
                except Exception:
                    session.rollback()
                    raise
            finally:
                _tx_mode.immediate = prev_mode
                session.close()

    def dispose(self) -> None:
        """Close underlying pooled database connections."""
        self.engine.dispose()


def ping_database(engine: Engine) -> bool:
    """Run a lightweight connectivity check against the database."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True
