"""Tests for the in-memory store and the seed records."""

from datetime import UTC, datetime

import pytest

from app.main import create_app
from app.models.dataset import Dataset
from app.store.memory_store import MemoryStore
from app.store.seed import build_seed_records

EXPECTED_SEEDS = [
    {
        "id": "1",
        "name": "Customer Transactions",
        "owner": "Finance Team",
        "description": (
            "Contains daily transaction records including transaction ID, customer ID, "
            "amount, currency, and timestamp."
        ),
        "tags": ["finance", "transactions", "PII", "daily"],
        "summary": (
            "A daily feed of customer transaction records covering amounts, currencies, "
            "and timestamps."
        ),
    },
    {
        "id": "2",
        "name": "Product Inventory",
        "owner": "Operations Team",
        "description": (
            "Snapshot of warehouse stock levels by SKU, including product name, quantity "
            "on hand, and reorder threshold."
        ),
        "tags": ["inventory", "operations", "warehouse"],
        "summary": (
            "A warehouse snapshot tracking stock levels and reorder thresholds per product SKU."
        ),
    },
    {
        "id": "3",
        "name": "Employee Directory",
        "owner": "HR Team",
        "description": (
            "List of current employees with name, department, role, and office location. "
            "Updated weekly."
        ),
        "tags": ["HR", "PII", "employees", "weekly"],
        "summary": (
            "A weekly-refreshed directory of employees including role, department, and location."
        ),
    },
]


@pytest.fixture
def store() -> MemoryStore:
    """A store loaded with the three seed records."""
    return MemoryStore(build_seed_records())


def add_record(store: MemoryStore, name: str = "New dataset") -> Dataset:
    """Add a record with placeholder curation fields."""
    return store.add(
        name=name, owner="Owner", description="A description.", tags=["tag"], summary="A summary."
    )


def make_record(record_id: str, created_at: datetime) -> Dataset:
    """A synthetic record for tests that control the timestamps."""
    return Dataset(
        id=record_id,
        name=f"Dataset {record_id}",
        owner="Owner",
        description="A description.",
        tags=["tag"],
        summary="A summary.",
        created_at=created_at,
    )


def test_seeds_are_loaded_exactly_as_in_the_brief(store: MemoryStore) -> None:
    records = {record.id: record for record in store.list_page(limit=10)[0]}

    assert set(records) == {expected["id"] for expected in EXPECTED_SEEDS}
    for expected in EXPECTED_SEEDS:
        assert records[expected["id"]].model_dump(exclude={"created_at"}) == expected


def test_equal_timestamps_are_ordered_by_insertion_sequence() -> None:
    same_time = datetime(2026, 12, 11, 12, 0, 0, tzinfo=UTC)
    store = MemoryStore([make_record("1", same_time), make_record("2", same_time)])

    records, _ = store.list_page(limit=10)

    assert [record.id for record in records] == ["2", "1"]


def test_ids_are_sequential_and_never_reused(store: MemoryStore) -> None:
    assert add_record(store).id == "4"
    assert add_record(store).id == "5"

    store.delete("4")

    assert add_record(store).id == "6"


def test_reads_and_writes_return_copies(store: MemoryStore) -> None:
    listed = store.list_page(limit=10)[0]
    listed[0].name = "Mutated"
    listed[0].tags.append("mutated")

    fresh = store.list_page(limit=10)[0]
    assert fresh[0].name == "Customer Transactions"
    assert fresh[0].tags == ["finance", "transactions", "PII", "daily"]

    added = add_record(store, name="Trade Confirmations")
    added.name = "Mutated"

    records, _ = store.list_page(limit=10)
    assert records[0].name == "Trade Confirmations"


def test_each_app_gets_its_own_seeded_store() -> None:
    first = create_app()
    second = create_app()

    assert first.state.store is not second.state.store
    assert [record.id for record in first.state.store.list_page(limit=10)[0]] == ["1", "2", "3"]
    assert [record.id for record in second.state.store.list_page(limit=10)[0]] == ["1", "2", "3"]
