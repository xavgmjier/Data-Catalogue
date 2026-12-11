"""Dataset service: one plain function per API operation.

``create_dataset`` curates first and only then touches the store, so no
waiting happens inside the store and a failed curation leaves nothing behind.
Each write logs one line with the operation, the dataset id and counts only,
never the dataset's text.
"""

import asyncio
import logging
import time

from app.core.errors import CurationError, NotFoundError
from app.models.dataset import Dataset, DatasetCreate
from app.services.curation import Curator
from app.store.memory_store import MemoryStore

CREATE_OPERATION = "CREATE_DATASET"
LIST_OPERATION = "LIST_DATASETS"
DELETE_OPERATION = "DELETE_DATASET"

logger = logging.getLogger(__name__)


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
    started = time.perf_counter()
    try:
        tags, summary = await asyncio.wait_for(
            curator(payload.name, payload.description), timeout=timeout
        )
    except Exception as error:
        raise CurationError() from error
    curation_ms = round((time.perf_counter() - started) * 1000, 2)
    dataset = store.add(
        name=payload.name,
        owner=payload.owner,
        description=payload.description,
        tags=tags,
        summary=summary,
    )
    logger.info(
        "dataset created",
        extra={
            "operation": CREATE_OPERATION,
            "dataset_id": dataset.id,
            "tag_count": len(dataset.tags),
            "curation_ms": curation_ms,
        },
    )
    return dataset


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
    logger.info("dataset deleted", extra={"operation": DELETE_OPERATION, "dataset_id": record.id})
    return record
