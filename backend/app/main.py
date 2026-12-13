"""Application factory for the Data Catalogue API."""

from fastapi import FastAPI

from app.api.v1.datasets import router as datasets_router
from app.config import Settings, get_settings
from app.core.error_handlers import register_error_handlers
from app.core.logging import RequestLoggingMiddleware, configure_logging
from app.services.curation import Curator, curate
from app.store.memory_store import MemoryStore
from app.store.seed import build_seed_records

APP_TITLE = "Data Catalogue API"
APP_VERSION = "1.0.0"


def create_app(settings: Settings | None = None, curator: Curator | None = None) -> FastAPI:
    """Build an application whose settings, store and curator live on ``app.state``.

    Nothing mutable is kept at module level, so every call returns a clean app.
    The curator defaults to the real one; tests pass fakes. The interactive API
    docs are disabled: they are extra routes with their own HTML payloads, not
    part of this API's surface.
    """
    app = FastAPI(
        title=APP_TITLE,
        version=APP_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings if settings is not None else get_settings()
    app.state.store = MemoryStore(build_seed_records())
    app.state.curator = curator if curator is not None else curate
    register_error_handlers(app)
    app.add_middleware(RequestLoggingMiddleware)
    app.include_router(datasets_router, prefix="/v1")
    configure_logging(app.state.settings.log_level)
    return app


app = create_app()
