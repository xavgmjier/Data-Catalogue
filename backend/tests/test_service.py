"""Tests for the dataset service."""

import asyncio

import pytest

from app.core.errors import CurationError, NotFoundError
from app.main import create_app
from app.models.dataset import DatasetCreate
from app.services.curation import curate
from app.services.dataset_service import create_dataset, delete_dataset, list_datasets
from app.store.memory_store import MemoryStore
from app.store.seed import build_seed_records

TIMEOUT = 5.0


def make_store() -> MemoryStore:
    """A store with the three seed records."""
    return MemoryStore(build_seed_records())


def make_payload() -> DatasetCreate:
    """A valid create payload."""
    return DatasetCreate(
        name="Trade Confirmations",
        owner="Risk Desk",
        description=(
            "Daily export of confirmed trades including instrument type, counterparty, "
            "notional value, and settlement date."
        ),
    )


async def failing_curator(name: str, description: str) -> tuple[list[str], str]:
    """A curator that always raises."""
    raise RuntimeError("model unavailable")


async def slow_curator(name: str, description: str) -> tuple[list[str], str]:
    """A curator that sleeps far past any timeout used here."""
    await asyncio.sleep(10)
    return [], "Never reached."


async def fixed_curator(name: str, description: str) -> tuple[list[str], str]:
    """A curator with a fixed result."""
    return ["custom", "tags"], "Custom summary."


async def test_create_dataset_returns_the_stored_record() -> None:
    store = make_store()

    dataset = await create_dataset(make_payload(), store, curate, TIMEOUT)

    assert dataset.id == "4"
    assert dataset.name == "Trade Confirmations"
    assert dataset.owner == "Risk Desk"
    assert dataset.tags == ["trading", "finance", "settlements", "daily"]
    assert dataset.summary == (
        "Daily export of confirmed trades including instrument type, counterparty, "
        "notional value, and settlement date."
    )
    records, total = list_datasets(store, q=None, tag=None, limit=50, offset=0)
    assert total == 4
    assert records[0].id == "4"


async def test_create_dataset_stores_the_curator_result() -> None:
    dataset = await create_dataset(make_payload(), make_store(), fixed_curator, TIMEOUT)

    assert dataset.tags == ["custom", "tags"]
    assert dataset.summary == "Custom summary."


async def test_create_dataset_passes_name_and_description_to_the_curator() -> None:
    seen: list[tuple[str, str]] = []

    async def recording_curator(name: str, description: str) -> tuple[list[str], str]:
        seen.append((name, description))
        return [], "Recorded."

    await create_dataset(make_payload(), make_store(), recording_curator, TIMEOUT)

    assert seen == [
        (
            "Trade Confirmations",
            "Daily export of confirmed trades including instrument type, counterparty, "
            "notional value, and settlement date.",
        )
    ]


async def test_a_failing_curator_raises_curation_error_and_stores_nothing() -> None:
    store = make_store()

    with pytest.raises(CurationError):
        await create_dataset(make_payload(), store, failing_curator, TIMEOUT)

    assert list_datasets(store, q=None, tag=None, limit=50, offset=0)[1] == 3


async def test_a_slow_curator_times_out_and_stores_nothing() -> None:
    store = make_store()

    with pytest.raises(CurationError):
        await create_dataset(make_payload(), store, slow_curator, timeout=0.01)

    assert list_datasets(store, q=None, tag=None, limit=50, offset=0)[1] == 3


async def test_a_failing_curator_is_kept_as_the_cause() -> None:
    with pytest.raises(CurationError) as exc_info:
        await create_dataset(make_payload(), make_store(), failing_curator, TIMEOUT)

    assert isinstance(exc_info.value.__cause__, RuntimeError)


async def test_a_timeout_is_kept_as_the_cause() -> None:
    with pytest.raises(CurationError) as exc_info:
        await create_dataset(make_payload(), make_store(), slow_curator, timeout=0.01)

    assert isinstance(exc_info.value.__cause__, TimeoutError)


def test_list_datasets_filters_by_text() -> None:
    records, total = list_datasets(make_store(), q="customer", tag=None, limit=50, offset=0)

    assert total == 1
    assert [record.id for record in records] == ["1"]


def test_list_datasets_filters_by_tag_case_insensitively() -> None:
    records, total = list_datasets(make_store(), q=None, tag="pii", limit=50, offset=0)

    assert total == 2
    assert [record.id for record in records] == ["1", "3"]


def test_list_datasets_pages_the_newest_first_records() -> None:
    store = make_store()

    first_page, total = list_datasets(store, q=None, tag=None, limit=2, offset=0)
    second_page, _ = list_datasets(store, q=None, tag=None, limit=2, offset=2)

    assert total == 3
    assert [record.id for record in first_page] == ["1", "2"]
    assert [record.id for record in second_page] == ["3"]


def test_delete_dataset_returns_the_removed_record() -> None:
    store = make_store()

    removed = delete_dataset(store, "1")

    assert (removed.id, removed.name) == ("1", "Customer Transactions")
    assert list_datasets(store, q=None, tag=None, limit=50, offset=0)[1] == 2


def test_delete_dataset_raises_for_an_unknown_id() -> None:
    with pytest.raises(NotFoundError) as exc_info:
        delete_dataset(make_store(), "999")

    assert exc_info.value.message == "Dataset not found"


def test_create_app_defaults_the_curator_to_the_real_one() -> None:
    app = create_app()

    assert app.state.curator is curate


def test_create_app_accepts_a_fake_curator() -> None:
    app = create_app(curator=fixed_curator)

    assert app.state.curator is fixed_curator
