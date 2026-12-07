"""What an app gives a game screen on the phone: a :class:`FletHost`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from arcadeshell.host import GameHost

if TYPE_CHECKING:
    import flet as ft

    from arcadeshell.spec import GameSpec


class FletHost(GameHost, Protocol):
    """An app, as a phone game screen sees it: a :class:`~arcadeshell.host.GameHost` on a page."""

    @property
    def page(self) -> ft.Page:
        """The page the screen is on (its loop runs the game's clock)."""
        ...

    def extras(self, spec: GameSpec[Any]) -> list[ft.Control]:
        """Return the app's own controls for beside the game's name (such as Prizes)."""
        ...
