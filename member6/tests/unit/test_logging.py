"""Unit tests for structured logging, correlation IDs, and secret redaction."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from amongus_m6.core.logging import configure_logging, get_logger, request_id_var

if TYPE_CHECKING:
    from _pytest.capture import CaptureFixture

pytestmark = pytest.mark.unit


def test_json_logging_includes_metadata_and_redacts_secrets(
    capsys: CaptureFixture[str],
) -> None:
    configure_logging(log_level="INFO", log_format="json", service_name="amongus-m6-test")
    token = request_id_var.set("req-abc-123")
    try:
        logger = get_logger("tests.logging")
        logger.info(
            "auth_event",
            authorization="Bearer super-secret-jwt-value",
            nested={
                "team_pin": "1234",
                "safe_field": "zone-1",
                "items": [{"api_key": "sk-test-value", "note": "Bearer another-secret"}],
            },
            database_url="postgresql://user:pass@localhost/db",
        )
    finally:
        request_id_var.reset(token)

    captured = capsys.readouterr().out.strip().splitlines()
    assert len(captured) == 1
    payload = json.loads(captured[0])

    assert payload["service"] == "amongus-m6-test"
    assert payload["request_id"] == "req-abc-123"
    assert payload["event"] == "auth_event"
    assert payload["level"] == "info"
    assert "timestamp" in payload

    assert payload["authorization"] == "[REDACTED]"
    assert payload["database_url"] == "[REDACTED]"
    assert payload["nested"]["team_pin"] == "[REDACTED]"
    assert payload["nested"]["safe_field"] == "zone-1"
    assert payload["nested"]["items"][0]["api_key"] == "[REDACTED]"
    assert payload["nested"]["items"][0]["note"] == "Bearer [REDACTED]"
    assert "super-secret-jwt-value" not in captured[0]
    assert "another-secret" not in captured[0]
    assert "pass@" not in captured[0]
