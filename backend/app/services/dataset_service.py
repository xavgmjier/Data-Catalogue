"""Dataset service: one plain function per API operation.

``create_dataset`` curates first and only then touches the store, so no
waiting happens inside the store and a failed curation leaves nothing behind.
Each write logs one line with the operation, the dataset id and counts only,
never the dataset's text; a failed curation logs its cause with a traceback.
"""

import asyncio
import logging
import time

from app.core.errors import CurationError, NotFoundError
from app.models.dataset import Dataset, DatasetCreate
from app.services.curation import Curator
from app.store.memory_store import MemoryStore

CREATE_OPERATION = "CREATE_DATASET"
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
        logger.error(
            "curation failed",
            exc_info=error,
            extra={"operation": CREATE_OPERATION, "error_type": type(error).__name__},
        )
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
    store: MemoryStore, tag: str | None, limit: int, offset: int
) -> tuple[list[Dataset], int]:
    """The datasets matching the tag filter, newest first, one page."""
    return store.list_page(tag=tag, limit=limit, offset=offset)


def delete_dataset(store: MemoryStore, dataset_id: str) -> Dataset:
    """Remove and return the dataset with this ID.

    Raises ``NotFoundError`` when the store has no record with this ID.
    """
    record = store.delete(dataset_id)
    if record is None:
        raise NotFoundError()
    logger.info("dataset deleted", extra={"operation": DELETE_OPERATION, "dataset_id": record.id})
    return record
