"""What a game draws with: a :class:`Sketch`, in the game's own units (no toolkit).

Each UI gives the drawing code a sketch of its own (:mod:`sketchkit.qt` paints a
widget, :mod:`sketchkit.flet` makes canvas shapes), scaled so the game's units
fit the screen (:class:`~sketchkit.fit.Fit`). A sketch draws outlines, flat
fills, circles, lines, closed shapes (smooth or not), text and labelled
placeholder boxes in the theme's colours (:class:`~sketchkit.palette.Palette`),
and sprites: frames cut from a sheet (:mod:`sketchkit.sprites`).

Points are anything with an ``x`` and a ``y`` (:class:`Point`), such as a game's
own vectors; :class:`XY` is a plain one. A sketch says what part of the game is in
sight (:meth:`Sketch.seen`), so a big game can draw only that much.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple, Protocol

from sketchkit.palette import Palette
from sketchkit.sprites import Frame


class Point(Protocol):
    """A point in a game's units: anything with an ``x`` and a ``y``."""

    @property
    def x(self) -> float:
        """Return how far across."""

    @property
    def y(self) -> float:
        """Return how far down (``y`` grows downwards, as on screen)."""


Area = tuple[float, float, float, float]
"""A part of a game, in its units: left, top, right, bottom."""


class XY(NamedTuple):
    """A plain point."""

    x: float
    y: float


class Sketch(Protocol):
    """Draws in a game's units, in the palette's colours."""

    colours: Palette

    def box(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        line: str | None = None,
        fill: str | None = None,
        radius: float = 0.0,
    ) -> None:
        """Draw a rectangle: an outline in ``line`` and/or filled with ``fill``."""

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        """Draw the play area's frame."""

    def seen(self) -> Area | None:
        """Return the part of the game in sight (``None``: no telling, so draw it all).

        Drawing outside it is wasted, so a game bigger than the screen can skip it.
        """

    def placeholder(
        self, x: float, y: float, width: float, height: float, label: str = ""
    ) -> None:
        """Draw a labelled stand-in: an outlined box with a cross through it."""

    def circle(
        self, centre: Point, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle."""

    def line(self, a: Point, b: Point, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line ``width`` pixels thick, with rounded ends."""

    def shape(
        self,
        points: Sequence[Point],
        *,
        line: str | None = None,
        fill: str | None = None,
        width: float = 1.5,
        smooth: bool = False,
    ) -> None:
        """Draw a closed shape through ``points``: an outline ``width`` pixels thick and/or filled.

        ``smooth``: a smooth curve through every point (:func:`curve`), not straight sides.
        """

    def pixels(self, units: float) -> float:
        """Return how many pixels ``units`` of the game take on screen."""

    def points(self, units: float) -> float:
        """Return the text size of text about ``units`` of the game tall."""

    def text(
        self,
        x: float,
        y: float,
        words: str,
        *,
        colour: str | None = None,
        points: float = 10.0,
        bold: bool = False,
    ) -> None:
        """Write ``words`` centred on (``x``, ``y``)."""

    def sprite(
        self,
        frame: Frame,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        flip: bool = False,
        smooth: bool = False,
    ) -> None:
        """Draw ``frame`` stretched over the box at (``x``, ``y``), ``width`` by ``height``.

        ``flip`` mirrors it left to right (a sprite facing the other way). Pixel art
        stays crisp unless ``smooth``, which blends its pixels as it's scaled.
        """


def curve(points: Sequence[Point]) -> list[tuple[XY, XY, XY]]:
    """Return a smooth closed curve through ``points``, as cubic pieces from each to the next.

    Each piece is its two control points and where it ends; the first starts at
    ``points[0]``. The curve passes through every point, its way there set by the
    points either side (a closed Catmull-Rom spline), so it bends without corners.
    """
    n = len(points)
    pieces = []
    for i in range(n):
        before, here, after, beyond = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        first = XY(here.x + (after.x - before.x) / 6, here.y + (after.y - before.y) / 6)
        second = XY(after.x - (beyond.x - here.x) / 6, after.y - (beyond.y - here.y) / 6)
        pieces.append((first, second, XY(after.x, after.y)))
    return pieces
