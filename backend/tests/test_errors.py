"""Tests for the error classes and the handlers that shape every failure."""

import logging
from collections.abc import AsyncIterator
from typing import Annotated

import httpx
import pytest
from fastapi import FastAPI, Query

from app.config import Settings
from app.core.errors import AppError, CurationError, NotFoundError, ValidationError
from app.main import create_app
from app.models.dataset import DatasetCreate
from app.models.responses import DataResponse

TEST_PAYLOAD = {
    "name": "Trade Confirmations",
    "owner": "Middle Office",
    "description": (
        "Daily export of confirmed trades including instrument type, counterparty, "
        "notional value, and settlement date."
    ),
}

LIMIT_MESSAGE = "Limit must be a whole number between 1 and 100"
OFFSET_MESSAGE = "Offset must be a whole number of 0 or more"


def with_field(field: str, value: object) -> dict[str, object]:
    """The test payload with one field replaced."""
    return {**TEST_PAYLOAD, field: value}


def without_field(field: str) -> dict[str, object]:
    """The test payload with one field removed."""
    return {key: value for key, value in TEST_PAYLOAD.items() if key != field}


def make_app(settings: Settings | None = None) -> FastAPI:
    """The real factory plus throwaway routes that raise the handled errors."""
    if settings is None:
        settings = Settings(_env_file=None)
    app = create_app(settings)
    max_page_size = settings.max_page_size
    default_page_size = settings.default_page_size

    @app.post("/v1/datasets", response_model=DataResponse[str])
    async def create_dataset(dataset: DatasetCreate) -> DataResponse[str]:
        """Throwaway route: only its validation errors matter."""
        return DataResponse[str](data="ok")

    @app.get("/v1/datasets", response_model=DataResponse[str])
    async def list_datasets(
        limit: Annotated[int, Query(ge=1, le=max_page_size)] = default_page_size,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> DataResponse[str]:
        """Throwaway route: only its query errors matter."""
        return DataResponse[str](data="ok")

    @app.get("/v1/missing-id")
    async def missing_dataset() -> None:
        raise NotFoundError()

    @app.get("/v1/curation-failed")
    async def failing_curation() -> None:
        raise CurationError()

    @app.get("/v1/invalid")
    async def invalid_range() -> None:
        raise ValidationError(errors={"limit": LIMIT_MESSAGE})

    @app.get("/v1/unexpected")
    async def unexpected_failure() -> None:
        raise RuntimeError("boom")

    return app


@pytest.fixture
async def error_client() -> AsyncIterator[httpx.AsyncClient]:
    """Client for the app with the throwaway raising routes."""
    transport = httpx.ASGITransport(app=make_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def lenient_client() -> AsyncIterator[httpx.AsyncClient]:
    """Client that reports the 500 body instead of re-raising the original exception.

    Starlette re-raises an unhandled exception after the catch-all handler answered,
    and ``raise_app_exceptions=False`` is the transport httpx documents for this case.
    """
    transport = httpx.ASGITransport(app=make_app(), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


# (case, payload, expected field message)
INVALID_BODIES = [
    pytest.param(without_field("name"), {"name": "Name is required"}, id="missing field"),
    pytest.param(with_field("name", None), {"name": "Name is required"}, id="null"),
    pytest.param(with_field("name", ""), {"name": "Name is required"}, id="empty"),
    pytest.param(with_field("name", "   "), {"name": "Name is required"}, id="whitespace only"),
    pytest.param(with_field("name", 123), {"name": "Name is invalid"}, id="wrong type"),
    pytest.param(
        with_field("name", "a" * 101),
        {"name": "Name must be at most 100 characters"},
        id="too long",
    ),
    pytest.param(without_field("owner"), {"owner": "Owner is required"}, id="missing owner"),
]

BROKEN_BODIES = [
    pytest.param('{"name": "x"', id="malformed json"),
    pytest.param("[1, 2]", id="json array"),
    pytest.param('"hello"', id="json string"),
    pytest.param("null", id="json null"),
    pytest.param("", id="empty"),
]

INVALID_QUERY_PARAMS = [
    pytest.param({"limit": "abc"}, {"limit": LIMIT_MESSAGE}, id="limit not a number"),
    pytest.param({"limit": "0"}, {"limit": LIMIT_MESSAGE}, id="limit below one"),
    pytest.param({"limit": "101"}, {"limit": LIMIT_MESSAGE}, id="limit above the max"),
    pytest.param({"offset": "abc"}, {"offset": OFFSET_MESSAGE}, id="offset not a number"),
    pytest.param({"offset": "-1"}, {"offset": OFFSET_MESSAGE}, id="offset below zero"),
    pytest.param(
        {"limit": "abc", "offset": "-1"},
        {"limit": LIMIT_MESSAGE, "offset": OFFSET_MESSAGE},
        id="both invalid",
    ),
]


def test_validation_error_defaults() -> None:
    error = ValidationError(errors={"name": "Name is required"})

    assert isinstance(error, AppError)
    assert error.status_code == 400
    assert error.code == "validation_error"
    assert error.message == "Validation failed"
    assert error.errors == {"name": "Name is required"}


def test_not_found_error_defaults() -> None:
    error = NotFoundError()

    assert isinstance(error, AppError)
    assert error.status_code == 404
    assert error.code == "not_found"
    assert error.message == "Dataset not found"
    assert error.errors is None


def test_curation_error_defaults() -> None:
    error = CurationError()

    assert isinstance(error, AppError)
    assert error.status_code == 500
    assert error.code == "curation_failed"
    assert error.message == "Could not curate dataset"
    assert error.errors is None


def test_message_can_be_passed_and_read() -> None:
    error = NotFoundError("Dataset not found")

    assert error.message == "Dataset not found"
    assert str(error) == "Dataset not found"


@pytest.mark.parametrize(("payload", "errors"), INVALID_BODIES)
async def test_invalid_body_fields_give_the_field_messages(
    error_client: httpx.AsyncClient, payload: dict[str, object], errors: dict[str, str]
) -> None:
    response = await error_client.post("/v1/datasets", json=payload)

    assert response.status_code == 400
    assert response.json() == {
        "code": "validation_error",
        "message": "Validation failed",
        "errors": errors,
    }


async def test_every_invalid_field_is_answered_together(error_client: httpx.AsyncClient) -> None:
    payload = {"name": "   ", "owner": 123, "description": "a" * 1001}

    response = await error_client.post("/v1/datasets", json=payload)

    assert response.status_code == 400
    assert response.json() == {
        "code": "validation_error",
        "message": "Validation failed",
        "errors": {
            "name": "Name is required",
            "owner": "Owner is invalid",
            "description": "Description must be at most 1000 characters",
        },
    }


@pytest.mark.parametrize("content", BROKEN_BODIES)
async def test_broken_body_gives_no_field_errors(
    error_client: httpx.AsyncClient, content: str
) -> None:
    response = await error_client.post(
        "/v1/datasets", content=content, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 400
    assert response.json() == {
        "code": "validation_error",
        "message": "Request body must be a valid JSON object",
    }


async def test_request_without_a_body_is_rejected(error_client: httpx.AsyncClient) -> None:
    response = await error_client.post("/v1/datasets")

    assert response.status_code == 400
    assert response.json() == {
        "code": "validation_error",
        "message": "Request body must be a valid JSON object",
    }


@pytest.mark.parametrize(("params", "errors"), INVALID_QUERY_PARAMS)
async def test_invalid_query_params_give_the_param_messages(
    error_client: httpx.AsyncClient, params: dict[str, str], errors: dict[str, str]
) -> None:
    response = await error_client.get("/v1/datasets", params=params)

    assert response.status_code == 400
    assert response.json() == {
        "code": "validation_error",
        "message": "Validation failed",
        "errors": errors,
    }


async def test_limit_message_uses_the_settings_max_page_size() -> None:
    settings = Settings(_env_file=None, default_page_size=7, max_page_size=7)
    transport = httpx.ASGITransport(app=make_app(settings))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/datasets", params={"limit": "8"})

    assert response.status_code == 400
    assert response.json()["errors"] == {"limit": "Limit must be a whole number between 1 and 7"}


async def test_unknown_dataset_id_is_answered_with_not_found(
    error_client: httpx.AsyncClient,
) -> None:
    response = await error_client.get("/v1/missing-id")

    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Dataset not found"}


async def test_curation_failure_is_answered_with_curation_failed(
    error_client: httpx.AsyncClient,
) -> None:
    response = await error_client.get("/v1/curation-failed")

    assert response.status_code == 500
    assert response.json() == {"code": "curation_failed", "message": "Could not curate dataset"}


async def test_validation_error_keeps_its_field_errors(error_client: httpx.AsyncClient) -> None:
    response = await error_client.get("/v1/invalid")

    assert response.status_code == 400
    assert response.json() == {
        "code": "validation_error",
        "message": "Validation failed",
        "errors": {"limit": LIMIT_MESSAGE},
    }


async def test_unknown_route_is_answered_with_not_found(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/no-such-route")

    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Resource not found"}


async def test_wrong_method_is_answered_with_method_not_allowed(
    error_client: httpx.AsyncClient,
) -> None:
    response = await error_client.post("/v1/missing-id")

    assert response.status_code == 405
    assert response.json() == {"code": "method_not_allowed", "message": "Method not allowed"}
    assert "GET" in response.headers["Allow"]


async def test_unexpected_error_is_answered_with_the_generic_500(
    lenient_client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        response = await lenient_client.get("/v1/unexpected")

    assert response.status_code == 500
    assert response.json() == {"code": "internal_error", "message": "Internal server error"}
    assert "boom" not in response.text

    logged_errors = [record for record in caplog.records if record.levelname == "ERROR"]
    assert len(logged_errors) == 1
    assert logged_errors[0].exc_info is not None
    assert "RuntimeError: boom" in caplog.text
