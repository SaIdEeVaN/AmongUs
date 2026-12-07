"""The composed game object: core state machine + actions + read models."""
from .actions import ActionsMixin
from .engine import CREW, MODULES, GameCore, GameError
from .views import ViewsMixin


class Game(GameCore, ActionsMixin, ViewsMixin):
    pass


__all__ = ["Game", "GameError", "CREW", "MODULES"]
