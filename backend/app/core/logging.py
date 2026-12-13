"""Structured logging: one JSON object per line, and one request id per request.

Every line carries the current ``request_id`` so a request's lines can be told
apart without correlating by timing. Only ids, codes and counts are logged,
never the dataset text: a data catalogue may describe sensitive data.
"""

import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

REQUEST_ID_HEADER = "X-Request-ID"
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

logger = logging.getLogger(__name__)

# The attributes every LogRecord already has; anything else came in via ``extra=``.
STANDARD_RECORD_FIELDS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "request_id",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }
)


class RequestIdFilter(logging.Filter):
    """Stamp every record with the request id of the context that emitted it."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    """Format one record as one JSON object on a single line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC)
            .isoformat()
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        payload.update(self._extra_fields(record))
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)

    def _extra_fields(self, record: logging.LogRecord) -> dict[str, Any]:
        """The fields a caller passed via ``extra=``, without the standard ones."""
        return {
            key: value
            for key, value in record.__dict__.items()
            if key not in STANDARD_RECORD_FIELDS
        }


def configure_logging(level: str = "INFO") -> None:
    """Install the single stdout handler with the JSON formatter; silence access logs.

    Idempotent: a repeated call only updates the level, so building several
    apps never stacks handlers. The ``uvicorn.access`` logger is disabled so
    each request is logged once, by our middleware.
    """
    root = logging.getLogger()
    root.setLevel(level.upper())
    if not any(isinstance(handler.formatter, JsonFormatter) for handler in root.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        handler.addFilter(RequestIdFilter())
        root.addHandler(handler)
    logging.getLogger("uvicorn.access").disabled = True


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Give each request an id and log one line per request."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Carry the request id in a context variable and through the response."""
        incoming_id = request.headers.get(REQUEST_ID_HEADER)
        request_id = incoming_id if REQUEST_ID_PATTERN.fullmatch(incoming_id or "") else None
        if request_id is None:
            request_id = uuid.uuid4().hex
        request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            # An unhandled error propagates after this line; its 500 response is
            # built outside this middleware, so its header is best-effort.
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "request completed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": status,
                    "duration_ms": duration_ms,
                },
            )
