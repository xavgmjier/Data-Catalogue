"""Tests for the v1 dataset routes."""

import httpx
import pytest
from fastapi import FastAPI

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


def client_for(app: FastAPI) -> httpx.AsyncClient:
    """A client for a custom app; it reports a 500 body instead of re-raising the exception.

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
    assert [record["id"] for record in response.json()["data"]] == ["1", "2", "3"]


async def test_create_returns_201_with_the_curated_record(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/datasets", json=TEST_PAYLOAD)

    assert response.status_code == 201
    record = response.json()["data"]
    assert record["id"] == "4"
    assert record["name"] == "Trade Confirmations"
    assert record["owner"] == "Middle Office"
    assert record["tags"] == ["trading", "finance", "settlements", "daily"]
    assert record["summary"] == (
        "Daily export of confirmed trades including instrument type, counterparty, "
        "notional value, and settlement date."
    )
    assert record["created_at"].endswith("Z")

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


@pytest.mark.parametrize(
    ("changes", "field", "message"),
    [
        pytest.param({"name": MISSING}, "name", "Name is required", id="missing name"),
        pytest.param({"name": None}, "name", "Name is required", id="null name"),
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
        pytest.param(
            {"description": "y" * 1001},
            "description",
            "Description must be at most 1000 characters",
            id="too long description",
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


async def test_list_response_shape(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/datasets", params={"limit": 2})

    body = response.json()
    assert set(body) == {"data", "meta"}
    assert body["meta"] == {"pagination": {"total": 3, "limit": 2, "offset": 0}}
    assert set(body["data"][0]) == {
        "id",
        "name",
        "owner",
        "description",
        "tags",
        "summary",
        "created_at",
    }


async def test_unknown_route_gives_the_standard_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/nothing-here")

    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Resource not found"}


async def test_wrong_method_gives_the_standard_405(client: httpx.AsyncClient) -> None:
    response = await client.put("/v1/datasets")

    assert response.status_code == 405
    assert response.json() == {"code": "method_not_allowed", "message": "Method not allowed"}


async def test_delete_unknown_id_gives_404(client: httpx.AsyncClient) -> None:
    response = await client.delete("/v1/datasets/999")

    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Dataset not found"}


async def test_malformed_json_body_gives_400(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/datasets", content="{not json", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 400
    assert response.json() == {
        "code": "validation_error",
        "message": "Request body must be a valid JSON object",
    }


async def test_empty_body_gives_400(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/datasets")

    assert response.status_code == 400
    assert response.json() == {
        "code": "validation_error",
        "message": "Request body must be a valid JSON object",
    }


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

    assert [record["id"] for record in first.json()["data"]] == ["1", "2"]
    assert first.json()["meta"]["pagination"]["total"] == 3
    assert [record["id"] for record in second.json()["data"]] == ["3"]


@pytest.mark.parametrize(
    ("params", "field", "message"),
    [
        pytest.param(
            {"limit": 0}, "limit", "Limit must be a whole number between 1 and 100", id="limit zero"
        ),
        pytest.param(
            {"limit": 101},
            "limit",
            "Limit must be a whole number between 1 and 100",
            id="limit too big",
        ),
        pytest.param(
            {"limit": -1},
            "limit",
            "Limit must be a whole number between 1 and 100",
            id="limit negative",
        ),
        pytest.param(
            {"limit": "abc"},
            "limit",
            "Limit must be a whole number between 1 and 100",
            id="limit not a number",
        ),
        pytest.param(
            {"offset": -1},
            "offset",
            "Offset must be a whole number of 0 or more",
            id="offset negative",
        ),
        pytest.param(
            {"offset": "abc"},
            "offset",
            "Offset must be a whole number of 0 or more",
            id="offset not a number",
        ),
    ],
)
async def test_invalid_paging_values_give_400(
    client: httpx.AsyncClient, params: dict[str, object], field: str, message: str
) -> None:
    response = await client.get("/v1/datasets", params=params)

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"] == {field: message}


async def test_q_searches_name_owner_and_description_case_insensitively(
    client: httpx.AsyncClient,
) -> None:
    by_name = await client.get("/v1/datasets", params={"q": "CUSTOMER"})
    by_owner = await client.get("/v1/datasets", params={"q": "team"})
    by_description = await client.get("/v1/datasets", params={"q": "warehouse"})

    assert [record["id"] for record in by_name.json()["data"]] == ["1"]
    assert [record["id"] for record in by_owner.json()["data"]] == ["1", "2", "3"]
    assert [record["id"] for record in by_description.json()["data"]] == ["2"]


async def test_q_does_not_search_tags(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/datasets", params={"q": "PII"})

    assert response.json()["data"] == []
    assert response.json()["meta"]["pagination"]["total"] == 0


async def test_tag_matches_exactly_and_case_insensitively(client: httpx.AsyncClient) -> None:
    by_tag = await client.get("/v1/datasets", params={"tag": "pii"})
    exact = await client.get("/v1/datasets", params={"tag": "daily"})
    partial = await client.get("/v1/datasets", params={"tag": "dail"})

    assert [record["id"] for record in by_tag.json()["data"]] == ["1", "3"]
    assert [record["id"] for record in exact.json()["data"]] == ["1"]
    assert partial.json()["data"] == []


async def test_q_and_tag_combine(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/datasets", params={"q": "customer", "tag": "daily"})
    both = await client.get("/v1/datasets", params={"q": "customer", "tag": "warehouse"})

    assert [record["id"] for record in response.json()["data"]] == ["1"]
    assert both.json()["data"] == []


async def test_empty_filters_mean_no_filter(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/datasets", params={"q": "   ", "tag": ""})

    assert response.json()["meta"]["pagination"]["total"] == 3


async def test_a_query_with_no_matches_returns_an_empty_list(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/datasets", params={"q": "nothing-matches-this"})

    assert response.status_code == 200
    assert response.json() == {
        "data": [],
        "meta": {"pagination": {"total": 0, "limit": 50, "offset": 0}},
    }
