"""An in-memory store for datasets, safe under the server's concurrency model.

The server runs one event loop that only switches between requests at an
``await``. The store therefore has no ``await`` inside, every method does its
check and its change in one call under the lock, curation happens before the
store is called, and reads return copies, so requests never share mutable
state. The lock also keeps the store correct if a route is later changed to a
plain ``def``, which FastAPI runs in a thread pool.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable
from datetime import UTC, datetime

from app.models.dataset import Dataset


class MemoryStore:
    """Holds the datasets by ID; every public method is one locked step."""

    def __init__(self, initial_records: Iterable[Dataset] = ()) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, Dataset] = {}
        self._sequences: dict[str, int] = {}
        self._next_sequence = 0
        records = list(initial_records)
        with self._lock:
            for record in records:
                self._insert(record)
            numeric_ids = [int(record.id) for record in records if record.id.isdigit()]
            self._next_id = max(numeric_ids, default=0) + 1

    def add(
        self, name: str, owner: str, description: str, tags: list[str], summary: str
    ) -> Dataset:
        """Insert a new dataset with the next ID and the current time; returns a copy."""
        with self._lock:
            record = Dataset(
                id=str(self._next_id),
                name=name,
                owner=owner,
                description=description,
                tags=tags,
                summary=summary,
                created_at=datetime.now(UTC),
            )
            self._insert(record)
            self._next_id += 1
            return record.model_copy(deep=True)

    def delete(self, id: str) -> Dataset | None:
        """Remove and return the record with this ID, or None if it is absent."""
        with self._lock:
            record = self._records.pop(id, None)
            if record is None:
                return None
            del self._sequences[id]
            return record.model_copy(deep=True)

    def list(
        self, q: str | None = None, tag: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[Dataset], int]:
        """Filter, sort newest first and page; returns copies and the total before paging."""
        with self._lock:
            text = _normalise(q)
            tag_filter = _normalise(tag)
            matches = [
                record for record in self._records.values() if _matches(record, text, tag_filter)
            ]
            matches.sort(
                key=lambda record: (record.created_at, self._sequences[record.id]),
                reverse=True,
            )
            total = len(matches)
            page = matches[offset : offset + limit]
            return [record.model_copy(deep=True) for record in page], total

    def _insert(self, record: Dataset) -> None:
        """Store a record with the next sequence number; the caller holds the lock."""
        self._records[record.id] = record
        self._sequences[record.id] = self._next_sequence
        self._next_sequence += 1


def _normalise(value: str | None) -> str | None:
    """Trimmed, lower-cased filter text; an empty value means no filter."""
    if value is None:
        return None
    trimmed = value.strip().lower()
    return trimmed or None


def _matches(record: Dataset, text: str | None, tag: str | None) -> bool:
    """Whether a record passes the text and the tag filter."""
    if text is not None:
        fields = (record.name, record.owner, record.description)
        if not any(text in field.lower() for field in fields):
            return False
    if tag is not None and tag not in [existing.lower() for existing in record.tags]:
        return False
    return True
