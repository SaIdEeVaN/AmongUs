"""FastAPI application factory and lifespan hooks."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from amongus_m6.api.middleware import (
    MaxRequestBodySizeMiddleware,
    RateLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from amongus_m6.api.v1.health import router as health_router
from amongus_m6.api.v1.router import api_v1_router
from amongus_m6.core.config import Settings, get_settings
from amongus_m6.core.container import AppContainer, build_container
from amongus_m6.core.errors import register_exception_handlers
from amongus_m6.core.logging import configure_logging, get_logger

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

logger = get_logger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    container: AppContainer | None = None,
) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    cfg = settings or (container.settings if container is not None else get_settings())
    configure_logging(
        log_level=cfg.log_level,
        log_format=cfg.log_format,
        service_name=cfg.service_name,
    )

    owns_container = container is None
    app_container = container if container is not None else build_container(cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "application_starting",
            app_env=cfg.app_env,
            version=cfg.service_version,
            api_worker_count=cfg.api_worker_count,
            queue_backend=cfg.queue_backend,
            rate_limit_enabled=cfg.rate_limit_enabled,
            rate_limit_backend=cfg.rate_limit_backend,
            sandbox_enabled=cfg.sandbox_enabled,
            integration_mode=cfg.integration_mode,
        )
        try:
            yield
        finally:
            if owns_container:
                app_container.dispose()
            logger.info("application_stopped")

    app = FastAPI(
        title="Among Us Live — Member 6 (Sandbox, Scoring, Voting and Prize Engine)",
        version=cfg.service_version,
        description=(
            "Member 6 backend providing hardened submission intake, isolated Docker sandbox "
            "execution, exact-Decimal scoring engine, hash-chained centralized points ledger, "
            "voting/tally, leaderboards, reproducible prizes/certificates, admin controls, "
            "and manual fallbacks."
        ),
        openapi_url="/openapi.json" if cfg.app_env != "production" else None,
        docs_url="/docs" if cfg.app_env != "production" else None,
        redoc_url="/redoc" if cfg.app_env != "production" else None,
        lifespan=lifespan,
    )
    app.state.container = app_container

    # Middleware runs outermost-first in reverse registration order.
    app.add_middleware(MaxRequestBodySizeMiddleware, max_bytes=cfg.max_request_body_bytes)
    app.add_middleware(
        RateLimitMiddleware,
        enabled=cfg.rate_limit_enabled,
        window_seconds=cfg.rate_limit_window_seconds,
        api_limit=cfg.api_rate_limit_per_window,
        upload_limit=cfg.upload_rate_limit_per_window,
        upload_path_suffix=f"{cfg.api_v1_prefix}/submissions/upload",
        token_verifier=app_container.identity_port.verify_session,
    )
    app.add_middleware(SecurityHeadersMiddleware)
    if cfg.cors_allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cfg.cors_allowed_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
        )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_v1_router, prefix=cfg.api_v1_prefix)
    return app


app = create_app()
