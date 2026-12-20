"""Domain exceptions and RFC 7807 Problem Details exception handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class DomainError(Exception):
    """Base class for structured domain-level errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    error_type: str = "https://api.example.com/problems/domain-error"
    title: str = "Domain Error"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class ConflictError(DomainError):
    """Raised when a uniqueness or state invariant conflict occurs (HTTP 409)."""

    status_code = status.HTTP_409_CONFLICT
    error_type = "https://api.example.com/problems/conflict"
    title = "Resource Conflict"


class AuthenticationError(DomainError):
    """Raised when credentials or tokens are missing, expired, or invalid (HTTP 401)."""

    status_code = status.HTTP_401_UNAUTHORIZED
    error_type = "https://api.example.com/problems/unauthorized"
    title = "Authentication Failed"


class ForbiddenError(DomainError):
    """Raised when an authenticated user lacks permission for a resource (HTTP 403)."""

    status_code = status.HTTP_403_FORBIDDEN
    error_type = "https://api.example.com/problems/forbidden"
    title = "Access Forbidden"


class NotFoundError(DomainError):
    """Raised when a requested entity does not exist (HTTP 404)."""

    status_code = status.HTTP_404_NOT_FOUND
    error_type = "https://api.example.com/problems/not-found"
    title = "Resource Not Found"


def _build_problem_response(
    request: Request,
    status_code: int,
    error_type: str,
    title: str,
    detail: str,
    extra: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Format an RFC 7807 `application/problem+json` response."""
    payload: dict[str, Any] = {
        "type": error_type,
        "title": title,
        "status": status_code,
        "detail": detail,
        "instance": str(request.url.path),
    }
    request_id = getattr(request.state, "request_id", None)
    if request_id:
        payload["request_id"] = request_id
    if extra:
        payload.update(extra)

    return JSONResponse(
        status_code=status_code,
        content=payload,
        media_type="application/problem+json",
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach RFC 7807 handlers for domain, validation, and HTTP errors."""

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if exc.status_code == status.HTTP_401_UNAUTHORIZED
            else None
        )
        return _build_problem_response(
            request=request,
            status_code=exc.status_code,
            error_type=exc.error_type,
            title=exc.title,
            detail=exc.detail,
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        formatted_errors = [
            {
                "loc": list(err.get("loc", [])),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "validation_error"),
            }
            for err in exc.errors()
        ]
        return _build_problem_response(
            request=request,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_type="https://api.example.com/problems/validation-error",
            title="Validation Error",
            detail="One or more request parameters failed schema validation.",
            extra={"errors": formatted_errors},
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return _build_problem_response(
            request=request,
            status_code=exc.status_code,
            error_type=f"https://api.example.com/problems/http-{exc.status_code}",
            title="HTTP Error",
            detail=str(exc.detail),
            headers=dict(exc.headers) if exc.headers else None,
        )
