"""Centralized environment-driven configuration powered by Pydantic Settings."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["development", "testing", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LogFormat = Literal["json", "console"]
AuthMode = Literal["mock", "live"]
QueueBackend = Literal["db", "redis"]
RateLimitBackend = Literal["memory", "external_gateway"]
IntegrationMode = Literal["mock", "live"]
AdapterMode = Literal["mock", "http", "db"]

_SCHEMA_NAME_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
_MEMORY_LIMIT_RE = re.compile(r"^[1-9][0-9]*[kmgKMG]$")
_MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """Application settings loaded from environment variables or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Service identity & runtime
    service_name: str = Field(default="amongus-m6", min_length=1, max_length=64)
    service_version: str = Field(default="0.1.0", min_length=1, max_length=32)
    app_env: AppEnv = "development"
    debug: bool = False
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_worker_count: int = Field(default=1, ge=1, le=32)
    api_v1_prefix: str = "/api/v1"

    # Logging
    log_level: LogLevel = "INFO"
    log_format: LogFormat = "json"

    # Database (SQLite WAL locally; PostgreSQL recommended for live event)
    database_url: str = "sqlite:///./data/amongus_m6.db"
    database_schema: str | None = None
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=100)
    db_echo: bool = False

    # Queue backend ("db" authoritative lease queue; "redis" adds wake-up signal)
    queue_backend: QueueBackend = "db"
    redis_url: str | None = None

    # Security & authentication (no hardcoded secret defaults)
    auth_mode: AuthMode = "mock"
    internal_service_token: SecretStr | None = None
    jwt_secret_key: SecretStr | None = None
    jwt_algorithm: Literal["HS256", "RS256", "EdDSA"] = "HS256"
    cors_allowed_origins: list[str] = Field(default_factory=list)
    max_request_body_bytes: int = Field(default=6 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    rate_limit_enabled: bool = True
    rate_limit_backend: RateLimitBackend = "memory"
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    api_rate_limit_per_window: int = Field(default=120, ge=1, le=10000)
    upload_rate_limit_per_window: int = Field(default=10, ge=1, le=1000)

    # Sandbox resource configuration (worker plane only; Phase 2 execution)
    sandbox_enabled: bool = False
    sandbox_image: str = "amongus-m6-runner:local"
    sandbox_memory_limit: str = "256m"
    sandbox_cpu_limit: float = Field(default=1.0, gt=0.0, le=8.0)
    sandbox_pids_limit: int = Field(default=128, ge=16, le=2048)
    sandbox_timeout_seconds: int = Field(default=20, ge=1, le=120)
    sandbox_runs_per_submission: int = Field(default=3, ge=1, le=9)
    scoring_worker_count: int = Field(default=4, ge=1, le=64)
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=25 * 1024 * 1024)
    max_uncompressed_bytes: int = Field(default=25 * 1024 * 1024, ge=1024, le=200 * 1024 * 1024)
    max_zip_entries: int = Field(default=200, ge=1, le=2000)
    max_zip_file_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=25 * 1024 * 1024)
    max_zip_compression_ratio: int = Field(default=50, ge=2, le=500)
    staging_dir: str = "./data/staging"
    max_queue_depth: int = Field(default=500, ge=10, le=10000)

    # Event round timing offsets (seconds relative to round start)
    hard_stop_offset_seconds: int = Field(default=22 * 60, ge=1)
    voting_open_offset_seconds: int = Field(default=27 * 60 + 30, ge=1)
    voting_close_offset_seconds: int = Field(default=29 * 60, ge=1)

    # Replaceable integration adapter modes (Members 1-5, 7, 8)
    integration_mode: IntegrationMode = "mock"
    member_1_adapter: AdapterMode = "mock"
    member_2_adapter: AdapterMode = "mock"
    member_3_adapter: AdapterMode = "mock"
    member_4_adapter: AdapterMode = "mock"
    member_5_adapter: AdapterMode = "mock"
    member_7_adapter: AdapterMode = "mock"
    member_8_adapter: AdapterMode = "mock"

    @field_validator("api_v1_prefix")
    @classmethod
    def _validate_api_prefix(cls, value: str) -> str:
        normalized = value.rstrip("/")
        if not normalized.startswith("/"):
            raise ValueError("api_v1_prefix must start with '/'")
        return normalized

    @field_validator("database_schema")
    @classmethod
    def _validate_database_schema(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if not _SCHEMA_NAME_RE.match(value):
            raise ValueError(
                "database_schema must contain only lowercase letters, digits, and underscores"
            )
        return value

    @field_validator("sandbox_memory_limit")
    @classmethod
    def _validate_memory_limit(cls, value: str) -> str:
        if not _MEMORY_LIMIT_RE.match(value):
            raise ValueError("sandbox_memory_limit must match pattern like '256m' or '1g'")
        return value.lower()

    @field_validator("internal_service_token", "jwt_secret_key", mode="before")
    @classmethod
    def _blank_secret_to_none(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("redis_url", mode="before")
    @classmethod
    def _blank_redis_to_none(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @model_validator(mode="after")
    def _validate_invariants(self) -> Self:
        if self.voting_open_offset_seconds >= self.voting_close_offset_seconds:
            raise ValueError("voting_open_offset_seconds must be < voting_close_offset_seconds")
        if self.hard_stop_offset_seconds > self.voting_open_offset_seconds:
            raise ValueError("hard_stop_offset_seconds must be <= voting_open_offset_seconds")
        if self.max_upload_bytes > self.max_request_body_bytes:
            raise ValueError("max_upload_bytes must be <= max_request_body_bytes")
        if self.max_uncompressed_bytes < self.max_upload_bytes:
            raise ValueError("max_uncompressed_bytes must be >= max_upload_bytes")
        if self.queue_backend == "redis" and not self.redis_url:
            raise ValueError("redis_url is required when queue_backend='redis'")
        if (
            self.rate_limit_enabled
            and self.rate_limit_backend == "memory"
            and self.api_worker_count > 1
        ):
            raise ValueError(
                "In-memory rate limiting requires api_worker_count=1; "
                "set rate_limit_backend='external_gateway' for multi-worker deployments."
            )

        is_deployed = self.app_env in ("staging", "production")
        if is_deployed:
            if self.debug:
                raise ValueError("debug must be false in staging/production")
            if self.auth_mode != "live":
                raise ValueError("auth_mode must be 'live' in staging/production")
            if "*" in self.cors_allowed_origins:
                raise ValueError("wildcard '*' CORS origin is forbidden in staging/production")

        if is_deployed or self.auth_mode == "live":
            token = (
                self.internal_service_token.get_secret_value()
                if self.internal_service_token
                else ""
            )
            if len(token) < _MIN_SECRET_LENGTH:
                raise ValueError(
                    f"internal_service_token must be set and >= {_MIN_SECRET_LENGTH} chars "
                    "in staging/production or when auth_mode='live'"
                )
            if self.jwt_secret_key is not None:
                jwt_val = self.jwt_secret_key.get_secret_value()
                if len(jwt_val) < _MIN_SECRET_LENGTH:
                    raise ValueError(
                        f"jwt_secret_key must be >= {_MIN_SECRET_LENGTH} chars when configured"
                    )

        if self.app_env == "production":
            if self.integration_mode == "mock":
                raise ValueError("integration_mode='mock' is forbidden in production")
            adapter_fields = {
                "member_1_adapter": self.member_1_adapter,
                "member_2_adapter": self.member_2_adapter,
                "member_3_adapter": self.member_3_adapter,
                "member_4_adapter": self.member_4_adapter,
                "member_5_adapter": self.member_5_adapter,
                "member_7_adapter": self.member_7_adapter,
                "member_8_adapter": self.member_8_adapter,
            }
            mock_adapters = [name for name, mode in adapter_fields.items() if mode == "mock"]
            if mock_adapters:
                raise ValueError(
                    f"mock adapters are forbidden in production: {', '.join(mock_adapters)}"
                )

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings loaded from the environment."""
    return Settings()
