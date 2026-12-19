"""Every error leaves the API as RFC 7807 ProblemDetails (technical-design §7)."""

import logging
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException

from app.core.logging import CORRELATION_HEADER, correlation_id_of
from app.domain.exceptions import DomainError

logger = logging.getLogger(__name__)

_HTTP_CODES = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 429: "RATE_LIMITED"}


def problem(status: int, code: str, title: str, detail: str, **extra: Any) -> JSONResponse:
    """Build one ProblemDetails response, with the request's correlation id when it has one."""
    correlation_id = extra.pop("correlationId", None) or (
        structlog.contextvars.get_contextvars().get("correlationId")
    )
    body = {
        "type": f"https://fieldforce/errors/{code.lower().replace('_', '-')}",
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
        **extra,
    }
    if correlation_id:
        body["correlationId"] = correlation_id
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


async def _domain_error(_: Request, exc: DomainError) -> JSONResponse:
    return problem(exc.status, exc.code, exc.title, exc.detail, **exc.extra)


async def _http_error(_: Request, exc: HTTPException) -> JSONResponse:
    code = _HTTP_CODES.get(exc.status_code, "HTTP_ERROR")
    return problem(exc.status_code, code, str(exc.detail), str(exc.detail))


async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors: dict[str, list[str]] = {}
    for error in exc.errors():
        # loc is ("body", "title"); drop the source so the key matches the form field
        field = ".".join(str(part) for part in error["loc"][1:]) or str(error["loc"][0])
        if error["type"] == "json_invalid":
            field = "body"  # loc holds a character position here, not a field name
        errors.setdefault(field, []).append(error["msg"])
    return problem(
        400, "VALIDATION_FAILED", "Validation failed", "Check the fields.", errors=errors
    )


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Runs outside the correlation middleware, so the id is read from the request itself.
    correlation_id = correlation_id_of(request.scope)
    with structlog.contextvars.bound_contextvars(correlationId=correlation_id):
        logger.error("Unhandled error", exc_info=exc)
    response = problem(
        500,
        "INTERNAL_ERROR",
        "Unexpected error",
        "Something went wrong.",
        correlationId=correlation_id,
    )
    if correlation_id:
        response.headers[CORRELATION_HEADER] = correlation_id
    return response


async def _rate_limit_error(_: Request, exc: RateLimitExceeded) -> JSONResponse:
    response = problem(429, "RATE_LIMITED", "Too many requests", "Try again later.")
    # The whole window is a safe upper bound for when the next attempt will be accepted
    if exc.limit is not None:
        response.headers["Retry-After"] = str(int(exc.limit.limit.get_expiry()))
    return response


def register_error_handlers(app: FastAPI) -> None:
    """Attach the handlers to the app."""
    app.add_exception_handler(DomainError, _domain_error)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, _http_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(RateLimitExceeded, _rate_limit_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _unexpected_error)
