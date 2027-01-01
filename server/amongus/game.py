"""The composed game object: core state machine + actions + read models."""
from .actions import ActionsMixin
from .engine import CREW, MODULES, GameCore, GameError
from .lobby import LobbyMixin
from .preflight import PreflightMixin
from .report import ReportMixin
from .security import SecurityMixin
from .views import ViewsMixin
from .workspace import WorkspaceMixin


class Game(GameCore, ActionsMixin, ViewsMixin, LobbyMixin, WorkspaceMixin, PreflightMixin, ReportMixin, SecurityMixin):
    pass


__all__ = ["Game", "GameError", "CREW", "MODULES"]
