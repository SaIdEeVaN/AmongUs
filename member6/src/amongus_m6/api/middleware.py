"""Pure ASGI middleware for correlation IDs, logs, body caps, security headers, and rate limits.

Implemented as raw ASGI middleware (rather than Starlette's BaseHTTPMiddleware) to eliminate
nested anyio task-group overhead under 150+ concurrent connections and avoid streaming upload
disconnect hangs.
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
import uuid
from collections import deque
from typing import TYPE_CHECKING

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

from amongus_m6.core.logging import get_logger, request_id_var

if TYPE_CHECKING:
    from collections.abc import Callable

    from starlette.types import ASGIApp, Message, Receive, Scope, Send

    from amongus_m6.core.security import AuthPrincipal

logger = get_logger(__name__)

_SAFE_REQUEST_ID_RE = re.compile(r"^[a-zA-Z0-9._-]{1,64}$")
_DOCS_PATHS = frozenset({"/docs", "/redoc", "/openapi.json"})
_EXEMPT_RATE_LIMIT_PATHS = frozenset({"/health", "/health/live", "/health/ready"})
_MAX_RATE_LIMIT_KEYS = 4096


class RequestContextMiddleware:
    """Assigns a validated correlation ID and emits one structured completion log per request."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        incoming = headers.get("x-request-id", "")
        req_id = incoming if _SAFE_REQUEST_ID_RE.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(req_id)
        start = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                resp_headers = MutableHeaders(scope=message)
                resp_headers["X-Request-ID"] = req_id
            await send(message)

        try:
            await self._app(scope, receive, send_wrapper)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            logger.info(
                "http_request_completed",
                method=scope.get("method", ""),
                path=scope.get("path", ""),
                status_code=status_code,
                duration_ms=duration_ms,
            )
            request_id_var.reset(token)


class SecurityHeadersMiddleware:
    """Applies baseline defensive HTTP response headers."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        path = scope.get("path", "")

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Referrer-Policy", "no-referrer")
                headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
                if path not in _DOCS_PATHS:
                    headers.setdefault("Cache-Control", "no-store")
                    headers.setdefault(
                        "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
                    )
            await send(message)

        await self._app(scope, receive, send_wrapper)


class MaxRequestBodySizeMiddleware:
    """Rejects requests whose declared Content-Length exceeds the configured limit.

    Upload endpoints additionally enforce an actual streaming byte counter to defend
    against chunked or spoofed Content-Length headers.
    """

    def __init__(self, app: ASGIApp, *, max_bytes: int) -> None:
        self._app = app
        self._max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        content_length = Headers(scope=scope).get("content-length")
        if content_length is not None:
            path = scope.get("path", "")
            try:
                declared_size = int(content_length)
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content={
                        "type": "https://amongus-m6.local/errors/bad-content-length",
                        "title": "Invalid Content-Length",
                        "status": 400,
                        "detail": "Content-Length header must be a valid integer.",
                        "instance": path,
                        "request_id": request_id_var.get(),
                    },
                    media_type="application/problem+json",
                )
                await response(scope, receive, send)
                return
            if declared_size < 0:
                response = JSONResponse(
                    status_code=400,
                    content={
                        "type": "https://amongus-m6.local/errors/bad-content-length",
                        "title": "Invalid Content-Length",
                        "status": 400,
                        "detail": "Content-Length header must be non-negative.",
                        "instance": path,
                        "request_id": request_id_var.get(),
                    },
                    media_type="application/problem+json",
                )
                await response(scope, receive, send)
                return
            if declared_size > self._max_bytes:
                response = JSONResponse(
                    status_code=413,
                    content={
                        "type": "https://amongus-m6.local/errors/payload-too-large",
                        "title": "Payload Too Large",
                        "status": 413,
                        "detail": (
                            f"Request body exceeds maximum allowed size ({self._max_bytes} bytes)."
                        ),
                        "instance": path,
                        "request_id": request_id_var.get(),
                    },
                    media_type="application/problem+json",
                )
                await response(scope, receive, send)
                return
        await self._app(scope, receive, send)


class RateLimitMiddleware:
    """Thread-safe sliding-window rate limiter with separate request and upload buckets.

    Keys by SHA-256 of the Bearer token when supplied (so 75 teams behind one venue NAT
    do not starve one another), falling back to client IP for unauthenticated callers.
    For multi-replica production deployments, enforce equivalent limits at the gateway
    or in Redis (documented in docs/security.md).
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        enabled: bool,
        window_seconds: int = 60,
        api_limit: int = 120,
        upload_limit: int = 10,
        upload_path_suffix: str = "/submissions/upload",
        max_tracked_keys: int = _MAX_RATE_LIMIT_KEYS,
        token_verifier: Callable[[str], AuthPrincipal | None] | None = None,
    ) -> None:
        self._app = app
        self._enabled = enabled
        self._window = float(window_seconds)
        self._api_limit = api_limit
        self._upload_limit = upload_limit
        self._upload_suffix = upload_path_suffix
        self._max_keys = max_tracked_keys
        self._token_verifier = token_verifier
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def _client_key(self, scope: Scope, bucket_kind: str) -> str:
        auth = Headers(scope=scope).get("authorization", "")
        if self._token_verifier is not None and auth.lower().startswith("bearer "):
            token = auth.split(" ", 1)[1].strip()
            if token and self._token_verifier(token) is not None:
                digest = hashlib.sha256(token.encode("utf-8")).hexdigest()[:24]
                return f"{bucket_kind}:tok:{digest}"
        client = scope.get("client")
        client_host = client[0] if client else "unknown"
        return f"{bucket_kind}:ip:{client_host}"

    def _allow(self, key: str, limit: int, now: float) -> tuple[bool, int]:
        cutoff = now - self._window
        with self._lock:
            if len(self._buckets) >= self._max_keys and key not in self._buckets:
                stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
                for stale_key in stale:
                    del self._buckets[stale_key]
                if len(self._buckets) >= self._max_keys:
                    oldest_key = next(iter(self._buckets))
                    del self._buckets[oldest_key]

            timestamps = self._buckets.setdefault(key, deque())
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if len(timestamps) >= limit:
                retry_after = max(1, int(self._window - (now - timestamps[0])) + 1)
                return False, retry_after
            timestamps.append(now)
            return True, 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        path = scope.get("path", "")
        if not self._enabled or path in _EXEMPT_RATE_LIMIT_PATHS:
            await self._app(scope, receive, send)
            return

        is_upload = path.endswith(self._upload_suffix)
        bucket_kind = "upload" if is_upload else "api"
        limit = self._upload_limit if is_upload else self._api_limit
        key = self._client_key(scope, bucket_kind)
        allowed, retry_after = self._allow(key, limit, time.monotonic())
        if not allowed:
            logger.warning(
                "rate_limit_exceeded",
                bucket=bucket_kind,
                path=path,
                retry_after_seconds=retry_after,
            )
            response = JSONResponse(
                status_code=429,
                content={
                    "type": "https://amongus-m6.local/errors/rate-limited",
                    "title": "Rate Limit Exceeded",
                    "status": 429,
                    "detail": (
                        f"Too many {'upload' if is_upload else 'API'} requests; "
                        f"retry after {retry_after}s."
                    ),
                    "instance": path,
                    "request_id": request_id_var.get(),
                },
                media_type="application/problem+json",
                headers={"Retry-After": str(retry_after)},
            )
            await response(scope, receive, send)
            return
        await self._app(scope, receive, send)
