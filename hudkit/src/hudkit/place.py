"""Where a HUD's pieces go: held to an edge, a corner or the middle of the screen.

A :class:`Place` says how big a piece is, what it's held to and how far in from there, so
a screen of another size moves it without a number changed.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from sketchkit.sketch import XY, Area, Point


@dataclass(frozen=True)
class Box:
    """A rectangle on the screen, in its units."""

    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        """Return where its right side is."""
        return self.x + self.width

    @property
    def bottom(self) -> float:
        """Return where its foot is."""
        return self.y + self.height

    @property
    def centre(self) -> XY:
        """Return its middle."""
        return XY(self.x + self.width / 2, self.y + self.height / 2)

    @property
    def centre_y(self) -> float:
        """Return how far down its middle is."""
        return self.y + self.height / 2

    @property
    def area(self) -> Area:
        """Return its left, top, right and bottom, as :mod:`sketchkit.hud` takes them."""
        return self.x, self.y, self.right, self.bottom

    @property
    def sides(self) -> tuple[float, float, float, float]:
        """Return its left, top, width and height, as a sketch's ``box`` takes them."""
        return self.x, self.y, self.width, self.height

    def holds(self, at: Point) -> bool:
        """Return whether ``at`` is inside it, or on its edge."""
        return self.x <= at.x <= self.right and self.y <= at.y <= self.bottom

    def shared(self, other: Box) -> float:
        """Return the area it shares with ``other``."""
        across = min(self.right, other.right) - max(self.x, other.x)
        down = min(self.bottom, other.bottom) - max(self.y, other.y)
        return max(across, 0.0) * max(down, 0.0)

    def across(self, count: int, gap: float = 0.0) -> tuple[Box, ...]:
        """Return it split into ``count`` boxes side by side, ``gap`` apart: a bar of buttons."""
        each = (self.width - (count - 1) * gap) / count
        return tuple(
            Box(self.x + n * (each + gap), self.y, each, self.height) for n in range(count)
        )

    def down(self, count: int, gap: float = 0.0) -> tuple[Box, ...]:
        """Return it split into ``count`` boxes one above another, ``gap`` apart."""
        each = (self.height - (count - 1) * gap) / count
        return tuple(
            Box(self.x, self.y + n * (each + gap), self.width, each) for n in range(count)
        )

    def put(self, place: Place | None) -> Box:
        """Return where on it ``place`` is (``None``: all of it)."""
        if place is None:
            return self
        over, along = place.anchor.value
        across = -place.across if over == 1.0 else place.across
        down = -place.down if along == 1.0 else place.down
        return Box(
            self.x + (self.width - place.width) * over + across,
            self.y + (self.height - place.height) * along + down,
            place.width,
            place.height,
        )


class Anchor(Enum):
    """What a piece is held to: how far across and down the screen, 0 to 1."""

    TOP_LEFT = (0.0, 0.0)
    TOP = (0.5, 0.0)
    TOP_RIGHT = (1.0, 0.0)
    LEFT = (0.0, 0.5)
    MIDDLE = (0.5, 0.5)
    RIGHT = (1.0, 0.5)
    BOTTOM_LEFT = (0.0, 1.0)
    BOTTOM = (0.5, 1.0)
    BOTTOM_RIGHT = (1.0, 1.0)


@dataclass(frozen=True)
class Place:
    """A piece's size, what it's held to, and how far in from there.

    ``across`` and ``down`` go in from the edge it's held to (left from the right side, up
    from the foot); where it's held to a middle, right and down from it.
    """

    anchor: Anchor
    width: float
    height: float
    across: float = 0.0
    down: float = 0.0

    @classmethod
    def fixed(cls, box: Box) -> Place:
        """Return the place that's always ``box``, on whatever it's put (from its top left)."""
        return cls(Anchor.TOP_LEFT, box.width, box.height, box.x, box.y)


@dataclass(frozen=True)
class Screen:
    """A game's screen: how big it is, in units of its own."""

    width: float
    height: float

    @property
    def box(self) -> Box:
        """Return the whole of it."""
        return Box(0.0, 0.0, self.width, self.height)

    def put(self, place: Place) -> Box:
        """Return where on it ``place`` is."""
        return self.box.put(place)
