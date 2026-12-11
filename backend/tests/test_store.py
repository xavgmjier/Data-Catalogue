"""Tests for the in-memory store and the seed records."""

from datetime import UTC, datetime, timedelta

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
    records = {record.id: record for record in store.list(limit=10)[0]}

    assert set(records) == {expected["id"] for expected in EXPECTED_SEEDS}
    for expected in EXPECTED_SEEDS:
        assert records[expected["id"]].model_dump(exclude={"created_at"}) == expected


def test_seed_created_at_values_step_back_one_second_each() -> None:
    now = datetime(2026, 12, 11, 12, 0, 0, tzinfo=UTC)

    records = {record.id: record for record in build_seed_records(now)}

    assert records["1"].created_at == now - timedelta(seconds=1)
    assert records["2"].created_at == now - timedelta(seconds=2)
    assert records["3"].created_at == now - timedelta(seconds=3)


def test_seed_sequence_numbers_agree_with_newest_first_order() -> None:
    # With every seed stamped the same, the newest-first order must still be 1, 2, 3.
    same_time = datetime(2026, 12, 11, 12, 0, 0, tzinfo=UTC)
    flattened = [
        record.model_copy(update={"created_at": same_time})
        for record in build_seed_records(same_time)
    ]
    store = MemoryStore(flattened)

    listed, _ = store.list(limit=10)

    assert [record.id for record in listed] == ["1", "2", "3"]


def test_add_sets_created_at_to_the_current_utc_time() -> None:
    store = MemoryStore()

    before = datetime.now(UTC)
    record = add_record(store)
    after = datetime.now(UTC)

    assert before <= record.created_at <= after
    assert record.created_at.tzinfo is UTC


def test_add_returns_the_new_record(store: MemoryStore) -> None:
    record = store.add(
        name="Trade Confirmations",
        owner="Middle Office",
        description="Daily export of confirmed trades.",
        tags=["trading", "finance"],
        summary="A summary.",
    )

    assert record.id == "4"
    assert record.name == "Trade Confirmations"
    assert record.owner == "Middle Office"
    assert record.description == "Daily export of confirmed trades."
    assert record.tags == ["trading", "finance"]
    assert record.summary == "A summary."


def test_a_new_record_is_newer_than_every_seed(store: MemoryStore) -> None:
    newest_seed = max(record.created_at for record in store.list(limit=10)[0])

    assert add_record(store).created_at > newest_seed


def test_list_sorts_newest_first(store: MemoryStore) -> None:
    added = add_record(store, name="Trade Confirmations")

    records, total = store.list(limit=10)

    assert [record.id for record in records] == [added.id, "1", "2", "3"]
    assert total == 4


def test_equal_timestamps_are_ordered_by_insertion_sequence() -> None:
    same_time = datetime(2026, 12, 11, 12, 0, 0, tzinfo=UTC)
    store = MemoryStore([make_record("1", same_time), make_record("2", same_time)])

    records, _ = store.list(limit=10)

    assert [record.id for record in records] == ["2", "1"]


@pytest.mark.parametrize(
    ("q", "expected_ids"),
    [
        ("transactions", ["1"]),
        ("FINANCE TEAM", ["1"]),
        ("warehouse stock", ["2"]),
        ("Employee", ["3"]),
        ("nothing matches this", []),
    ],
)
def test_q_matches_name_owner_or_description(
    store: MemoryStore, q: str, expected_ids: list[str]
) -> None:
    records, total = store.list(q=q, limit=10)

    assert [record.id for record in records] == expected_ids
    assert total == len(expected_ids)


def test_q_is_trimmed_and_an_empty_q_means_no_filter(store: MemoryStore) -> None:
    assert store.list(q="  transactions  ", limit=10)[1] == 1
    assert store.list(q="   ", limit=10)[1] == 3


def test_q_does_not_search_tags_or_summary(store: MemoryStore) -> None:
    # "PII" is only a tag, and "weekly-refreshed" only appears in a summary.
    assert store.list(q="PII", limit=10)[1] == 0
    assert store.list(q="weekly-refreshed", limit=10)[1] == 0


@pytest.mark.parametrize(
    ("tag", "expected_ids"),
    [
        ("pii", ["1", "3"]),
        ("PII", ["1", "3"]),
        ("warehouse", ["2"]),
        ("  warehouse  ", ["2"]),
        ("pi", []),
        ("missing", []),
        ("   ", ["1", "2", "3"]),
    ],
)
def test_tag_matches_one_tag_exactly_and_case_insensitively(
    store: MemoryStore, tag: str, expected_ids: list[str]
) -> None:
    records, total = store.list(tag=tag, limit=10)

    assert [record.id for record in records] == expected_ids
    assert total == len(expected_ids)


def test_q_and_tag_combine_with_and(store: MemoryStore) -> None:
    # The "PII" tag is on records 1 and 3; the text "transactions" only on 1.
    records, total = store.list(q="transactions", tag="pii", limit=10)

    assert [record.id for record in records] == ["1"]
    assert total == 1


def test_limit_and_offset_page_after_counting_the_total(store: MemoryStore) -> None:
    first_page, total = store.list(limit=2, offset=0)
    second_page, _ = store.list(limit=2, offset=2)

    assert [record.id for record in first_page] == ["1", "2"]
    assert [record.id for record in second_page] == ["3"]
    assert total == 3


def test_offset_beyond_the_end_returns_an_empty_page(store: MemoryStore) -> None:
    records, total = store.list(limit=10, offset=10)

    assert records == []
    assert total == 3


def test_ids_are_sequential_and_never_reused(store: MemoryStore) -> None:
    assert add_record(store).id == "4"
    assert add_record(store).id == "5"

    store.delete("4")

    assert add_record(store).id == "6"


def test_an_empty_store_starts_ids_at_one() -> None:
    assert add_record(MemoryStore()).id == "1"


def test_list_returns_copies_of_the_stored_records(store: MemoryStore) -> None:
    listed = store.list(limit=10)[0]

    listed[0].name = "Mutated"
    listed[0].tags.append("mutated")

    fresh = store.list(limit=10)[0]

    assert fresh[0].name == "Customer Transactions"
    assert fresh[0].tags == ["finance", "transactions", "PII", "daily"]


def test_add_returns_a_copy_of_the_stored_record(store: MemoryStore) -> None:
    added = add_record(store, name="Trade Confirmations")

    added.name = "Mutated"

    records, _ = store.list(limit=10)

    assert records[0].name == "Trade Confirmations"


def test_delete_removes_and_returns_the_record(store: MemoryStore) -> None:
    removed = store.delete("1")

    assert removed is not None
    assert removed.id == "1"
    assert removed.name == "Customer Transactions"

    records, total = store.list(limit=10)

    assert [record.id for record in records] == ["2", "3"]
    assert total == 2


def test_delete_of_an_unknown_id_returns_none(store: MemoryStore) -> None:
    assert store.delete("no-such-id") is None

    assert store.list(limit=10)[1] == 3


def test_each_app_gets_its_own_seeded_store() -> None:
    first = create_app()
    second = create_app()

    assert first.state.store is not second.state.store
    assert [record.id for record in first.state.store.list(limit=10)[0]] == ["1", "2", "3"]
    assert [record.id for record in second.state.store.list(limit=10)[0]] == ["1", "2", "3"]
