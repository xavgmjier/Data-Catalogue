"""The errors the API raises on purpose."""


class AppError(Exception):
    """Base for the errors the API answers with the standard JSON shape.

    Subclasses fix the status code, the ``code`` and the default ``message``;
    ``errors`` maps a field or parameter name to one message each.
    """

    status_code: int = 500
    code: str = "internal_error"
    message: str = "Internal server error"

    def __init__(self, message: str | None = None, errors: dict[str, str] | None = None) -> None:
        if message is not None:
            self.message = message
        self.errors = errors
        super().__init__(self.message)


class ValidationError(AppError):
    """Invalid body fields or query parameters."""

    status_code = 400
    code = "validation_error"
    message = "Validation failed"


class NotFoundError(AppError):
    """An unknown dataset ID."""

    status_code = 404
    code = "not_found"
    message = "Dataset not found"


class CurationError(AppError):
    """Curation that failed or timed out."""

    status_code = 500
    code = "curation_failed"
    message = "Could not curate dataset"
