"""Pieces that only show something: words, a bar, and a row of dots (no toolkit).

Each asks the game what to show as it's drawn, and lets the pointer through to what's under it::

    Words("wall", place, lambda game: f"Wall {game.number}")
    Bar("heat", place, lambda game: game.heat.share, lambda game, colours: colours.red)
    Dots("spare", place, lambda game: game.spare, from_right=True)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from hudkit.pieces import Piece, always
from hudkit.place import Box, Place
from sketchkit.palette import Palette
from sketchkit.sketch import XY, Sketch

G_contra = TypeVar("G_contra", contravariant=True)
APART = 1.5
"""How far apart dots' middles are, of a dot's width."""


class Showing(Piece[G_contra]):
    """A piece that's only looked at."""

    def takes(self, game: G_contra) -> bool:
        """Return that the pointer goes through it."""
        del game
        return False


class Words(Showing[G_contra]):
    """Words in the middle of their place, as tall as it is."""

    def __init__(
        self,
        key: str,
        place: Place | None,
        says: Callable[[G_contra], str],
        colour: Callable[[G_contra, Palette], str] | None = None,
        *,
        bold: bool = False,
        shown: Callable[[G_contra], bool] = always,
    ) -> None:
        """Say what ``says`` does (``""``: nothing), in ``colour`` (the palette's text)."""
        super().__init__(key, place, shown=shown)
        self._says = says
        self._colour = colour
        self._bold = bold

    def draw(self, sketch: Sketch, box: Box, game: G_contra) -> None:
        """Write them."""
        words = self._says(game)
        if words:
            colours, (x, y) = sketch.colours, box.centre
            colour = self._colour(game, colours) if self._colour else colours.text
            points = sketch.points(box.height)
            sketch.text(x, y, words, colour=colour, points=points, bold=self._bold)


class Bar(Showing[G_contra]):
    """A bar with round ends, filled from the left by how much there is of something."""

    def __init__(
        self,
        key: str,
        place: Place | None,
        share: Callable[[G_contra], float],
        colour: Callable[[G_contra, Palette], str] | None = None,
        *,
        shown: Callable[[G_contra], bool] = always,
    ) -> None:
        """Fill as much as ``share`` says (0 to 1), in ``colour`` (the palette's primary)."""
        super().__init__(key, place, shown=shown)
        self._share = share
        self._colour = colour

    def draw(self, sketch: Sketch, box: Box, game: G_contra) -> None:
        """Draw all of it, then what's filled."""
        colours, radius = sketch.colours, box.height / 2
        sketch.box(*box.sides, fill=colours.track, radius=radius)
        share = min(1.0, self._share(game))
        if share > 0:
            colour = self._colour(game, colours) if self._colour else colours.primary
            sketch.box(box.x, box.y, box.width * share, box.height, fill=colour, radius=radius)


class Dots(Showing[G_contra]):
    """A row of dots, one for each there is of something: lives, spare balls."""

    def __init__(
        self,
        key: str,
        place: Place | None,
        count: Callable[[G_contra], int],
        colour: Callable[[G_contra, Palette], str] | None = None,
        *,
        from_right: bool = False,
        apart: float = APART,
        shown: Callable[[G_contra], bool] = always,
    ) -> None:
        """Draw ``count`` of them, as tall as the place, in ``colour`` (the palette's muted).

        They start at its left, or ``from_right`` at its right, each ``apart`` widths of a dot
        from the last.
        """
        super().__init__(key, place, shown=shown)
        self._count = count
        self._colour = colour
        self._from_right = from_right
        self._apart = apart

    def draw(self, sketch: Sketch, box: Box, game: G_contra) -> None:
        """Draw them, from the first."""
        colours, size = sketch.colours, box.height
        colour = self._colour(game, colours) if self._colour else colours.muted
        for n in range(self._count(game)):
            along = size / 2 + n * size * self._apart
            x = box.right - along if self._from_right else box.x + along
            sketch.circle(XY(x, box.centre_y), size / 2, fill=colour)
