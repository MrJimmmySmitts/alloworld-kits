"""Blocks that do something to the wall they're in (no toolkit).

Each is a :class:`WallRule`, one of arcadekit's rules, told of every moment of its wall: a block
broken, or a step gone by. :class:`Changes` turns the blocks beside one that's broken into others
(a flux that cleans the slag round it). Those that spread are in :mod:`ballkit.spreading`. Another
way of changing a wall is a class of its own.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Generic

from arcadekit.paths import Cell
from arcadekit.rules import Rule
from ballkit.blocks import K

if TYPE_CHECKING:
    from ballkit.wall import Wall

BESIDE = ((0, -1), (1, 0), (0, 1), (-1, 0))
"""Above, right, below and left."""


def beside(cell: Cell) -> tuple[Cell, ...]:
    """Return the places that share a side with ``cell``, on the wall or off it."""
    return tuple((cell[0] + dx, cell[1] + dy) for dx, dy in BESIDE)


class WallRule(Rule, Generic[K]):
    """What a ``kind`` of block does, told of each of its wall's moments."""

    def __init__(self, kind: K) -> None:
        """Watch over ``kind``."""
        self.kind = kind

    def broken(self, wall: Wall[K], kind: K, cell: Cell, target: Cell | None) -> None:
        """Hear of a ``kind`` block broken at ``cell``, that was to spread to ``target`` if any."""

    def passed(self, wall: Wall[K]) -> None:
        """Hear of a step gone by with the ball in play."""


class Changes(WallRule[K]):
    """Broken, it turns the blocks beside it into others: each kind by ``into``, if it's there."""

    def __init__(self, kind: K, into: Mapping[K, K]) -> None:
        """Have ``kind`` turn each of ``into``'s keys beside it into a whole one of its value."""
        super().__init__(kind)
        self.into = dict(into)

    def broken(self, wall: Wall[K], kind: K, cell: Cell, target: Cell | None) -> None:
        """Change what's beside it, if it was one of these."""
        del target
        if kind != self.kind:
            return
        for place in beside(cell):
            block = wall.blocks.get(place)
            if block is not None and block.kind in self.into:
                wall.put(place, self.into[block.kind])
