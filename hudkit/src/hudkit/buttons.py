"""A button: a piece with words on it that does something (no toolkit).

Most are made as they are; one whose words or look change is a class of its own::

    Button("undo", place, "Undo", MyGame.undo, live=lambda game: game.moved)

    class Hint(Button[MyGame]):
        def says(self, game): return "Finish" if game.done else "Hint"

One that can do nothing now is drawn dimmed. A press on it still lands on it, and does nothing.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from hudkit.pieces import Piece, always
from hudkit.place import Box, Place
from sketchkit.palette import Palette
from sketchkit.sketch import Point, Sketch

G_contra = TypeVar("G_contra", contravariant=True)
WORDS = 0.34  # how tall its words are, of its height, unless it's told
ROUND = 0.19  # and how round its corners


class Button(Piece[G_contra]):
    """Something to press, named by its words."""

    def __init__(
        self,
        key: str,
        place: Place | None,
        words: str = "",
        does: Callable[[G_contra], object] | None = None,
        *,
        live: Callable[[G_contra], bool] = always,
        shown: Callable[[G_contra], bool] = always,
        size: float = 0.0,
        radius: float | None = None,
        dims: Callable[[Palette], str] | None = None,
    ) -> None:
        """Make it: ``does`` is called when it's pressed while it's ``live``.

        ``size`` is how tall its words are and ``radius`` how round its corners, in the
        game's units (by its height, unless they're given); ``dims`` says what it's filled with
        while it can do nothing.
        """
        super().__init__(key, place, shown=shown)
        self.words = words
        self._does = does
        self._live = live
        self._size = size
        self._radius = radius
        self._dims = dims

    # ----- what it is now -----

    def says(self, game: G_contra) -> str:
        """Return its words now."""
        del game
        return self.words

    def under(self, game: G_contra) -> str:
        """Return the smaller words under its own (``""``: none)."""
        del game
        return ""

    def live(self, game: G_contra) -> bool:
        """Return whether it does anything now."""
        return self._live(game)

    def strong(self, game: G_contra) -> bool:
        """Return whether it stands out, as what to do next (while it's live)."""
        del game
        return False

    def tapped(self, game: G_contra) -> None:
        """Do what it's for."""
        if self._does is not None:
            self._does(game)

    # ----- as a piece -----

    def dimmed(self, colours: Palette) -> str:
        """Return what it's filled with while it can do nothing."""
        return colours.surface if self._dims is None else self._dims(colours)

    def draw(self, sketch: Sketch, box: Box, game: G_contra) -> None:
        """Draw it: bright if it stands out, dimmed if it can do nothing."""
        colours = sketch.colours
        live = self.live(game)
        strong, under = live and self.strong(game), self.under(game)
        fill = colours.primary if strong else colours.raised if live else self.dimmed(colours)
        ink = colours.on_primary if strong else colours.text if live else colours.muted
        radius = box.height * ROUND if self._radius is None else self._radius
        sketch.box(*box.sides, fill=fill, radius=radius,
                   line=colours.primary if live else colours.border)  # fmt: skip
        size = self._size or box.height * WORDS
        x, y = box.centre
        lift = size * 0.62 if under else 0.0
        sketch.text(
            x, y - lift, self.says(game), colour=ink, bold=True, points=sketch.points(size)
        )
        if under:
            points = sketch.points(size * 0.9)
            sketch.text(x, y + lift, under, colour=colours.muted, points=points)

    def press(self, at: Point, box: Box, game: G_contra) -> bool:
        """Do what it's for, if it's live; return that the press landed on it."""
        del at, box
        if self.live(game):
            self.tapped(game)
        return True
