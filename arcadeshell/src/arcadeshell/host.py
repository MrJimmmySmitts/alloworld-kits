"""What an app gives a game screen: a :class:`GameHost` (no toolkit).

The screens run the game; the app says who's playing and keeps what lasts: the
variant last picked, the records, the finished games, and any prizes. Each
method is told which game it's about by its spec (``spec.key``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from arcadekit.core import ArcadeGame
    from arcadeshell.records import Records
    from arcadeshell.spec import GameSpec
    from sketchkit.palette import Palette


class GameHost(Protocol):
    """An app, as a game screen sees it."""

    @property
    def colours(self) -> Palette:
        """The colours to draw in."""
        ...

    def player(self, spec: GameSpec[Any]) -> Any:
        """Return who's playing, for ``spec.make`` (a level, what's worn; anything)."""

    def variant(self, spec: GameSpec[Any]) -> str:
        """Return the variant last picked for the game (``""``: its first)."""
        ...

    def remember_variant(self, spec: GameSpec[Any], variant: str) -> None:
        """Remember that ``variant`` was picked."""

    def records(self, spec: GameSpec[Any], variant: str) -> Records:
        """Return the game's records at ``variant`` (new ones, if there are none)."""
        ...

    def finished(self, spec: GameSpec[Any], game: ArcadeGame, variant: str) -> str:
        """Keep a finished game; return what to say about it (``""``: nothing)."""
        ...

    def prize_earned(self, spec: GameSpec[Any]) -> str | None:
        """Keep one prize the game earned; return what to say (``None``: it couldn't)."""
        ...

    def say(self, message: str) -> None:
        """Tell the player ``message`` for a moment."""
