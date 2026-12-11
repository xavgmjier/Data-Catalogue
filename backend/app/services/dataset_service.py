"""Dataset service: one plain function per API operation.

``create_dataset`` curates first and only then touches the store, so no
waiting happens inside the store and a failed curation leaves nothing behind.
Operation logging is added later; the constants below name the operations.
"""

import asyncio

from app.core.errors import CurationError, NotFoundError
from app.models.dataset import Dataset, DatasetCreate
from app.services.curation import Curator
from app.store.memory_store import MemoryStore

CREATE_OPERATION = "CREATE_DATASET"
LIST_OPERATION = "LIST_DATASETS"
DELETE_OPERATION = "DELETE_DATASET"


async def create_dataset(
    payload: DatasetCreate,
    store: MemoryStore,
    curator: Curator,
    timeout: float,  # noqa: ASYNC109 -- the timeout comes from settings, not from this function
) -> Dataset:
    """Curate the payload within the timeout, then store the new record.

    Any curation failure or timeout becomes a ``CurationError`` that keeps the
    original exception as its cause, and nothing is stored.
    """
    try:
        tags, summary = await asyncio.wait_for(
            curator(payload.name, payload.description), timeout=timeout
        )
    except Exception as error:
        raise CurationError() from error
    return store.add(
        name=payload.name,
        owner=payload.owner,
        description=payload.description,
        tags=tags,
        summary=summary,
    )


def list_datasets(
    store: MemoryStore, q: str | None, tag: str | None, limit: int, offset: int
) -> tuple[list[Dataset], int]:
    """The datasets matching the text and tag filters, newest first, one page."""
    return store.list(q=q, tag=tag, limit=limit, offset=offset)


def delete_dataset(store: MemoryStore, id: str) -> Dataset:
    """Remove and return the dataset with this ID.

    Raises ``NotFoundError`` when the store has no record with this ID.
    """
    record = store.delete(id)
    if record is None:
        raise NotFoundError()
    return record
