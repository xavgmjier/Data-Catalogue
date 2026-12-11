"""Tests for structured logging and request ids."""

import json
import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
import pytest

from app.config import Settings
from app.core.logging import (
    REQUEST_ID_HEADER,
    JsonFormatter,
    RequestIdFilter,
    configure_logging,
    request_id_var,
)
from app.main import create_app

TEST_PAYLOAD = {
    "name": "Trade Confirmations",
    "owner": "Middle Office",
    "description": (
        "Daily export of confirmed trades including instrument type, counterparty, "
        "notional value, and settlement date."
    ),
}


class ListHandler(logging.Handler):
    """A handler that collects the formatted lines in a list."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))


@contextmanager
def captured_json_logs() -> Iterator[list[str]]:
    """Capture the app's JSON lines with the request id filter, as production does."""
    handler = ListHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestIdFilter())
    root = logging.getLogger()
    original_level = root.level
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    try:
        yield handler.lines
    finally:
        root.removeHandler(handler)
        root.setLevel(original_level)


def find_event(lines: list[str], message: str) -> dict[str, object]:
    """The one captured event with this message."""
    events = [json.loads(line) for line in lines]
    matching = [event for event in events if event["message"] == message]
    assert len(matching) == 1
    return matching[0]


def test_configure_logging_is_idempotent_and_disables_access_logs() -> None:
    root = logging.getLogger()
    original_level = root.level
    try:
        configure_logging("DEBUG")
        handlers = [h for h in root.handlers if isinstance(h.formatter, JsonFormatter)]
        assert len(handlers) == 1
        assert isinstance(handlers[0], logging.StreamHandler)
        assert root.level == logging.DEBUG
        assert logging.getLogger("uvicorn.access").disabled

        configure_logging("WARNING")
        handlers = [h for h in root.handlers if isinstance(h.formatter, JsonFormatter)]
        assert len(handlers) == 1
        assert root.level == logging.WARNING
    finally:
        root.setLevel(original_level)


def test_json_formatter_writes_one_json_object_per_line() -> None:
    handler = ListHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestIdFilter())
    logger = logging.getLogger("app.test")
    original_level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    token = request_id_var.set("abc123def456")
    try:
        logger.info("counted %d things", 2, extra={"operation": "TEST"})
    finally:
        request_id_var.reset(token)
        logger.removeHandler(handler)
        logger.setLevel(original_level)

    assert len(handler.lines) == 1
    payload = json.loads(handler.lines[0])
    assert payload["level"] == "INFO"
    assert payload["logger"] == "app.test"
    assert payload["message"] == "counted 2 things"
    assert payload["request_id"] == "abc123def456"
    assert payload["operation"] == "TEST"
    assert payload["timestamp"].endswith("Z")
    assert set(payload) == {"timestamp", "level", "logger", "message", "request_id", "operation"}


def test_a_record_without_the_filter_has_no_request_id() -> None:
    handler = ListHandler()
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("app.test")
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        logger.info("something happened")
    finally:
        logger.removeHandler(handler)

    assert json.loads(handler.lines[0])["request_id"] is None


def test_an_exception_record_includes_the_traceback() -> None:
    handler = ListHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestIdFilter())
    logger = logging.getLogger("app.test")
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        logger.exception("it failed")
    finally:
        logger.removeHandler(handler)

    payload = json.loads(handler.lines[0])
    assert "Traceback" in payload["exception"]
    assert "RuntimeError: boom" in payload["exception"]


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        pytest.param("GET", "/v1/datasets", None, id="list"),
        pytest.param("POST", "/v1/datasets", TEST_PAYLOAD, id="create"),
        pytest.param("DELETE", "/v1/datasets/1", None, id="delete"),
        pytest.param("DELETE", "/v1/datasets/999", None, id="unknown id"),
        pytest.param("GET", "/v1/unknown", None, id="unknown route"),
    ],
)
async def test_every_response_carries_a_request_id(
    client: httpx.AsyncClient, method: str, path: str, payload: dict[str, object] | None
) -> None:
    response = (
        await client.request(method, path)
        if payload is None
        else await client.request(method, path, json=payload)
    )

    assert REQUEST_ID_HEADER in response.headers
    assert response.headers[REQUEST_ID_HEADER]


async def test_a_supplied_request_id_is_echoed(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/datasets", headers={REQUEST_ID_HEADER: "client-id-42"})

    assert response.headers[REQUEST_ID_HEADER] == "client-id-42"


async def test_a_missing_request_id_is_generated_per_request(client: httpx.AsyncClient) -> None:
    first = await client.get("/v1/datasets")
    second = await client.get("/v1/datasets")

    for response in (first, second):
        uuid.UUID(response.headers[REQUEST_ID_HEADER])
    assert first.headers[REQUEST_ID_HEADER] != second.headers[REQUEST_ID_HEADER]


async def test_each_request_logs_one_line(client: httpx.AsyncClient) -> None:
    with captured_json_logs() as lines:
        response = await client.get("/v1/datasets")

    # The test client's own httpx logger also logs; the app itself logs once.
    events = [json.loads(line) for line in lines]
    app_events = [event for event in events if str(event["logger"]).startswith("app.")]
    assert len(app_events) == 1
    event = app_events[0]
    assert event["message"] == "request completed"
    assert event["method"] == "GET"
    assert event["path"] == "/v1/datasets"
    assert event["status"] == 200
    assert event["duration_ms"] >= 0
    assert event["request_id"] == response.headers[REQUEST_ID_HEADER]


async def test_a_create_logs_the_expected_fields(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.handler.addFilter(RequestIdFilter())
    with caplog.at_level(logging.INFO):
        response = await client.post("/v1/datasets", json=TEST_PAYLOAD)

    record = next(r for r in caplog.records if r.getMessage() == "dataset created")
    assert record.levelname == "INFO"
    assert record.operation == "CREATE_DATASET"
    assert record.dataset_id == "4"
    assert record.tag_count == 4
    assert record.curation_ms >= 0
    assert record.request_id == response.headers[REQUEST_ID_HEADER]


async def test_a_delete_logs_the_expected_fields(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.handler.addFilter(RequestIdFilter())
    with caplog.at_level(logging.INFO):
        response = await client.delete("/v1/datasets/1")

    record = next(r for r in caplog.records if r.getMessage() == "dataset deleted")
    assert record.operation == "DELETE_DATASET"
    assert record.dataset_id == "1"
    assert record.request_id == response.headers[REQUEST_ID_HEADER]


async def test_app_errors_log_without_a_stack_trace(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        await client.delete("/v1/datasets/999")
        await client.get("/v1/datasets", params={"limit": 0})

    failures = [r for r in caplog.records if r.getMessage() == "request failed"]
    assert [r.levelname for r in failures] == ["WARNING", "INFO"]
    assert [(r.code, r.status) for r in failures] == [
        ("not_found", 404),
        ("validation_error", 400),
    ]
    assert all(r.exc_info is None for r in failures)


async def test_an_unhandled_error_still_logs_the_request_line() -> None:
    app = create_app(Settings(_env_file=None))

    @app.get("/v1/explode")
    async def explode() -> None:
        raise RuntimeError("boom")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        with captured_json_logs() as lines:
            response = await client.get("/v1/explode")

    completed = find_event(lines, "request completed")
    assert completed["method"] == "GET"
    assert completed["path"] == "/v1/explode"
    assert completed["status"] == 500
    assert REQUEST_ID_HEADER not in response.headers

    unhandled = find_event(lines, "Unhandled error on GET /v1/explode")
    assert "RuntimeError: boom" in str(unhandled["exception"])
    assert unhandled["request_id"] == completed["request_id"]


async def test_the_log_output_never_contains_dataset_text(client: httpx.AsyncClient) -> None:
    with captured_json_logs() as lines:
        await client.post("/v1/datasets", json=TEST_PAYLOAD)
        await client.get("/v1/datasets")
        await client.delete("/v1/datasets/1")

    assert lines
    output = "\n".join(lines)
    for forbidden in (
        "Trade Confirmations",
        "Middle Office",
        "Daily export",
        "Customer Transactions",
        "Inventory Snapshot",
        "Employee Directory",
        "trading",
        "finance",
        "settlements",
        "daily",
    ):
        assert forbidden not in output
