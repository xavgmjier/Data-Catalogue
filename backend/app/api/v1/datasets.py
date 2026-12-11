"""The v1 dataset routes: thin handlers around the service functions."""

from fastapi import APIRouter, Depends, status

from app.api.deps import get_curator, get_settings_dep, get_store
from app.config import Settings
from app.core.error_handlers import _query_message
from app.core.errors import ValidationError
from app.models.dataset import Dataset, DatasetCreate, DeletedDataset
from app.models.responses import DataResponse, ListResponse, Meta, Pagination
from app.services import dataset_service
from app.services.curation import Curator
from app.store.memory_store import MemoryStore

router = APIRouter(prefix="/datasets")


@router.get("", response_model=ListResponse[Dataset])
async def list_datasets(
    q: str | None = None,
    tag: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    store: MemoryStore = Depends(get_store),
    settings: Settings = Depends(get_settings_dep),
) -> ListResponse[Dataset]:
    """One page of datasets, newest first, filtered and paged."""
    page_size = settings.default_page_size if limit is None else limit
    errors: dict[str, str] = {}
    if not 1 <= page_size <= settings.max_page_size:
        errors["limit"] = _query_message("limit", settings)
    if offset < 0:
        errors["offset"] = _query_message("offset", settings)
    if errors:
        raise ValidationError(errors=errors)
    records, total = dataset_service.list_datasets(
        store, q=q, tag=tag, limit=page_size, offset=offset
    )
    return ListResponse(
        data=records,
        meta=Meta(pagination=Pagination(total=total, limit=page_size, offset=offset)),
    )


@router.post("", response_model=DataResponse[Dataset], status_code=status.HTTP_201_CREATED)
async def create_dataset(
    payload: DatasetCreate,
    store: MemoryStore = Depends(get_store),
    curator: Curator = Depends(get_curator),
    settings: Settings = Depends(get_settings_dep),
) -> DataResponse[Dataset]:
    """Create a dataset; the curation timeout comes from the settings."""
    dataset = await dataset_service.create_dataset(
        payload, store, curator, settings.curation_timeout_seconds
    )
    return DataResponse(data=dataset)


@router.delete("/{id}", response_model=DataResponse[DeletedDataset])
async def delete_dataset(
    id: str,
    store: MemoryStore = Depends(get_store),
) -> DataResponse[DeletedDataset]:
    """Delete one dataset; unknown IDs answer 404."""
    record = dataset_service.delete_dataset(store, id)
    return DataResponse(data=DeletedDataset(id=record.id, name=record.name))
