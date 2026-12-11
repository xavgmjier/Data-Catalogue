"""Tests for Settings: defaults, overrides and invalid values."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings, get_settings

# (environment variable, default, raw override, parsed override)
SETTINGS = [
    ("DEFAULT_PAGE_SIZE", 50, "20", 20),
    ("MAX_PAGE_SIZE", 100, "200", 200),
    ("CURATION_TIMEOUT_SECONDS", 5.0, "2.5", 2.5),
    ("LOG_LEVEL", "INFO", "debug", "DEBUG"),
]

# (environment variable, invalid value, fragment of the expected error message)
INVALID_VALUES = [
    ("DEFAULT_PAGE_SIZE", "0", "Input should be greater than or equal to 1"),
    ("MAX_PAGE_SIZE", "0", "Input should be greater than or equal to 1"),
    ("CURATION_TIMEOUT_SECONDS", "0", "Input should be greater than 0"),
    ("CURATION_TIMEOUT_SECONDS", "soon", "Input should be a valid number"),
    (
        "LOG_LEVEL",
        "VERBOSE",
        "Input should be 'DEBUG', 'INFO', 'WARNING', 'ERROR' or 'CRITICAL'",
    ),
]


@pytest.mark.parametrize(("env_var", "default"), [(row[0], row[1]) for row in SETTINGS])
def test_defaults_without_env_or_dotenv(env_var: str, default: object) -> None:
    settings = Settings(_env_file=None)

    assert getattr(settings, env_var.lower()) == default


@pytest.mark.parametrize(
    ("env_var", "raw_value", "expected"), [(row[0], row[2], row[3]) for row in SETTINGS]
)
def test_environment_variable_overrides_default(
    monkeypatch: pytest.MonkeyPatch, env_var: str, raw_value: str, expected: object
) -> None:
    monkeypatch.setenv(env_var, raw_value)

    settings = Settings(_env_file=None)

    assert getattr(settings, env_var.lower()) == expected


@pytest.mark.parametrize(("env_var", "raw_value", "reason"), INVALID_VALUES)
def test_invalid_value_fails_with_clear_message(
    monkeypatch: pytest.MonkeyPatch, env_var: str, raw_value: str, reason: str
) -> None:
    monkeypatch.setenv(env_var, raw_value)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    message = str(exc_info.value)
    assert reason in message
    assert env_var.lower() in message


def test_dotenv_file_overrides_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".env").write_text("LOG_LEVEL=debug\nUNRELATED_KEY=ignored\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    settings = Settings()

    assert settings.log_level == "DEBUG"


def test_default_page_size_above_max_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEFAULT_PAGE_SIZE", "200")
    monkeypatch.setenv("MAX_PAGE_SIZE", "100")

    with pytest.raises(ValidationError, match="default_page_size must be less than or equal to"):
        Settings(_env_file=None)


def test_get_settings_is_cached() -> None:
    assert get_settings() is get_settings()
