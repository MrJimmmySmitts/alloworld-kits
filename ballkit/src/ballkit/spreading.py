"""Blocks that spread into the ones beside them (no toolkit).

Each kind that spreads has a :class:`Spreader`, one of its wall's rules (:mod:`ballkit.changing`),
which spreads when it's time. :class:`RunsOn` does when one is broken (a crack); :class:`Creeps`
every so often, all of them at once (rust, ice, moss). Another way of spreading is a class of its
own.

A wall chooses ahead where each will go next, so a game can show it
(:meth:`ballkit.wall.Wall.next_for`). They go only into blocks that must be broken, side by side.
"""

from __future__ import annotations

from collections.abc import Callable
from random import Random
from typing import TYPE_CHECKING

from arcadekit.core import steps
from arcadekit.paths import Cell
from ballkit.blocks import K
from ballkit.changing import WallRule, beside

if TYPE_CHECKING:
    from ballkit.wall import Wall


class Spreader(WallRule[K]):
    """A kind of block that spreads: its wall chooses ahead where each of them goes next."""


class RunsOn(Spreader[K]):
    """Spreads into the block beside it when it's broken."""

    def broken(self, wall: Wall[K], kind: K, cell: Cell, target: Cell | None) -> None:
        """Run on, if it was one of these."""
        del cell
        if kind == self.kind:
            wall.turn(target, self.kind)


class Creeps(Spreader[K]):
    """Left standing, all of it spreads every so many seconds the ball is in play."""

    def __init__(self, kind: K, seconds: float) -> None:
        """Have ``kind`` spread every ``seconds``, from now."""
        super().__init__(kind)
        self.every = max(steps(seconds), 1)
        self.wait = self.every

    def passed(self, wall: Wall[K]) -> None:
        """Spread when it's time."""
        self.wait -= 1
        if self.wait <= 0:
            self.wait = self.every
            wall.spread(self.kind)


def planned(
    sources: list[Cell], before: dict[Cell, Cell], good: Callable[[Cell], bool], random: Random
) -> dict[Cell, Cell]:
    """Return where each of ``sources`` goes next: where it was going ``before``, if still good.

    Otherwise one of the ``good`` places beside it, by ``random``; one with none isn't in it.
    """
    going: dict[Cell, Cell] = {}
    for source in sorted(sources):
        if source in before and good(before[source]):
            going[source] = before[source]
            continue
        choices = [cell for cell in beside(source) if good(cell)]
        if choices:
            going[source] = choices[random.randrange(len(choices))]
    return going
