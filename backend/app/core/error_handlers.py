"""Handlers that turn every failure into the standard error shape."""

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import Settings
from app.core.errors import AppError, ValidationError
from app.models.responses import ErrorResponse

logger = logging.getLogger(__name__)

HTTP_ERRORS = {
    404: ("not_found", "Resource not found"),
    405: ("method_not_allowed", "Method not allowed"),
}


def register_error_handlers(app: FastAPI) -> None:
    """Register every exception handler; the only place handlers are added."""
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_request_validation)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(Exception, _handle_unexpected_error)


async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    """Answer an error the API raised on purpose."""
    _log_app_error(exc)
    return _error_response(exc.status_code, exc.code, exc.message, exc.errors)


def _log_app_error(exc: AppError) -> None:
    """Log expected API failures without a stack trace; ids and codes only.

    Invalid input is routine client noise, so it logs at ``info``; every other
    known failure is worth a ``warning``.
    """
    level = logging.INFO if isinstance(exc, ValidationError) else logging.WARNING
    logger.log(level, "request failed", extra={"code": exc.code, "status": exc.status_code})


async def _handle_request_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Turn the framework's raw validation errors into the field messages clients see."""
    if any(_describes_whole_body(error) for error in exc.errors()):
        return _error_response(400, "validation_error", "Request body must be a valid JSON object")
    settings = request.app.state.settings
    errors = _field_messages(exc.errors(), settings)
    return _error_response(400, "validation_error", "Validation failed", errors)


async def _handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Give framework-raised HTTP errors the standard shape."""
    shaped = HTTP_ERRORS.get(exc.status_code)
    if shaped is None:
        # Only 404 and 405 are framework-raised; anything else is treated as unplanned.
        return _error_response(500, "internal_error", "Internal server error")
    code, message = shaped
    return _error_response(exc.status_code, code, message, headers=exc.headers)


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Log the stack trace and answer with the generic 500, never the exception text."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return _error_response(500, "internal_error", "Internal server error")


def _field_messages(errors: Sequence[dict[str, Any]], settings: Settings) -> dict[str, str]:
    """Map each invalid field or parameter to the one message a client sees."""
    messages: dict[str, str] = {}
    for error in errors:
        field = str(error["loc"][-1])
        if field in messages:
            continue
        if error["loc"][0] == "query":
            messages[field] = _query_message(field, settings)
        else:
            messages[field] = _body_message(field, error)
    return messages


def _describes_whole_body(error: dict[str, Any]) -> bool:
    """Whether the error is about the body itself: missing, malformed or not an object."""
    loc = error["loc"]
    return loc[0] == "body" and (len(loc) == 1 or not isinstance(loc[1], str))


def _body_message(field: str, error: dict[str, Any]) -> str:
    """The message for one invalid body field."""
    label = _label(field)
    error_type = error["type"]
    if error_type in ("missing", "string_too_short"):
        return f"{label} is required"
    if error_type == "string_too_long":
        return f"{label} must be at most {error['ctx']['max_length']} characters"
    if error_type == "string_type" and error.get("input") is None:
        # A null value counts as missing, not as a wrong type.
        return f"{label} is required"
    return f"{label} is invalid"


def _query_message(param: str, settings: Settings) -> str:
    """The message for one invalid query parameter; the routes reuse it for range checks."""
    if param == "limit":
        return f"Limit must be a whole number between 1 and {settings.max_page_size}"
    if param == "offset":
        return "Offset must be a whole number of 0 or more"
    return f"{_label(param)} is invalid"


def _label(name: str) -> str:
    """Turn a field or parameter name into the label its message uses."""
    return name.replace("_", " ").capitalize()


def _error_response(
    status_code: int,
    code: str,
    message: str,
    errors: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build the one error shape from its parts."""
    body = ErrorResponse(code=code, message=message, errors=errors)
    return JSONResponse(status_code=status_code, content=body.model_dump(), headers=headers)
