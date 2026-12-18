"""Structured logging and the correlation id (technical-design §8).

Every log line, from our code, uvicorn and libraries alike, goes through structlog and carries the
`correlationId` of the request being served. Headers, cookies and bodies are never logged: the
request line below only ever receives the method, path, status and timing.
"""

import logging
import re
import sys
import time
import uuid
from typing import Any, TextIO

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CORRELATION_HEADER = "X-Correlation-Id"

# An incoming id is echoed into logs and responses, so only plain, short values are accepted.
_SAFE_CORRELATION_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
_OUR_HANDLER = "fieldforce-structlog"

logger = structlog.get_logger(__name__)


def configure_logging(app_env: str, stream: TextIO | None = None) -> None:
    """Route structlog and the standard library through one handler.

    JSON lines in production, a readable console format in development. Safe to call again.
    """
    stream = stream or sys.stderr
    shared: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    final: list[Any]
    if app_env == "development":
        final = [structlog.dev.ConsoleRenderer(colors=stream.isatty())]
    else:
        final = [structlog.processors.format_exc_info, structlog.processors.JSONRenderer()]
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )

    handler = logging.StreamHandler(stream)
    handler.set_name(_OUR_HANDLER)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                *final,
            ],
        )
    )
    root = logging.getLogger()
    for old in [h for h in root.handlers if h.get_name() == _OUR_HANDLER]:
        root.removeHandler(old)
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    # uvicorn would otherwise print its own format; its access line repeats ours and carries
    # the query string.
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.propagate = False


def correlation_id_of(scope: Scope) -> str | None:
    """The correlation id the middleware gave this request, if it ran."""
    state = scope.get("state") or {}
    value = state.get("correlation_id")
    return value if isinstance(value, str) else None


class CorrelationIdMiddleware:
    """Give each request a correlation id and write one log line for it.

    Pure ASGI on purpose: no response buffering, and context variables set by the routes stay
    visible here. Takes `X-Correlation-Id` from the request when it is a plain short value,
    otherwise makes a UUID4.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get(CORRELATION_HEADER, "")
        correlation_id = incoming if _SAFE_CORRELATION_ID.fullmatch(incoming) else str(uuid.uuid4())
        scope.setdefault("state", {})["correlation_id"] = correlation_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(correlationId=correlation_id)

        status = 500  # what the client gets if the app raises before answering
        started = time.perf_counter()

        async def send_with_header(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[CORRELATION_HEADER] = correlation_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        finally:
            # path only: the query string can carry secrets. userId is merged in from the
            # context when get_current_user bound it.
            log = logger.error if status >= 500 else logger.info
            log(
                "request",
                method=scope["method"],
                path=scope["path"],
                status=status,
                durationMs=round((time.perf_counter() - started) * 1000, 1),
            )
            structlog.contextvars.clear_contextvars()
