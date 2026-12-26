"""The four ways to go on a grid of squares, and how far apart two are (no toolkit)."""

from __future__ import annotations

from enum import Enum

from arcadekit.core import Control
from arcadekit.paths import Cell


class Way(Enum):
    """A way to go: (columns across, rows down). In order, each is to the right of the last."""

    RIGHT = (1, 0)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    UP = (0, -1)

    def __init__(self, across: int, down: int) -> None:
        """Unpack the member's value into named attributes."""
        self.across = across
        self.down = down

    @property
    def back(self) -> Way:
        """Return the way straight back."""
        return self._round(2)

    @property
    def right(self) -> Way:
        """Return the way to its right."""
        return self._round(1)

    @property
    def left(self) -> Way:
        """Return the way to its left."""
        return self._round(3)

    def _round(self, turns: int) -> Way:
        ways = tuple(Way)
        return ways[(ways.index(self) + turns) % 4]

    def beyond(self, cell: Cell) -> Cell:
        """Return the cell one step from ``cell`` this way."""
        return cell[0] + self.across, cell[1] + self.down


ARROWS = {
    Control.UP: Way.UP,
    Control.DOWN: Way.DOWN,
    Control.LEFT: Way.LEFT,
    Control.RIGHT: Way.RIGHT,
}
"""The way each arrow points."""


def apart(a: Cell, b: Cell) -> int:
    """Return how many steps apart ``a`` and ``b`` are, across plus down."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])
