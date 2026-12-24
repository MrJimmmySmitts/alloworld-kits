"""What's on a screen: a :class:`Piece`, and a :class:`Page` of them (no toolkit).

A piece is anything drawn in a place of its own: a health bar, a button, a card. It may show
only at times, and may answer a press. A page is a piece that holds pieces: it draws those
that show, each in its box, and hands a press to the one it landed on. So what's seen and what
can be pressed are always the same, and a page can go anywhere a piece can.

A small piece is made from a function; one that answers a press is a class of its own::

    health = Piece("health", Place(Anchor.TOP_LEFT, 6, 0.4, 1, 0.3), draw_health)

    class Done(Piece[MyGame]):
        def draw(self, sketch, box, game): ...
        def press(self, at, box, game): game.close()
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from typing import Generic, TypeVar

from arcadekit.element import Element
from hudkit.place import Box, Place
from sketchkit.sketch import Point, Sketch

G_contra = TypeVar("G_contra", contravariant=True)
"""What a piece shows: a game, a screen."""


def always(game: object) -> bool:
    """Return that a piece shows, whatever the ``game``."""
    del game
    return True


class Piece(Element, Generic[G_contra]):
    """A part of what's on the screen, in a place of its own.

    ``place`` of ``None`` is the whole of what it's on (a page over the play).
    """

    def __init__(
        self,
        key: str,
        place: Place | None,
        draw: Callable[[Sketch, Box, G_contra], None] | None = None,
        shown: Callable[[G_contra], bool] = always,
    ) -> None:
        """Make it: ``draw`` is given the sketch, its box, and the game.

        A class of piece that says how it draws itself needs no ``draw``.
        """
        self.key = key
        self.place = place
        self._draw = draw
        self._shown = shown

    def draw(self, sketch: Sketch, box: Box, game: G_contra) -> None:
        """Draw it in ``box``, as ``game`` is now."""
        if self._draw is None:
            raise NotImplementedError(f"{self.key!r} doesn't say how it's drawn")
        self._draw(sketch, box, game)

    def shown(self, game: G_contra) -> bool:
        """Return whether it shows now."""
        return self._shown(game)

    def takes(self, game: G_contra) -> bool:
        """Return whether the pointer finds it now, while it shows (words let it through)."""
        del game
        return True

    def press(self, at: Point, box: Box, game: G_contra) -> object:
        """Answer a press at ``at``, in its ``box``; return what comes of it, if anything."""
        del at, box, game
        return None


class Page(Piece[G_contra]):
    """A piece made of pieces, those later over those before."""

    def __init__(
        self,
        pieces: Iterable[Piece[G_contra]],
        *,
        key: str = "page",
        place: Place | None = None,
        shown: Callable[[G_contra], bool] = always,
    ) -> None:
        """Hold ``pieces``, from the bottom up; no two may share a key."""
        super().__init__(key, place, shown=shown)
        self.pieces = tuple(pieces)
        self._by_key = {piece.key: piece for piece in self.pieces}
        if len(self._by_key) != len(self.pieces):
            raise ValueError("two pieces of a page have the same key")

    def showing(self, game: G_contra) -> Iterator[Piece[G_contra]]:
        """Go through the pieces that show in ``game`` now, from the bottom up."""
        return (piece for piece in self.pieces if piece.shown(game))

    def box_of(self, key: str, box: Box) -> Box:
        """Return where the piece ``key`` is on the page in ``box``, shown or not."""
        return box.put(self._by_key[key].place)

    def draw(self, sketch: Sketch, box: Box, game: G_contra) -> None:
        """Draw every piece that shows, each in its box."""
        for piece in self.showing(game):
            piece.draw(sketch, box.put(piece.place), game)

    def find(self, at: Point, box: Box, game: G_contra) -> tuple[Piece[G_contra], Box] | None:
        """Return the topmost piece at ``at`` that takes the pointer, and its box."""
        found = None
        for piece in self.showing(game):
            its = box.put(piece.place)
            if its.holds(at) and piece.takes(game):
                found = piece, its
        return found

    def press(self, at: Point, box: Box, game: G_contra) -> object:
        """Hand a press to the piece it landed on (``None``: it landed on nothing)."""
        found = self.find(at, box, game)
        return None if found is None else found[0].press(at, found[1], game)
