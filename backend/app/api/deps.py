"""Dependencies that hand a request the parts of the app it works with."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from app.config import Settings
from app.core.errors import ValidationError
from app.core.messages import query_message
from app.services.curation import Curator
from app.store.memory_store import MemoryStore


def get_store(request: Request) -> MemoryStore:
    """The dataset store this app was built with."""
    return request.app.state.store


def get_settings_dep(request: Request) -> Settings:
    """The app's settings; named apart from config.get_settings."""
    return request.app.state.settings


def get_curator(request: Request) -> Curator:
    """The app's curator; tests pass fakes."""
    return request.app.state.curator


@dataclass(frozen=True)
class PageParams:
    """One checked page: the limit and offset a list request asked for."""

    limit: int
    offset: int


def get_page_params(
    settings: Annotated[Settings, Depends(get_settings_dep)],
    limit: int | None = None,
    offset: int = 0,
) -> PageParams:
    """Read ``limit`` and ``offset``, apply the default page size and check the ranges.

    Out-of-range values raise a ``ValidationError``
    """
    page_size = settings.default_page_size if limit is None else limit
    errors: dict[str, str] = {}
    if not 1 <= page_size <= settings.max_page_size:
        errors["limit"] = query_message("limit", settings)
    if offset < 0:
        errors["offset"] = query_message("offset", settings)
    if errors:
        raise ValidationError(errors=errors)
    return PageParams(limit=page_size, offset=offset)
