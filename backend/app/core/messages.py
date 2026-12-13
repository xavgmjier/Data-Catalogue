"""Messages shared by the error handlers and the routes.

Only public names live here: routes must never import anything with a leading
underscore, so the label and query-parameter wording they reuse is public.
"""

from app.config import Settings


def label(name: str) -> str:
    """Turn a field or parameter name into the label its message uses."""
    return name.replace("_", " ").capitalize()


def query_message(param: str, settings: Settings) -> str:
    """The message for one invalid query parameter; the routes reuse it for range checks."""
    if param == "limit":
        return f"Limit must be a whole number between 1 and {settings.max_page_size}"
    if param == "offset":
        return "Offset must be a whole number of 0 or more"
    return f"{label(param)} is invalid"
