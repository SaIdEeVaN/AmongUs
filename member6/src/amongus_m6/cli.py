"""Operational CLI entrypoint (Phase 1 foundation; worker commands arrive in Phase 2)."""

from __future__ import annotations

import sys

import uvicorn

from amongus_m6.core.config import get_settings


def main() -> int:
    """Start the FastAPI API server using centralized settings."""
    settings = get_settings()
    uvicorn.run(
        "amongus_m6.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_config=None,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
