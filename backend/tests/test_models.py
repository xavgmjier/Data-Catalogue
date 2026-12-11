"""Tests for the dataset models and the response envelopes."""

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from app.models.dataset import (
    DESCRIPTION_MAX_LENGTH,
    NAME_MAX_LENGTH,
    OWNER_MAX_LENGTH,
    Dataset,
    DatasetCreate,
    DeletedDataset,
)
from app.models.responses import (
    DataResponse,
    ErrorResponse,
    ListResponse,
    Meta,
    Pagination,
)

TEST_PAYLOAD = {
    "name": "Trade Confirmations",
    "owner": "Middle Office",
    "description": (
        "Daily export of confirmed trades including instrument type, counterparty, "
        "notional value, and settlement date."
    ),
}

# (field, maximum length)
TEXT_FIELDS = [
    ("name", NAME_MAX_LENGTH),
    ("owner", OWNER_MAX_LENGTH),
    ("description", DESCRIPTION_MAX_LENGTH),
]

BLANK_VALUES = ["", "   ", "\t\n"]

NOT_A_STRING = [123, 1.5, True, ["a"], {"a": 1}, None]

UNKNOWN_FIELDS = {
    "id": "999",
    "tags": ["finance"],
    "summary": "Not the curated summary",
    "created_at": "2000-01-01T00:00:00Z",
    "unexpected": "value",
}


def with_field(field: str, value: object) -> dict[str, Any]:
    """Return the test payload with one field replaced."""
    return {**TEST_PAYLOAD, field: value}


# The error type decides the field message a client sees, so the tests pin it.
def error_types(payload: object) -> dict[str, str]:
    """Validate a payload and map each invalid field to the error type pydantic reports."""
    with pytest.raises(ValidationError) as exc_info:
        DatasetCreate.model_validate(payload)
    return {str(error["loc"][0]): error["type"] for error in exc_info.value.errors()}


def test_valid_payload_is_accepted() -> None:
    record = DatasetCreate.model_validate(TEST_PAYLOAD)

    assert record.name == "Trade Confirmations"
    assert record.owner == "Middle Office"
    assert record.description == (
        "Daily export of confirmed trades including instrument type, counterparty, "
        "notional value, and settlement date."
    )


@pytest.mark.parametrize("field", [row[0] for row in TEXT_FIELDS])
def test_text_is_trimmed(field: str) -> None:
    record = DatasetCreate.model_validate(with_field(field, " \tDaily export \n"))

    assert getattr(record, field) == "Daily export"


@pytest.mark.parametrize(("field", "max_length"), TEXT_FIELDS)
def test_length_limit_counts_trimmed_text(field: str, max_length: int) -> None:
    record = DatasetCreate.model_validate(with_field(field, f" {'a' * max_length} "))

    assert getattr(record, field) == "a" * max_length


@pytest.mark.parametrize(
    ("field", "value"), [(row[0], value) for row in TEXT_FIELDS for value in BLANK_VALUES]
)
def test_blank_text_is_invalid(field: str, value: str) -> None:
    assert error_types(with_field(field, value)) == {field: "string_too_short"}


@pytest.mark.parametrize("field", [row[0] for row in TEXT_FIELDS])
def test_missing_field_is_invalid(field: str) -> None:
    payload = {key: value for key, value in TEST_PAYLOAD.items() if key != field}

    assert error_types(payload) == {field: "missing"}


@pytest.mark.parametrize(("field", "max_length"), TEXT_FIELDS)
def test_too_long_text_is_invalid(field: str, max_length: int) -> None:
    assert error_types(with_field(field, "a" * (max_length + 1))) == {field: "string_too_long"}


@pytest.mark.parametrize(
    ("field", "value"), [(row[0], value) for row in TEXT_FIELDS for value in NOT_A_STRING]
)
def test_value_that_is_not_text_is_invalid(field: str, value: object) -> None:
    assert error_types(with_field(field, value)) == {field: "string_type"}


def test_every_invalid_field_is_reported() -> None:
    payload = with_field("name", "   ")
    payload["description"] = "a" * (DESCRIPTION_MAX_LENGTH + 1)

    assert error_types(payload) == {"name": "string_too_short", "description": "string_too_long"}


def test_unknown_fields_are_ignored() -> None:
    record = DatasetCreate.model_validate({**TEST_PAYLOAD, **UNKNOWN_FIELDS})

    assert record.model_dump() == TEST_PAYLOAD
    assert record.model_extra is None


@pytest.fixture
def dataset() -> Dataset:
    return Dataset(
        id="4",
        name=TEST_PAYLOAD["name"],
        owner=TEST_PAYLOAD["owner"],
        description=TEST_PAYLOAD["description"],
        tags=["trading", "finance", "settlements", "daily"],
        summary=(
            "A daily export of confirmed trade records covering instrument types, "
            "counterparties, and settlement details."
        ),
        created_at=datetime(2026, 12, 11, 10, 30, tzinfo=UTC),
    )


def test_created_at_is_serialised_as_utc_iso_8601(dataset: Dataset) -> None:
    dumped = dataset.model_dump(mode="json")

    assert dumped["created_at"] == "2026-12-11T10:30:00Z"
    assert Dataset.model_validate(dumped) == dataset


def test_data_response_wraps_one_record(dataset: Dataset) -> None:
    dumped = DataResponse[Dataset](data=dataset).model_dump(mode="json")

    assert list(dumped) == ["data"]
    assert dumped["data"] == dataset.model_dump(mode="json")


def test_list_response_wraps_a_page_with_pagination() -> None:
    deleted = DeletedDataset(id="9", name="Old dataset")

    response = ListResponse[DeletedDataset](
        data=[deleted],
        meta=Meta(pagination=Pagination(total=3, limit=50, offset=0)),
    )

    assert response.model_dump(mode="json") == {
        "data": [{"id": "9", "name": "Old dataset"}],
        "meta": {"pagination": {"total": 3, "limit": 50, "offset": 0}},
    }


def test_error_response_keeps_field_errors() -> None:
    response = ErrorResponse(
        code="validation_error", message="Validation failed", errors={"name": "Name is required"}
    )

    assert response.model_dump() == {
        "code": "validation_error",
        "message": "Validation failed",
        "errors": {"name": "Name is required"},
    }


@pytest.mark.parametrize("errors", [None, {}], ids=["none", "empty"])
def test_error_response_omits_field_errors_when_empty(errors: dict[str, str] | None) -> None:
    response = ErrorResponse(code="not_found", message="Dataset not found", errors=errors)

    assert "errors" not in response.model_dump()
    assert "errors" not in response.model_dump_json()
