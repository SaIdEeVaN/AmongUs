"""FastAPI dependency bindings for container-managed services and settings."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from amongus_m6.core.config import Settings
from amongus_m6.core.container import AppContainer


def get_container(request: Request) -> AppContainer:
    """Retrieve the initialized AppContainer attached to app state."""
    container: AppContainer = request.app.state.container
    return container


def get_app_settings(
    container: Annotated[AppContainer, Depends(get_container)],
) -> Settings:
    """Return active application settings from the container."""
    return container.settings


ContainerDep = Annotated[AppContainer, Depends(get_container)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
