"""Unit tests for centralized Pydantic Settings validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from amongus_m6.core.config import Settings, get_settings

pytestmark = pytest.mark.unit

_VALID_PROD_SECRET = "x" * 32


def _base_prod_kwargs() -> dict[str, object]:
    return {
        "_env_file": None,
        "app_env": "production",
        "debug": False,
        "auth_mode": "live",
        "internal_service_token": _VALID_PROD_SECRET,
        "integration_mode": "live",
        "member_1_adapter": "http",
        "member_2_adapter": "http",
        "member_3_adapter": "http",
        "member_4_adapter": "http",
        "member_5_adapter": "http",
        "member_7_adapter": "http",
        "member_8_adapter": "http",
    }


def test_default_settings_contain_no_hardcoded_secrets() -> None:
    cfg = Settings(_env_file=None)  # type: ignore[call-arg]
    assert cfg.internal_service_token is None
    assert cfg.jwt_secret_key is None
    assert cfg.sandbox_enabled is False
    assert cfg.sandbox_memory_limit == "256m"
    assert cfg.sandbox_cpu_limit == 1.0
    assert cfg.sandbox_pids_limit == 128
    assert cfg.sandbox_timeout_seconds == 20
    assert cfg.scoring_worker_count == 4
    assert cfg.sandbox_runs_per_submission == 3
    assert cfg.hard_stop_offset_seconds == 22 * 60
    assert cfg.voting_open_offset_seconds == 27 * 60 + 30
    assert cfg.voting_close_offset_seconds == 29 * 60


def test_valid_production_settings_pass() -> None:
    cfg = Settings(**_base_prod_kwargs())  # type: ignore[arg-type]
    assert cfg.app_env == "production"
    assert cfg.cors_allowed_origins == []


@pytest.mark.parametrize(
    ("override", "match"),
    [
        ({"debug": True}, "debug must be false"),
        ({"auth_mode": "mock"}, "auth_mode must be 'live'"),
        ({"internal_service_token": None}, "internal_service_token"),
        ({"internal_service_token": "short"}, "internal_service_token"),
        ({"jwt_secret_key": "too-short"}, "jwt_secret_key"),
        ({"cors_allowed_origins": ["*"]}, "wildcard"),
        ({"integration_mode": "mock"}, "integration_mode='mock'"),
        ({"member_3_adapter": "mock"}, "member_3_adapter"),
    ],
)
def test_production_rejects_unsafe_configuration(
    override: dict[str, object],
    match: str,
) -> None:
    kwargs = _base_prod_kwargs()
    kwargs.update(override)
    with pytest.raises(ValidationError, match=match):
        Settings(**kwargs)  # type: ignore[arg-type]


def test_blank_optional_secrets_and_redis_coerce_to_none() -> None:
    cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        internal_service_token="   ",
        jwt_secret_key="",
        redis_url="   ",
        database_schema="",
    )
    assert cfg.internal_service_token is None
    assert cfg.jwt_secret_key is None
    assert cfg.redis_url is None
    assert cfg.database_schema is None


@pytest.mark.parametrize(
    ("override", "match"),
    [
        ({"api_v1_prefix": "api/v1"}, "must start with '/'"),
        ({"database_schema": "scoring; DROP TABLE x"}, "lowercase letters"),
        ({"sandbox_memory_limit": "256"}, "sandbox_memory_limit"),
        ({"queue_backend": "redis", "redis_url": None}, "redis_url is required"),
        (
            {"voting_open_offset_seconds": 1800, "voting_close_offset_seconds": 1700},
            "voting_open_offset_seconds",
        ),
        (
            {"hard_stop_offset_seconds": 1700, "voting_open_offset_seconds": 1650},
            "hard_stop_offset_seconds",
        ),
        (
            {"max_upload_bytes": 9000, "max_request_body_bytes": 4096},
            "max_upload_bytes",
        ),
        (
            {"max_upload_bytes": 5000, "max_uncompressed_bytes": 4000},
            "max_uncompressed_bytes",
        ),
    ],
)
def test_settings_invariants_reject_invalid_values(
    override: dict[str, object],
    match: str,
) -> None:
    with pytest.raises(ValidationError, match=match):
        Settings(_env_file=None, **override)  # type: ignore[call-arg, arg-type]


def test_get_settings_is_cached_and_strips_trailing_slash() -> None:
    get_settings.cache_clear()
    cfg1 = get_settings()
    cfg2 = get_settings()
    assert cfg1 is cfg2
    assert not cfg1.api_v1_prefix.endswith("/")
    get_settings.cache_clear()
