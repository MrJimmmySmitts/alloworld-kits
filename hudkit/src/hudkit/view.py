"""The world as the screen shows it: a part of it, at a scale, in its own units.

A :class:`View` says which part of the world is seen, and where on the screen. Drawing
through it (:meth:`View.through`), the world's code keeps to the world's units and never
learns where it is on screen; the pointer comes back the same way (:meth:`View.to_world`).

It doesn't clip: what's drawn past its port shows past it. Draw only what's in
:meth:`Looking.seen`, and the HUD after.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from hudkit.place import Box
from sketchkit.sketch import XY, Area, Point, Sketch
from sketchkit.sprites import Frame


@dataclass(frozen=True)
class View:
    """A look at the world.

    ``port`` is where on the screen it shows; ``corner``, the point of the world at the
    port's top left; ``scale``, how many of the screen's units one of the world's takes.
    """

    port: Box
    corner: Point = XY(0.0, 0.0)  # noqa: RUF009 - a named tuple: it can't be changed
    scale: float = 1.0

    def __post_init__(self) -> None:
        """Refuse a scale nothing could be seen at."""
        if self.scale <= 0:
            raise ValueError("a view's scale must be over 0")

    @property
    def seen(self) -> Area:
        """Return the part of the world in the port: left, top, right, bottom."""
        x, y = self.corner.x, self.corner.y
        return x, y, x + self.port.width / self.scale, y + self.port.height / self.scale

    def to_screen(self, at: Point) -> XY:
        """Return where on the screen the world's ``at`` is."""
        return XY(
            self.port.x + (at.x - self.corner.x) * self.scale,
            self.port.y + (at.y - self.corner.y) * self.scale,
        )

    def to_world(self, at: Point) -> XY:
        """Return the point of the world at the screen's ``at``."""
        return XY(
            self.corner.x + (at.x - self.port.x) / self.scale,
            self.corner.y + (at.y - self.port.y) / self.scale,
        )

    def through(self, sketch: Sketch) -> Looking:
        """Return a sketch that draws in the world's units, onto the screen's ``sketch``."""
        return Looking(sketch, self)


class Looking:
    """A sketch of the world: each thing drawn on it goes where the view has it on screen.

    Lines keep their thickness, given in pixels, at any scale.
    """

    def __init__(self, screen: Sketch, view: View) -> None:
        """Draw through ``view`` onto ``screen``."""
        self.colours = screen.colours
        self._screen = screen
        self._view = view

    def seen(self) -> Area:
        """Return the part of the world in sight."""
        return self._view.seen

    def pixels(self, units: float) -> float:
        """Return how many pixels ``units`` of the world take."""
        return self._screen.pixels(units * self._view.scale)

    def points(self, units: float) -> float:
        """Return the text size of text about ``units`` of the world tall."""
        return self._screen.points(units * self._view.scale)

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
        """Draw a rectangle."""
        left, top, wide, tall = self._sides(x, y, width, height)
        self._screen.box(
            left, top, wide, tall, line=line, fill=fill, radius=radius * self._view.scale
        )

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        """Draw the play area's frame."""
        self._screen.frame(*self._sides(x, y, width, height))

    def placeholder(
        self, x: float, y: float, width: float, height: float, label: str = ""
    ) -> None:
        """Draw a labelled stand-in."""
        self._screen.placeholder(*self._sides(x, y, width, height), label)

    def circle(
        self, centre: Point, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle."""
        view = self._view
        self._screen.circle(view.to_screen(centre), radius * view.scale, line=line, fill=fill)

    def line(self, a: Point, b: Point, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line."""
        view = self._view
        self._screen.line(view.to_screen(a), view.to_screen(b), colour=colour, width=width)

    def shape(
        self,
        points: Sequence[Point],
        *,
        line: str | None = None,
        fill: str | None = None,
        width: float = 1.5,
        smooth: bool = False,
    ) -> None:
        """Draw a closed shape."""
        placed = [self._view.to_screen(point) for point in points]
        self._screen.shape(placed, line=line, fill=fill, width=width, smooth=smooth)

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
        """Write ``words`` (at the size :meth:`points` gave)."""
        at = self._view.to_screen(XY(x, y))
        self._screen.text(at.x, at.y, words, colour=colour, points=points, bold=bold)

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
        """Draw a sprite's frame."""
        self._screen.sprite(frame, *self._sides(x, y, width, height), flip=flip, smooth=smooth)

    def _sides(
        self, x: float, y: float, width: float, height: float
    ) -> tuple[float, float, float, float]:
        at, scale = self._view.to_screen(XY(x, y)), self._view.scale
        return at.x, at.y, width * scale, height * scale
