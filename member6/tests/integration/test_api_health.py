"""Integration tests for FastAPI app startup, health/readiness probes, and middleware."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from amongus_m6.core.config import Settings
from amongus_m6.core.container import build_container
from amongus_m6.core.errors import ForbiddenError
from amongus_m6.main import create_app
from amongus_m6.queue.port import QueueHealth
from amongus_m6.sandbox.port import SandboxHealth

if TYPE_CHECKING:
    from pathlib import Path

    from amongus_m6.core.clock import FixedClock

pytestmark = pytest.mark.integration


class _UnhealthyQueue:
    def health_check(self) -> QueueHealth:
        return QueueHealth(backend="db", reachable=False, pending_depth=None)


class _BrokenQueue:
    def health_check(self) -> QueueHealth:
        raise RuntimeError("secret-connection-string")


class _UnhealthyEnabledSandbox:
    def health_check(self) -> SandboxHealth:
        return SandboxHealth(
            enabled=True,
            runtime="docker",
            reachable=False,
            detail="daemon offline",
        )


def test_health_and_liveness_endpoints(client: TestClient) -> None:
    for path in ("/health", "/health/live"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["service"] == "amongus-m6"
        assert body["environment"] == "testing"
        assert body["timestamp_utc"] == "2026-12-27T15:30:00+00:00"
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"
        assert resp.headers["Referrer-Policy"] == "no-referrer"
        assert resp.headers["Cache-Control"] == "no-store"
        assert "default-src 'none'" in resp.headers["Content-Security-Policy"]
        assert resp.headers["X-Request-ID"]


def test_readiness_endpoint_ready_with_disabled_sandbox(client: TestClient) -> None:
    resp = client.get("/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ready"
    by_name = {item["name"]: item for item in body["checks"]}
    assert by_name["database"] == {"name": "database", "status": "ok", "required": True}
    assert by_name["queue"] == {"name": "queue", "status": "ok", "required": True}
    assert by_name["sandbox"] == {"name": "sandbox", "status": "disabled", "required": False}


def test_readiness_returns_503_when_queue_or_sandbox_unavailable(
    test_settings: Settings,
    fixed_clock: FixedClock,
) -> None:
    for queue_impl, sandbox_impl, expected_down in (
        (_UnhealthyQueue(), None, "queue"),
        (_BrokenQueue(), None, "queue"),
        (None, _UnhealthyEnabledSandbox(), "sandbox"),
    ):
        built = build_container(
            test_settings,
            clock=fixed_clock,
            queue=queue_impl,
            sandbox=sandbox_impl,
        )
        try:
            app = create_app(container=built)
            with TestClient(app) as c:
                resp = c.get("/health/ready")
            assert resp.status_code == 503
            assert "secret-connection-string" not in resp.text
            body = resp.json()
            assert body["status"] == "not_ready"
            by_name = {item["name"]: item for item in body["checks"]}
            assert by_name[expected_down]["status"] == "unavailable"
        finally:
            built.dispose()


def test_readiness_returns_503_when_database_fails(
    test_settings: Settings,
    fixed_clock: FixedClock,
) -> None:
    built = build_container(test_settings, clock=fixed_clock)
    built.db_engine.dispose()
    # Replace execute path by using a bad SQLite file URI that cannot open a directory.
    bad_settings = test_settings.model_copy(
        update={"database_url": "sqlite:///nonexistent-dir-check/\x00invalid.db"}
    )
    # Use monkeypatch-style override on ping_database cleanly:
    from unittest.mock import patch

    assert bad_settings.database_url
    try:
        app = create_app(container=built)
        with (
            patch(
                "amongus_m6.core.container.ping_database",
                side_effect=RuntimeError("db-secret-dsn"),
            ),
            TestClient(app) as c,
        ):
            resp = c.get("/health/ready")
        assert resp.status_code == 503
        assert "db-secret-dsn" not in resp.text
        by_name = {item["name"]: item for item in resp.json()["checks"]}
        assert by_name["database"]["status"] == "unavailable"
    finally:
        built.dispose()


def test_system_info_and_openapi(client: TestClient) -> None:
    resp = client.get("/api/v1/system/info")
    assert resp.status_code == 200
    body = resp.json()
    assert body["api_version"] == "v1"
    assert body["phase"] == "phase-16-independent-completion"
    assert body["scoring_enabled"] is False
    assert body["sandbox_enabled"] is False

    openapi_resp = client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    assert "/health/live" in openapi_resp.json()["paths"]
    assert "/health/ready" in openapi_resp.json()["paths"]


def test_docs_disabled_in_production(tmp_path: Path) -> None:
    prod_settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="production",
        auth_mode="live",
        internal_service_token="p" * 32,
        integration_mode="live",
        member_1_adapter="http",
        member_2_adapter="http",
        member_3_adapter="http",
        member_4_adapter="http",
        member_5_adapter="http",
        member_7_adapter="http",
        member_8_adapter="http",
        database_url=f"sqlite:///{tmp_path / 'prod.db'}",
    )
    # Build mock-backed container directly to verify FastAPI production route hiding.
    dev_container = build_container(
        Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'prod.db'}")  # type: ignore[call-arg]
    )
    try:
        app = create_app(settings=prod_settings, container=dev_container)
        with TestClient(app) as c:
            assert c.get("/openapi.json").status_code == 404
            assert c.get("/docs").status_code == 404
            assert c.get("/health/live").status_code == 200
    finally:
        dev_container.dispose()


def test_request_id_sanitization_and_problem_details(client: TestClient) -> None:
    ok_resp = client.get("/health/live", headers={"X-Request-ID": "valid-id_1.2"})
    assert ok_resp.headers["X-Request-ID"] == "valid-id_1.2"

    bad_resp = client.get("/health/live", headers={"X-Request-ID": "bad id with spaces!!"})
    assert bad_resp.headers["X-Request-ID"] != "bad id with spaces!!"
    assert len(bad_resp.headers["X-Request-ID"]) == 32

    not_found = client.get("/api/v1/does-not-exist")
    assert not_found.status_code == 404
    assert not_found.headers["content-type"].startswith("application/problem+json")
    assert not_found.json()["status"] == 404
    assert not_found.json()["request_id"] == not_found.headers["X-Request-ID"]


def test_content_length_middleware_guards(client: TestClient) -> None:
    too_large = client.post("/health/live", headers={"Content-Length": "999999"})
    assert too_large.status_code == 413
    assert too_large.headers["content-type"].startswith("application/problem+json")

    invalid = client.post("/health/live", headers={"Content-Length": "not-a-number"})
    assert invalid.status_code == 400

    negative = client.post("/health/live", headers={"Content-Length": "-10"})
    assert negative.status_code == 400


def test_app_error_and_unexpected_exception_handlers(
    test_settings: Settings,
    fixed_clock: FixedClock,
) -> None:
    built = build_container(test_settings, clock=fixed_clock)
    try:
        app = create_app(container=built)

        @app.get("/_test/forbidden")
        async def _forbidden() -> None:
            raise ForbiddenError("Role required")

        @app.get("/_test/crash")
        async def _crash() -> None:
            raise RuntimeError("sensitive internal traceback detail")

        with TestClient(app, raise_server_exceptions=False) as c:
            r1 = c.get("/_test/forbidden")
            assert r1.status_code == 403
            assert r1.json()["detail"] == "Role required"

            r2 = c.get("/_test/crash")
            assert r2.status_code == 500
            assert "sensitive internal traceback detail" not in r2.text
            assert r2.json()["title"] == "Internal Server Error"
    finally:
        built.dispose()
