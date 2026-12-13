"""Tests for Settings: defaults, overrides and invalid values."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings

# (environment variable, invalid value, the field whose validation fails)
INVALID_SETTINGS = [
    ("CURATION_TIMEOUT_SECONDS", "soon", "curation_timeout_seconds"),
    ("LOG_LEVEL", "VERBOSE", "log_level"),
]


def test_defaults_without_env_or_dotenv() -> None:
    settings = Settings(_env_file=None)

    assert settings.default_page_size == 50
    assert settings.max_page_size == 100
    assert settings.curation_timeout_seconds == 5.0
    assert settings.log_level == "INFO"


def test_dotenv_file_overrides_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".env").write_text(
        "DEFAULT_PAGE_SIZE=20\nLOG_LEVEL=debug\nUNRELATED_KEY=ignored\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)

    settings = Settings()

    assert settings.default_page_size == 20
    assert settings.log_level == "DEBUG"


def test_environment_variable_beats_dotenv_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".env").write_text("DEFAULT_PAGE_SIZE=20\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DEFAULT_PAGE_SIZE", "30")

    assert Settings().default_page_size == 30


def test_default_page_size_above_max_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEFAULT_PAGE_SIZE", "200")
    monkeypatch.setenv("MAX_PAGE_SIZE", "100")

    with pytest.raises(ValidationError, match="default_page_size must be less than or equal to"):
        Settings(_env_file=None)


@pytest.mark.parametrize(("env_var", "raw_value", "field"), INVALID_SETTINGS)
def test_invalid_value_fails_for_that_field(
    monkeypatch: pytest.MonkeyPatch, env_var: str, raw_value: str, field: str
) -> None:
    monkeypatch.setenv(env_var, raw_value)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    # Assert only that the field failed validation, not the library's message text.
    assert [error["loc"][0] for error in exc_info.value.errors()] == [field]
