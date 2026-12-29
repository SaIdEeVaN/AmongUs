"""Targeted tests for remediation guards, Postgres SKIP LOCKED reaper, and legacy helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import uvicorn
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from amongus_m6 import cli
from amongus_m6.api.dependencies import get_app_settings, get_container
from amongus_m6.core.config import Settings
from amongus_m6.queue.db_queue import DbQueueAdapter


def test_config_enforces_single_process_in_memory_rate_limiting() -> None:
    with pytest.raises(ValidationError, match="api_worker_count=1"):
        Settings(  # type: ignore[call-arg]
            _env_file=None,
            api_worker_count=2,
            rate_limit_enabled=True,
            rate_limit_backend="memory",
        )

    multi_gw = Settings(  # type: ignore[call-arg]
        _env_file=None,
        api_worker_count=4,
        rate_limit_enabled=True,
        rate_limit_backend="external_gateway",
    )
    assert multi_gw.api_worker_count == 4
    assert multi_gw.rate_limit_backend == "external_gateway"

    multi_disabled = Settings(  # type: ignore[call-arg]
        _env_file=None,
        api_worker_count=2,
        rate_limit_enabled=False,
        rate_limit_backend="memory",
    )
    assert multi_disabled.rate_limit_enabled is False


def test_recover_expired_leases_uses_skip_locked_on_postgresql() -> None:
    captured_sql: list[str] = []

    class _FakeSession:
        def execute(self, stmt: object) -> SimpleNamespace:
            compiled = stmt.compile(dialect=postgresql.dialect())  # type: ignore[attr-defined]
            captured_sql.append(str(compiled))
            return SimpleNamespace(scalars=lambda: SimpleNamespace(all=list))

        def flush(self) -> None:
            pass

    class _FakeCtx:
        def __enter__(self) -> _FakeSession:
            return _FakeSession()

        def __exit__(self, *_args: object) -> None:
            pass

    fake_db = MagicMock()
    fake_db.is_sqlite = False
    fake_db.write_transaction.return_value = _FakeCtx()

    adapter = DbQueueAdapter(fake_db)
    recovered = adapter.recover_expired_leases(now_utc=datetime(2026, 12, 28, 10, 0, tzinfo=UTC))
    assert recovered == 0
    assert len(captured_sql) == 1
    assert "FOR UPDATE SKIP LOCKED" in captured_sql[0]


def test_legacy_api_dependencies_and_cli_main(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_settings = Settings(_env_file=None, api_host="127.0.0.1", api_port=8123)  # type: ignore[call-arg]
    fake_container = SimpleNamespace(settings=fake_settings)
    fake_request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(container=fake_container))
    )
    assert get_container(fake_request) is fake_container  # type: ignore[arg-type]
    assert get_app_settings(fake_container) is fake_settings  # type: ignore[arg-type]

    called: dict[str, object] = {}

    def _fake_run(app_str: str, **kwargs: object) -> None:
        called["app"] = app_str
        called.update(kwargs)

    monkeypatch.setattr(cli, "get_settings", lambda: fake_settings)
    monkeypatch.setattr(uvicorn, "run", _fake_run)
    assert cli.main() == 0
    assert called["app"] == "amongus_m6.main:app"
    assert called["port"] == 8123
