"""Application error hierarchy and RFC 7807 Problem Details handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from amongus_m6.core.logging import get_logger, request_id_var

logger = get_logger(__name__)


class AppError(Exception):
    """Base error mapped cleanly to an RFC 7807 Problem Details HTTP response."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_type: str = "https://amongus-m6.local/errors/internal"
    title: str = "Internal Server Error"

    def __init__(
        self,
        detail: str,
        *,
        extra: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.extra = extra or {}
        self.headers = headers or {}


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    error_type = "https://amongus-m6.local/errors/not-found"
    title = "Resource Not Found"


class ValidationFailedError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    error_type = "https://amongus-m6.local/errors/validation-failed"
    title = "Validation Failed"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    error_type = "https://amongus-m6.local/errors/conflict"
    title = "Conflict"


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_type = "https://amongus-m6.local/errors/unauthorized"
    title = "Unauthorized"


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    error_type = "https://amongus-m6.local/errors/forbidden"
    title = "Forbidden"


class RateLimitExceededError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_type = "https://amongus-m6.local/errors/rate-limited"
    title = "Rate Limit Exceeded"


class ServiceUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_type = "https://amongus-m6.local/errors/service-unavailable"
    title = "Service Unavailable"


class NotImplementedContractError(AppError):
    status_code = status.HTTP_501_NOT_IMPLEMENTED
    error_type = "https://amongus-m6.local/errors/not-implemented"
    title = "Contract Defined — Not Yet Implemented"


def _problem_response(
    *,
    status_code: int,
    error_type: str,
    title: str,
    detail: str,
    instance: str,
    extra: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": error_type,
        "title": title,
        "status": status_code,
        "detail": detail,
        "instance": instance,
        "request_id": request_id_var.get(),
    }
    if extra:
        body.update(extra)
    return JSONResponse(
        status_code=status_code,
        content=body,
        media_type="application/problem+json",
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach RFC 7807 Problem Details handlers to a FastAPI application."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "app_error",
            status_code=exc.status_code,
            error_type=exc.error_type,
            path=request.url.path,
        )
        return _problem_response(
            status_code=exc.status_code,
            error_type=exc.error_type,
            title=exc.title,
            detail=exc.detail,
            instance=request.url.path,
            extra=exc.extra,
            headers=exc.headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "HTTP error"
        return _problem_response(
            status_code=exc.status_code,
            error_type="https://amongus-m6.local/errors/http",
            title=f"HTTP {exc.status_code}",
            detail=detail,
            instance=request.url.path,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return _problem_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            error_type="https://amongus-m6.local/errors/request-validation",
            title="Request Validation Failed",
            detail="One or more request fields failed validation.",
            instance=request.url.path,
            extra={"errors": errors},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_exception", path=request.url.path, error_class=type(exc).__name__
        )
        return _problem_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_type="https://amongus-m6.local/errors/internal",
            title="Internal Server Error",
            detail="An unexpected internal error occurred.",
            instance=request.url.path,
        )
