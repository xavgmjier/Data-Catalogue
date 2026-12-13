"""Tests for the v1 dataset routes."""

import logging
from datetime import datetime

import httpx
import pytest
from fastapi import FastAPI
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import Settings
from app.main import create_app
from app.models.dataset import Dataset
from app.store.memory_store import MemoryStore

TEST_PAYLOAD = {
    "name": "Trade Confirmations",
    "owner": "Middle Office",
    "description": (
        "Daily export of confirmed trades including instrument type, counterparty, "
        "notional value, and settlement date."
    ),
}

MISSING = object()

BROKEN_BODIES = [
    pytest.param('{"name": "x"', id="malformed json"),
    pytest.param("[1, 2]", id="json array"),
    pytest.param('"hello"', id="json string"),
    pytest.param("null", id="json null"),
    pytest.param("", id="empty body"),
]


def client_for(app: FastAPI) -> httpx.AsyncClient:
    """A client for a custom app; it reports the 500 body instead of re-raising the exception.

    Starlette re-raises an unhandled exception after the catch-all handler answered,
    and ``raise_app_exceptions=False`` is the transport httpx documents for this case.
    """
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


def build_payload(changes: dict[str, object]) -> dict[str, object]:
    """The test payload with ``changes`` applied; ``MISSING`` removes a key."""
    payload: dict[str, object] = dict(TEST_PAYLOAD)
    for key, value in changes.items():
        if value is MISSING:
            payload.pop(key, None)
        else:
            payload[key] = value
    return payload


class ExplodingStore(MemoryStore):
    """A store whose add always fails."""

    def add(self, *args: object, **kwargs: object) -> Dataset:
        raise RuntimeError("store exploded")


async def test_list_returns_the_three_seeds_in_order(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/datasets")

    assert response.status_code == 200
    body = response.json()
    assert [record["id"] for record in body["data"]] == ["1", "2", "3"]
    assert body["meta"] == {"pagination": {"total": 3, "limit": 50, "offset": 0}}
    assert set(body["data"][0]) == {
        "id",
        "name",
        "owner",
        "description",
        "tags",
        "summary",
        "created_at",
    }


async def test_create_returns_201_with_the_curated_record(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/datasets", json=TEST_PAYLOAD)

    assert response.status_code == 201
    record = response.json()["data"]
    assert record["id"] == "4"
    assert record["name"] == "Trade Confirmations"
    assert record["owner"] == "Middle Office"
    assert record["tags"] == ["trading", "finance", "settlements", "daily"]
    assert record["summary"] == (
        "A daily export of confirmed trades covering instrument type, counterparty, "
        "notional value and settlement date."
    )
    # created_at is an ISO 8601 UTC string ending in "Z" (moved from the model tests).
    assert record["created_at"].endswith("Z")
    assert datetime.fromisoformat(record["created_at"]).tzinfo is not None

    listing = await client.get("/v1/datasets")
    assert [record["id"] for record in listing.json()["data"]] == ["4", "1", "2", "3"]


async def test_delete_returns_the_id_and_name_and_removes_the_record(
    client: httpx.AsyncClient,
) -> None:
    response = await client.delete("/v1/datasets/1")

    assert response.status_code == 200
    assert response.json() == {"data": {"id": "1", "name": "Customer Transactions"}}

    listing = await client.get("/v1/datasets")
    assert [record["id"] for record in listing.json()["data"]] == ["2", "3"]


async def test_delete_unknown_id_gives_404(client: httpx.AsyncClient) -> None:
    response = await client.delete("/v1/datasets/999")

    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Dataset not found"}


@pytest.mark.parametrize(
    ("changes", "field", "message"),
    [
        pytest.param({"name": MISSING}, "name", "Name is required", id="missing name"),
        pytest.param({"name": ""}, "name", "Name is required", id="empty name"),
        pytest.param({"name": "   "}, "name", "Name is required", id="whitespace name"),
        pytest.param({"name": 42}, "name", "Name is invalid", id="wrong type name"),
        pytest.param(
            {"name": "x" * 101}, "name", "Name must be at most 100 characters", id="too long name"
        ),
        pytest.param({"owner": MISSING}, "owner", "Owner is required", id="missing owner"),
        pytest.param(
            {"description": MISSING},
            "description",
            "Description is required",
            id="missing description",
        ),
    ],
)
async def test_invalid_create_body_returns_400_with_the_field_message(
    client: httpx.AsyncClient, changes: dict[str, object], field: str, message: str
) -> None:
    response = await client.post("/v1/datasets", json=build_payload(changes))

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["message"] == "Validation failed"
    assert body["errors"] == {field: message}


async def test_invalid_create_body_reports_every_invalid_field(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/datasets", json={"name": "", "owner": "", "description": "Valid."}
    )

    assert response.status_code == 400
    assert response.json()["errors"] == {
        "name": "Name is required",
        "owner": "Owner is required",
    }


@pytest.mark.parametrize(
    ("method", "path", "status", "expected_body"),
    [
        pytest.param(
            "GET",
            "/v1/nothing-here",
            404,
            {"code": "not_found", "message": "Resource not found"},
            id="unknown route",
        ),
        pytest.param(
            "PUT",
            "/v1/datasets",
            405,
            {"code": "method_not_allowed", "message": "Method not allowed"},
            id="wrong method",
        ),
    ],
)
async def test_unknown_route_and_wrong_method_give_the_standard_errors(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    status: int,
    expected_body: dict[str, str],
) -> None:
    response = await client.request(method, path)

    assert response.status_code == status
    assert response.json() == expected_body


@pytest.mark.parametrize("content", BROKEN_BODIES)
async def test_broken_body_gives_400(client: httpx.AsyncClient, content: str) -> None:
    response = await client.post(
        "/v1/datasets", content=content, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 400
    body = response.json()
    assert body == {
        "code": "validation_error",
        "message": "Request body must be a valid JSON object",
    }
    assert "errors" not in body


async def test_client_supplied_fields_are_ignored(client: httpx.AsyncClient) -> None:
    payload = TEST_PAYLOAD | {
        "id": "999",
        "tags": ["spoofed"],
        "summary": "Spoofed summary.",
        "created_at": "2000-01-01T00:00:00Z",
    }

    response = await client.post("/v1/datasets", json=payload)

    record = response.json()["data"]
    assert record["id"] == "4"
    assert record["tags"] == ["trading", "finance", "settlements", "daily"]
    assert record["summary"] != "Spoofed summary."
    assert record["created_at"] != "2000-01-01T00:00:00Z"


async def test_a_failing_curator_answers_the_curation_failed_500() -> None:
    async def failing_curator(name: str, description: str) -> tuple[list[str], str]:
        raise RuntimeError("model unavailable")

    app = create_app(Settings(_env_file=None), curator=failing_curator)

    async with client_for(app) as client:
        response = await client.post("/v1/datasets", json=TEST_PAYLOAD)

    assert response.status_code == 500
    assert response.json() == {"code": "curation_failed", "message": "Could not curate dataset"}


async def test_a_failing_store_answers_the_generic_500() -> None:
    app = create_app(Settings(_env_file=None))
    app.state.store = ExplodingStore()

    async with client_for(app) as client:
        response = await client.post("/v1/datasets", json=TEST_PAYLOAD)

    assert response.status_code == 500
    assert response.json() == {"code": "internal_error", "message": "Internal server error"}
    assert "store exploded" not in response.text


async def test_limit_and_offset_page_the_records(client: httpx.AsyncClient) -> None:
    first = await client.get("/v1/datasets", params={"limit": 2, "offset": 0})
    second = await client.get("/v1/datasets", params={"limit": 2, "offset": 2})
    beyond = await client.get("/v1/datasets", params={"limit": 2, "offset": 10})

    assert [record["id"] for record in first.json()["data"]] == ["1", "2"]
    assert first.json()["meta"]["pagination"]["total"] == 3
    assert [record["id"] for record in second.json()["data"]] == ["3"]
    # An offset beyond the end returns an empty page (moved from the store tests).
    assert beyond.json()["data"] == []
    assert beyond.json()["meta"]["pagination"]["total"] == 3


@pytest.mark.parametrize(
    ("settings_overrides", "params", "field", "message"),
    [
        pytest.param(
            {"default_page_size": 50, "max_page_size": 100},
            {"limit": 0},
            "limit",
            "Limit must be a whole number between 1 and 100",
            id="limit zero",
        ),
        pytest.param(
            {"default_page_size": 50, "max_page_size": 100},
            {"limit": 101},
            "limit",
            "Limit must be a whole number between 1 and 100",
            id="limit too big",
        ),
        pytest.param(
            {"default_page_size": 50, "max_page_size": 100},
            {"limit": "abc"},
            "limit",
            "Limit must be a whole number between 1 and 100",
            id="limit not a number",
        ),
        pytest.param(
            {"default_page_size": 7, "max_page_size": 7},
            {"limit": "8"},
            "limit",
            "Limit must be a whole number between 1 and 7",
            id="limit above the configured max",
        ),
        pytest.param(
            {"default_page_size": 50, "max_page_size": 100},
            {"offset": -1},
            "offset",
            "Offset must be a whole number of 0 or more",
            id="offset negative",
        ),
    ],
)
async def test_invalid_paging_values_give_400(
    settings_overrides: dict[str, int],
    params: dict[str, object],
    field: str,
    message: str,
) -> None:
    app = create_app(Settings(_env_file=None, **settings_overrides))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/v1/datasets", params=params)

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"] == {field: message}


async def test_tag_filter_is_exact_case_insensitive_and_optional(
    client: httpx.AsyncClient,
) -> None:
    by_tag = await client.get("/v1/datasets", params={"tag": "pii"})
    exact = await client.get("/v1/datasets", params={"tag": "daily"})
    partial = await client.get("/v1/datasets", params={"tag": "dail"})
    no_tag = await client.get("/v1/datasets")
    empty_tag = await client.get("/v1/datasets", params={"tag": ""})
    missing = await client.get("/v1/datasets", params={"tag": "missing"})

    # The tag matches one tag exactly, ignoring case; partial words match nothing.
    assert [record["id"] for record in by_tag.json()["data"]] == ["1", "3"]
    assert by_tag.json()["meta"]["pagination"]["total"] == 2
    assert [record["id"] for record in exact.json()["data"]] == ["1"]
    assert exact.json()["meta"]["pagination"]["total"] == 1
    assert partial.json()["data"] == []

    # An absent or empty tag means no filter, and a tag with no matches returns
    # an empty page whose total is the filtered count.
    assert [record["id"] for record in no_tag.json()["data"]] == ["1", "2", "3"]
    assert no_tag.json()["meta"]["pagination"]["total"] == 3
    assert empty_tag.json()["meta"]["pagination"]["total"] == 3
    assert missing.json() == {
        "data": [],
        "meta": {"pagination": {"total": 0, "limit": 50, "offset": 0}},
    }


async def test_the_api_docs_routes_answer_404_in_the_standard_shape(
    client: httpx.AsyncClient,
) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        response = await client.get(path)

        assert response.status_code == 404, path
        assert response.json() == {"code": "not_found", "message": "Resource not found"}, path


async def test_a_http_exception_answers_the_generic_500_with_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(Settings(_env_file=None))

    @app.get("/v1/explode-http")
    async def explode_http() -> None:
        raise StarletteHTTPException(status_code=503)

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        with caplog.at_level(logging.WARNING):
            response = await client.get("/v1/explode-http")

    assert response.status_code == 500
    assert response.json() == {"code": "internal_error", "message": "Internal server error"}

    record = next(r for r in caplog.records if r.getMessage() == "unexpected http exception")
    assert record.levelname == "WARNING"
    assert record.status == 503
