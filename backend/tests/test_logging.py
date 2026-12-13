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


@pytest.fixture
def restore_root_level() -> Iterator[None]:
    """Give a test a root logger it can re-level; the original level comes back."""
    root = logging.getLogger()
    original_level = root.level
    yield
    root.setLevel(original_level)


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


@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("GET", "/v1/datasets", id="list"),
        pytest.param("GET", "/v1/unknown", id="unknown route"),
    ],
)
async def test_request_ids_are_generated_echoed_and_returned_on_errors(
    client: httpx.AsyncClient, method: str, path: str
) -> None:
    response = await client.request(method, path)

    # Every response, errors included, carries a request id.
    assert REQUEST_ID_HEADER in response.headers
    assert response.headers[REQUEST_ID_HEADER]

    # A supplied request id is echoed; a missing one is generated per request.
    first = await client.get("/v1/datasets", headers={REQUEST_ID_HEADER: "client-id-42"})
    second = await client.get("/v1/datasets")

    assert first.headers[REQUEST_ID_HEADER] == "client-id-42"
    uuid.UUID(second.headers[REQUEST_ID_HEADER])  # generated, so a valid UUID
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


@pytest.mark.parametrize(
    ("method", "path", "message", "operation", "dataset_id"),
    [
        pytest.param("POST", "/v1/datasets", "dataset created", "CREATE_DATASET", "4", id="create"),
        pytest.param(
            "DELETE", "/v1/datasets/1", "dataset deleted", "DELETE_DATASET", "1", id="delete"
        ),
    ],
)
async def test_a_create_and_delete_log_the_expected_fields(
    client: httpx.AsyncClient,
    caplog: pytest.LogCaptureFixture,
    method: str,
    path: str,
    message: str,
    operation: str,
    dataset_id: str,
) -> None:
    caplog.handler.addFilter(RequestIdFilter())
    with caplog.at_level(logging.INFO):
        response = await (
            client.post(path, json=TEST_PAYLOAD) if method == "POST" else client.delete(path)
        )

    record = next(r for r in caplog.records if r.getMessage() == message)
    assert record.levelname == "INFO"
    assert record.operation == operation
    assert record.dataset_id == dataset_id
    assert record.request_id == response.headers[REQUEST_ID_HEADER]
    if method == "POST":
        # Only the create measures the curation and counts the curated tags.
        assert record.tag_count == 4
        assert record.curation_ms >= 0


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

    # The error itself is logged at error level, with the traceback.
    unhandled = find_event(lines, "Unhandled error on GET /v1/explode")
    assert unhandled["level"] == "ERROR"
    assert "Traceback" in str(unhandled["exception"])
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


async def test_create_app_configures_the_log_level(restore_root_level: None) -> None:
    root = logging.getLogger()

    create_app(Settings(_env_file=None, log_level="DEBUG"))

    assert root.level == logging.DEBUG


@pytest.mark.parametrize(
    ("header_value", "expected"),
    [
        pytest.param("client-id-42", "client-id-42", id="a valid id is echoed"),
        pytest.param("spaces spaces", None, id="an id with spaces is replaced"),
        pytest.param("i" * 200, None, id="a 200-character id is replaced"),
    ],
)
async def test_invalid_request_ids_are_replaced_with_generated_ones(
    client: httpx.AsyncClient, header_value: str, expected: str | None
) -> None:
    response = await client.get("/v1/datasets", headers={REQUEST_ID_HEADER: header_value})

    echoed = response.headers[REQUEST_ID_HEADER]
    if expected is None:
        uuid.UUID(echoed)  # replaced, so a valid UUID
        assert echoed != header_value
    else:
        assert echoed == expected


def test_the_formatter_serialises_values_that_are_not_json_safe() -> None:
    handler = ListHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestIdFilter())
    logger = logging.getLogger("app.test")
    original_level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        logger.info("odd extra", extra={"odd_field": {"a set", "of things"}})
    finally:
        logger.removeHandler(handler)
        logger.setLevel(original_level)

    # One valid JSON line came out; the set was stringified, not dropped.
    assert len(handler.lines) == 1
    payload = json.loads(handler.lines[0])
    assert payload["message"] == "odd extra"
    assert "set" in payload["odd_field"]
