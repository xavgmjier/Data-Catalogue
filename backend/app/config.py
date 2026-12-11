"""Application settings, read from environment variables and an optional .env file."""

from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Runtime configuration.

    Looked up in this order: keyword arguments, environment variables, the ``.env``
    file in the working directory, then the defaults. Unknown variables are ignored.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    default_page_size: int = Field(default=50, ge=1)
    max_page_size: int = Field(default=100, ge=1)
    curation_timeout_seconds: float = Field(default=5.0, gt=0)
    log_level: LogLevel = "INFO"

    @field_validator("log_level", mode="before")
    @classmethod
    def uppercase_log_level(cls, value: object) -> object:
        """Allow ``LOG_LEVEL=debug`` as well as ``LOG_LEVEL=DEBUG``."""
        return value.upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def check_page_sizes(self) -> Self:
        """Fail at startup if the default page size would break every unpaged list request."""
        if self.default_page_size > self.max_page_size:
            raise ValueError("default_page_size must be less than or equal to max_page_size")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, loading them once."""
    return Settings()
