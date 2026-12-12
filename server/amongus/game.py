"""The composed game object: core state machine + actions + read models."""
from .actions import ActionsMixin
from .engine import CREW, MODULES, GameCore, GameError
from .lobby import LobbyMixin
from .views import ViewsMixin


class Game(GameCore, ActionsMixin, ViewsMixin, LobbyMixin):
    pass


__all__ = ["Game", "GameError", "CREW", "MODULES"]
