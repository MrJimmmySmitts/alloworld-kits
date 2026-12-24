"""A HUD: a game's pieces, each with its place on the screen, when it shows and how it draws.

It knows nothing of the world: a piece is drawn in its own box, in the screen's units, and
the pointer is looked for among them there. A game makes one :class:`Hud` and draws it
after its world::

    HUD: Hud[MyGame] = Hud((
        Piece("health", Place(Anchor.TOP_LEFT, 6, 0.4, 1, 0.3), draw_health),
        Piece("boss", Place(Anchor.BOTTOM, 8, 0.3, 0, 0.25), draw_boss, shown=has_boss),
    ))
    HUD.draw(sketch, SCREEN, game)
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Generic, TypeVar

from hudkit.place import Box, Place, Screen
from sketchkit.sketch import Point, Sketch

G = TypeVar("G")


def always(game: object) -> bool:
    """Return that a piece shows, whatever the ``game``."""
    del game
    return True


@dataclass(frozen=True)
class Piece(Generic[G]):
    """One piece of a HUD.

    ``draw`` is given the sketch, the piece's box on the screen, and the game. ``place``
    of ``None`` is the whole screen (a page over the play).
    """

    key: str
    place: Place | None
    draw: Callable[[Sketch, Box, G], None]
    shown: Callable[[G], bool] = always


class Hud(Generic[G]):
    """A game's pieces, those later over those before."""

    def __init__(self, pieces: Iterable[Piece[G]]) -> None:
        """Hold ``pieces``, from the bottom up; no two may share a key."""
        self.pieces = tuple(pieces)
        self._by_key = {piece.key: piece for piece in self.pieces}
        if len(self._by_key) != len(self.pieces):
            raise ValueError("two pieces of a HUD have the same key")

    def showing(self, game: G) -> Iterator[Piece[G]]:
        """Go through the pieces that show in ``game`` now, from the bottom up."""
        return (piece for piece in self.pieces if piece.shown(game))

    def box(self, key: str, screen: Screen) -> Box:
        """Return where on ``screen`` the piece ``key`` is, shown or not."""
        return _box(self._by_key[key], screen)

    def draw(self, sketch: Sketch, screen: Screen, game: G) -> None:
        """Draw every piece that shows, each in its box."""
        for piece in self.showing(game):
            piece.draw(sketch, _box(piece, screen), game)

    def at(self, point: Point, screen: Screen, game: G) -> str | None:
        """Return the key of the topmost piece showing at ``point`` (``None``: the world's)."""
        found = None
        for piece in self.showing(game):
            if _box(piece, screen).holds(point):
                found = piece.key
        return found


def _box(piece: Piece[G], screen: Screen) -> Box:
    return screen.box if piece.place is None else screen.put(piece.place)
