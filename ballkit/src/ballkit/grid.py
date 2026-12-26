"""Where a wall's blocks go (no toolkit): a :class:`WallGrid` of places, all of one size."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from arcadekit.collide import Box
from arcadekit.paths import Cell
from arcadekit.vector import Vec

BLOCK = "block"
"""The tag of a block's box."""


@dataclass(frozen=True)
class WallGrid:
    """A wall's places, (column, row) from its top left, in the game's own units."""

    columns: int
    rows: int  # the most a wall may have
    width: float = 1.0  # a block's
    height: float = 1.0
    left: float = 0.0  # where the wall starts
    top: float = 0.0

    def box(self, cell: Cell) -> Box:
        """Return the box a block at ``cell`` fills."""
        left = self.left + cell[0] * self.width
        top = self.top + cell[1] * self.height
        return Box(left, top, left + self.width, top + self.height, BLOCK)

    def at(self, spot: Vec) -> Cell:
        """Return the place ``spot`` is in (which may be off the wall)."""
        column = (spot.x - self.left) // self.width
        return int(column), int((spot.y - self.top) // self.height)

    def near(self, spot: Vec, reach: float) -> Iterator[Cell]:
        """Yield the places with anything within ``reach`` across or down of ``spot``."""
        first = self.at(spot - Vec(reach, reach))
        last = self.at(spot + Vec(reach, reach))
        for column in range(first[0], last[0] + 1):
            for row in range(first[1], last[1] + 1):
                yield column, row
