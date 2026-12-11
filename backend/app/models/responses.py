"""Response envelopes shared by every endpoint."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class DataResponse(BaseModel, Generic[T]):
    """Success envelope for a single value: ``{"data": T}``."""

    data: T


class Pagination(BaseModel):
    """Where a page sits in the full result set."""

    total: int
    limit: int
    offset: int


class Meta(BaseModel):
    """Metadata that travels next to the data."""

    pagination: Pagination


class ListResponse(BaseModel, Generic[T]):
    """Success envelope for a page of values."""

    data: list[T]
    meta: Meta


class ErrorResponse(BaseModel):
    """The body of every failed request.

    ``errors`` maps a field or parameter name to one message each and is left out
    when empty, since only validation errors have details.
    """

    code: str
    message: str
    errors: dict[str, str] | None = Field(default=None, exclude_if=lambda value: not value)
