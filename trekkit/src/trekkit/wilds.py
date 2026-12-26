"""A trek with no edge, harder further out: a :class:`WildGame` (no toolkit).

* **No edge.** The land goes on every way; only what's in it gets in the way.
* **Rings.** Coming to a ring further out than any before scores, and quickens the party.
* **Pickups don't grow back.**
* **Only what's near the leader gets about.**
* **The window follows the leader**, and what's near is made as it comes.

::

    class Expedition(WildGame):
        wilds = Wilds(LAND, length=6, slowest=22, fastest=14, points=10)
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass
from typing import ClassVar

from arcadekit.paths import Cell
from trekkit.land import Land, Maker, ring_of
from trekkit.trek import PLAIN, Party, TrekGame
from trekkit.window import Window
from trekkit.world import World


@dataclass(frozen=True)
class Wilds:
    """What a trek into the wilds is: the land, and how it goes."""

    land: Land
    length: int = 6  # the party, to start with
    slowest: int = 22  # steps between moves at the start
    fastest: int = 14  # a step quicker for each ring, to this
    points: int = 10  # for each ring further out than any before
    near: int = 2  # how many areas round the leader's are near enough to get about in
    window: tuple[int, int] = (24, 16)  # what's on screen, in cells
    margins: tuple[int, int] = (7, 5)  # how near its sides the leader comes

    def __post_init__(self) -> None:
        """Check it.

        Raises:
            ValueError: if the window could show further than what's near.
        """
        near = self.near * self.land.size
        for cells, margin in zip(self.window, self.margins, strict=True):
            if cells - 1 - margin > near:
                raise ValueError(f"a window of {self.window} shows further than what's near")


class WildGame(TrekGame, ABC):
    """One trek into :attr:`wilds`."""

    wilds: ClassVar[Wilds]

    def __init__(self, seed: int, party: Party = PLAIN, maker: Maker | None = None) -> None:
        """Start in the first area, waiting for the first arrow.

        ``maker`` makes the areas instead of the land, if it's given.
        """
        wilds = self.wilds
        self.world = World(seed, wilds.land.size, maker or wilds.land.area, wilds.near)
        super().__init__(seed, self.world, self.world.start, wilds.length, party)
        self.furthest = 0  # the furthest ring reached
        self.window = Window(*wilds.window, wilds.margins)
        self.window.centre(self.line.head)
        self.world.around(self.line.head)

    @property
    def ring(self) -> int:
        """Return the ring the leader is in."""
        return ring_of(self.world.place_of(self.line.head))

    @property
    def pace(self) -> int:
        """Return the steps between moves: fewer the further it's been."""
        return max(self.wilds.slowest - self.furthest, self.wilds.fastest)

    def came_to(self, cell: Cell) -> None:
        """Follow with the window, find what's near, and score a new ring."""
        self.window.follow(cell)
        self.world.around(cell)
        if self.ring > self.furthest:
            self.score += self.wilds.points
            self.furthest = self.ring
