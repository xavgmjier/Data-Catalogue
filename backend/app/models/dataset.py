"""Dataset models: the create payload and the records the API returns."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

NAME_MAX_LENGTH = 100
OWNER_MAX_LENGTH = 100
DESCRIPTION_MAX_LENGTH = 1000


class DatasetCreate(BaseModel):
    """Body of a create request.

    Text is trimmed before the length checks, so a whitespace-only value counts as blank.
    """

    # Ignoring unknown fields keeps clients from setting their own id, tags, summary or created_at.
    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=NAME_MAX_LENGTH)
    owner: str = Field(min_length=1, max_length=OWNER_MAX_LENGTH)
    description: str = Field(min_length=1, max_length=DESCRIPTION_MAX_LENGTH)

    @field_validator("name", "owner", "description", mode="before")
    @classmethod
    def strip_whitespace(cls, value: object) -> object:
        """Trim before the length checks, so padding is not counted and whitespace-only is blank."""
        return value.strip() if isinstance(value, str) else value


class Dataset(BaseModel):
    """A stored dataset.

    ``created_at`` is timezone-aware UTC, which serialises as ISO 8601 ending in ``Z``.
    """

    id: str
    name: str
    owner: str
    description: str
    tags: list[str]
    summary: str
    created_at: datetime


class DeletedDataset(BaseModel):
    """The id and name of a dataset that was deleted."""

    id: str
    name: str
