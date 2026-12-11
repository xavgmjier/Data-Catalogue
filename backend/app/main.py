"""Application factory for the Data Catalogue API."""

from fastapi import FastAPI

from app.config import Settings, get_settings
from app.core.error_handlers import register_error_handlers
from app.store.memory_store import MemoryStore
from app.store.seed import build_seed_records

APP_TITLE = "Data Catalogue API"
APP_VERSION = "1.0.0"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build an application whose settings live on ``app.state``.

    Nothing mutable is kept at module level, so every call returns a clean app.
    """
    app = FastAPI(title=APP_TITLE, version=APP_VERSION)
    app.state.settings = settings if settings is not None else get_settings()
    app.state.store = MemoryStore(build_seed_records())
    register_error_handlers(app)
    return app


app = create_app()
