"""Concurrency tests: many requests in flight against one app.

One event loop serves every request, switching only at ``await``. These tests
check the promises the concurrency rules make: simultaneous writes all land
with distinct ids, a slow curation never blocks a read, a delete of one id
happens exactly once, and deleted ids are never reused.
"""

import asyncio
import time

import httpx
from httpx import ASGITransport

from app.config import Settings
from app.main import create_app

CONCURRENT_CREATES = 50


def create_payload(index: int) -> dict[str, str]:
    """A valid create body with a distinct name per request."""
    return {
        "name": f"Load Test Dataset {index:02d}",
        "owner": "QA",
        "description": f"Load test dataset number {index} for simultaneous creates.",
    }


async def test_simultaneous_creates_all_succeed_with_distinct_ids(
    client: httpx.AsyncClient,
) -> None:
    responses = await asyncio.gather(
        *(
            client.post("/v1/datasets", json=create_payload(index))
            for index in range(CONCURRENT_CREATES)
        )
    )

    assert all(response.status_code == 201 for response in responses)
    ids = [response.json()["data"]["id"] for response in responses]
    assert len(set(ids)) == CONCURRENT_CREATES
    assert set(ids) == {str(index) for index in range(4, 4 + CONCURRENT_CREATES)}

    listing = await client.get("/v1/datasets")
    assert listing.status_code == 200
    assert listing.json()["meta"]["pagination"]["total"] == 3 + CONCURRENT_CREATES


async def test_a_slow_curation_does_not_block_a_simultaneous_read() -> None:
    async def slow_curator(name: str, description: str) -> tuple[list[str], str]:
        await asyncio.sleep(0.3)
        return ["load test"], "Curated slowly."

    app = create_app(Settings(_env_file=None), curator=slow_curator)
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        created = asyncio.create_task(client.post("/v1/datasets", json=create_payload(0)))
        await asyncio.sleep(0.05)  # the create is now parked inside its curation

        started = time.perf_counter()
        listing = await client.get("/v1/datasets")
        read_seconds = time.perf_counter() - started

        assert listing.status_code == 200
        assert listing.json()["meta"]["pagination"]["total"] == 3  # nothing stored yet
        assert read_seconds < 0.25
        assert not created.done()  # the read finished before the create

        response = await created
        assert response.status_code == 201
        assert response.json()["data"]["id"] == "4"


async def test_two_simultaneous_deletes_of_the_same_id_happen_once(
    client: httpx.AsyncClient,
) -> None:
    responses = await asyncio.gather(
        client.delete("/v1/datasets/1"),
        client.delete("/v1/datasets/1"),
    )

    assert sorted(response.status_code for response in responses) == [200, 404]
    for response in responses:
        body = response.json()
        if response.status_code == 200:
            assert body["data"]["id"] == "1"
        else:
            assert body["code"] == "not_found"

    listing = await client.get("/v1/datasets")
    assert listing.json()["meta"]["pagination"]["total"] == 2


async def test_a_deleted_id_is_never_reused(client: httpx.AsyncClient) -> None:
    await client.delete("/v1/datasets/3")

    first = await client.post("/v1/datasets", json=create_payload(1))
    assert first.status_code == 201
    assert first.json()["data"]["id"] == "4"  # not the deleted "3"

    await client.delete("/v1/datasets/4")

    second = await client.post("/v1/datasets", json=create_payload(2))
    assert second.status_code == 201
    assert second.json()["data"]["id"] == "5"  # and not the deleted "4"
