"""Dependencies that hand a request the parts of the app it works with."""

from fastapi import Request

from app.config import Settings
from app.services.curation import Curator
from app.store.memory_store import MemoryStore


def get_store(request: Request) -> MemoryStore:
    """The dataset store this app was built with."""
    return request.app.state.store


def get_settings_dep(request: Request) -> Settings:
    """The app's settings; named apart from config.get_settings."""
    return request.app.state.settings


def get_curator(request: Request) -> Curator:
    """The app's curator; tests pass fakes."""
    return request.app.state.curator
