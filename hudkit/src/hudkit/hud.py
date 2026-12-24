"""A HUD: the page over the play, each of its pieces held to the screen (no toolkit).

It knows nothing of the world: a piece (:mod:`hudkit.pieces`) is drawn in its own box, in the
screen's units, and the pointer is looked for among them there. A game makes one :class:`Hud`
and draws it after its world::

    HUD: Hud[MyGame] = Hud((
        Piece("health", Place(Anchor.TOP_LEFT, 6, 0.4, 1, 0.3), draw_health),
        Piece("boss", Place(Anchor.BOTTOM, 8, 0.3, 0, 0.25), draw_boss, shown=has_boss),
    ))
    HUD.draw(sketch, SCREEN, game)
"""

from __future__ import annotations

from collections.abc import Iterable

from hudkit.pieces import G_contra, Page
from hudkit.pieces import Piece as Piece  # noqa: PLC0414 - games know it from here
from hudkit.place import Box, Screen
from sketchkit.sketch import Point, Sketch


class Hud(Page[G_contra]):
    """The page that covers a game's whole screen, asked by the screen's size."""

    def __init__(self, pieces: Iterable[Piece[G_contra]]) -> None:
        """Hold ``pieces``, from the bottom up; no two may share a key."""
        super().__init__(pieces, key="hud")

    def box(self, key: str, screen: Screen) -> Box:
        """Return where on ``screen`` the piece ``key`` is, shown or not."""
        return self.box_of(key, screen.box)

    def draw(self, sketch: Sketch, screen: Box | Screen, game: G_contra) -> None:
        """Draw every piece that shows, each in its box."""
        super().draw(sketch, screen.box if isinstance(screen, Screen) else screen, game)

    def at(self, point: Point, screen: Screen, game: G_contra) -> str | None:
        """Return the key of the topmost piece showing at ``point`` (``None``: the world's)."""
        found = self.find(point, screen.box, game)
        return None if found is None else found[0].key
