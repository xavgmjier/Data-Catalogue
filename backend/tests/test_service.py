"""Tests for the dataset service."""

import asyncio
import logging

import pytest

from app.core.errors import CurationError
from app.models.dataset import DatasetCreate
from app.services.dataset_service import create_dataset, list_datasets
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


@pytest.mark.parametrize(
    ("curator", "seconds", "cause_type"),
    [
        pytest.param(failing_curator, TIMEOUT, RuntimeError, id="failing curator"),
        pytest.param(slow_curator, 0.01, TimeoutError, id="slow curator"),
    ],
)
async def test_a_failing_or_slow_curator_raises_curation_error_and_stores_nothing(
    curator: object, seconds: float, cause_type: type[Exception]
) -> None:
    store = make_store()

    with pytest.raises(CurationError) as exc_info:
        await create_dataset(make_payload(), store, curator, timeout=seconds)

    assert isinstance(exc_info.value.__cause__, cause_type)
    assert list_datasets(store, tag=None, limit=50, offset=0)[1] == 3


async def test_a_failing_curator_logs_the_cause_with_a_traceback(
    caplog: pytest.LogCaptureFixture,
) -> None:
    store = make_store()
    payload = make_payload()

    with caplog.at_level(logging.ERROR):
        with pytest.raises(CurationError):
            await create_dataset(payload, store, failing_curator, TIMEOUT)

    record = next(r for r in caplog.records if r.getMessage() == "curation failed")

    # The record carries the operation, the exception class and the traceback.
    assert record.levelname == "ERROR"
    assert record.operation == "CREATE_DATASET"
    assert record.error_type == "RuntimeError"
    assert isinstance(record.exc_info, tuple)
    formatted = logging.Formatter().formatException(record.exc_info)
    assert "RuntimeError: model unavailable" in formatted

    # The log output never contains the dataset's text.
    output = caplog.text
    assert payload.name not in output
    assert payload.description not in output
    assert "Risk Desk" not in output


async def test_create_dataset_stores_the_curator_result() -> None:
    seen: list[tuple[str, str]] = []

    async def recording_curator(name: str, description: str) -> tuple[list[str], str]:
        """A curator with a fixed result that records what it was called with."""
        seen.append((name, description))
        return ["custom", "tags"], "Custom summary."

    store = make_store()
    dataset = await create_dataset(make_payload(), store, recording_curator, TIMEOUT)

    assert dataset.id == "4"
    assert dataset.name == "Trade Confirmations"
    assert dataset.owner == "Risk Desk"
    assert dataset.tags == ["custom", "tags"]
    assert dataset.summary == "Custom summary."

    records, total = list_datasets(store, tag=None, limit=50, offset=0)
    assert total == 4
    assert records[0] == dataset

    assert seen == [
        (
            "Trade Confirmations",
            "Daily export of confirmed trades including instrument type, counterparty, "
            "notional value, and settlement date.",
        )
    ]
