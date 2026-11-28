"""Consistent, non-leaky error responses."""
from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Dict, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("gethired.errors")


class AppError(Exception):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "bad_request"

    def __init__(self, message: str, *, details: Optional[Dict[str, Any]] = None,
                 status_code: Optional[int] = None, code: Optional[str] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class ValidationError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "validation_error"


class AuthenticationError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "authentication_failed"


class PermissionDeniedError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "permission_denied"


class RateLimitError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "rate_limited"


class ProviderError(AppError):
    """Upstream AI provider failure (normalized)."""

    status_code = status.HTTP_502_BAD_GATEWAY
    code = "provider_error"


class ProviderAuthError(ProviderError):
    code = "provider_auth_error"


class ProviderRateLimitError(ProviderError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "provider_rate_limited"


class ProviderTimeoutError(ProviderError):
    status_code = status.HTTP_504_GATEWAY_TIMEOUT
    code = "provider_timeout"


class NoProviderConfiguredError(AppError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "no_provider_configured"


def _payload(code: str, message: str, details: Any = None, request_id: str = "") -> Dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}, "request_id": request_id}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):  # noqa: ANN001
        rid = getattr(request.state, "request_id", str(uuid.uuid4()))
        # The reason must be visible in the server log, not only in the HTTP body.
        logger.warning("api error [%s] %s %s: %s | details=%s",
                       rid, request.method, request.url.path, exc.message,
                       json.dumps(exc.details, default=str)[:900] if exc.details else "{}")
        return JSONResponse(status_code=exc.status_code, content=_payload(exc.code, exc.message, exc.details, rid))

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):  # noqa: ANN001
        rid = getattr(request.state, "request_id", "")
        errors = []
        for e in exc.errors():
            errors.append({"field": ".".join(str(x) for x in e.get("loc", [])), "message": e.get("msg", "")})
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_payload("validation_error", "Request validation failed", {"fields": errors}, rid),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):  # noqa: ANN001
        rid = getattr(request.state, "request_id", "")
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(status_code=exc.status_code, content=_payload("http_error", detail, {}, rid))

    @app.exception_handler(IntegrityError)
    async def _integrity(request: Request, exc: IntegrityError):  # noqa: ANN001
        logger.warning("integrity error: %s", exc.__class__.__name__)
        rid = getattr(request.state, "request_id", "")
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_payload("conflict", "The request conflicts with existing data", {}, rid),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):  # noqa: ANN001
        rid = getattr(request.state, "request_id", "")
        logger.exception("unhandled error [%s]: %s", rid, exc.__class__.__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_payload("internal_error", "An unexpected error occurred", {}, rid),
        )
