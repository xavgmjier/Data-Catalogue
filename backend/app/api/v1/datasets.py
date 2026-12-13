"""The v1 dataset routes: thin handlers around the service functions."""

from fastapi import APIRouter, Depends, status

from app.api.deps import PageParams, get_curator, get_page_params, get_settings_dep, get_store
from app.config import Settings
from app.models.dataset import Dataset, DatasetCreate, DeletedDataset
from app.models.responses import DataResponse, ListResponse, Meta, Pagination
from app.services import dataset_service
from app.services.curation import Curator
from app.store.memory_store import MemoryStore

router = APIRouter(prefix="/datasets")


@router.get("", response_model=ListResponse[Dataset])
async def list_datasets(
    tag: str | None = None,
    store: MemoryStore = Depends(get_store),
    page: PageParams = Depends(get_page_params),
) -> ListResponse[Dataset]:
    """One page of datasets, newest first, tag-filtered and paged."""
    records, total = dataset_service.list_datasets(
        store, tag=tag, limit=page.limit, offset=page.offset
    )
    return ListResponse(
        data=records,
        meta=Meta(pagination=Pagination(total=total, limit=page.limit, offset=page.offset)),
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


@router.delete("/{dataset_id}", response_model=DataResponse[DeletedDataset])
async def delete_dataset(
    dataset_id: str,
    store: MemoryStore = Depends(get_store),
) -> DataResponse[DeletedDataset]:
    """Delete one dataset; unknown IDs answer 404."""
    record = dataset_service.delete_dataset(store, dataset_id)
    return DataResponse(data=DeletedDataset(id=record.id, name=record.name))
