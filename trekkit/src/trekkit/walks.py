"""How creatures get about on squares: a :class:`Walk` for each, a Behaviour (no toolkit).

A walk only chooses where to go; the game then moves the creature, or lets it bite the party or
take a pickup. All of it draws on the game's seeded randomness, so a game replays exactly.

* :class:`Wander` goes anywhere, rarely doubling back.
* :class:`Plod` goes straight on, and turns back at anything in its way.
* :class:`Patrol` goes straight on too, but turns right, and takes the pickups it finds.
* :class:`Forage` makes for the nearest pickup and takes it.
* :class:`Chase` goes after the party's tail, once it's near enough.

One that has just bitten (:attr:`Walk.rest`) keeps off the party until it can again, and so does
one that can be calmed (:attr:`Walk.calmed`) while the party has something that calms. A game makes
its own by inheriting from any of them.
"""

from __future__ import annotations

import random
from abc import abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import ClassVar

from arcadekit.behaviours import Behaviour
from arcadekit.paths import Cell
from trekkit.ways import Way, apart


@dataclass(frozen=True)
class Sight:
    """What creatures know: the party's cells, its tail, the pickups about, how near to chase."""

    party: frozenset[Cell]
    tail: Cell
    pickups: tuple[Cell, ...]
    notice: int  # steps, across plus down
    blocked: Callable[[Cell], bool]  # whether something's in a cell already
    random: random.Random
    calm: bool = False  # whether those that can be calmed are


@dataclass
class Walk(Behaviour[Cell, Sight]):
    """One creature's way of getting about, and how it's getting on."""

    calmed: ClassVar[bool] = False
    """Whether it can be calmed."""
    takes: ClassVar[bool] = False
    """Whether it takes the pickups it comes to."""

    way: Way = Way.RIGHT  # the way it's going
    rest: int = 0  # steps until it can bite again
    since_move: int = 0

    @abstractmethod
    def choose(self, here: Cell, sight: Sight) -> Way | None:
        """Return the way to go from ``here`` (``None``: nowhere)."""

    def aim(self, here: Cell, world: Sight) -> Cell | None:
        """Return the cell to go into next, turned to face it (``None``: stay put)."""
        way = self.choose(here, world)
        if way is None:
            return None
        self.way = way
        return way.beyond(here)

    def due(self, every: int) -> bool:
        """Count a step; return whether it moves on this one, moving once in ``every``."""
        self.rest = max(self.rest - 1, 0)
        self.since_move += 1
        if self.since_move < every:
            return False
        self.since_move = 0
        return True

    def bit(self, rest: int) -> None:
        """Turn away from the party it's just bitten, and keep off for ``rest`` steps."""
        self.rest = rest
        self.way = self.way.back

    # ----- what a walk is made of -----

    def keeps_off(self, sight: Sight) -> bool:
        """Return whether it's leaving the party alone for now."""
        return bool(self.rest) or (sight.calm and self.calmed)

    def free(self, here: Cell, way: Way, sight: Sight) -> bool:
        """Return whether it may go ``way`` from ``here``."""
        cell = way.beyond(here)
        return not sight.blocked(cell) and not (self.keeps_off(sight) and cell in sight.party)

    def first(self, here: Cell, ways: Sequence[Way], sight: Sight) -> Way | None:
        """Return the first of ``ways`` that's free."""
        return next((way for way in ways if self.free(here, way, sight)), None)

    def towards(self, here: Cell, target: Cell, sight: Sight) -> Way | None:
        """Return a free way that closes on ``target``, if there is one."""
        now = apart(here, target)
        return self.first(here, [w for w in Way if apart(w.beyond(here), target) < now], sight)

    def anywhere(self, here: Cell, sight: Sight) -> Way | None:
        """Return a free way at random, doubling back only when there's nothing else."""
        back = self.way.back
        ways = [way for way in Way if way is not back and self.free(here, way, sight)]
        if not ways and self.free(here, back, sight):
            ways = [back]
        return sight.random.choice(ways) if ways else None


class Wander(Walk):
    """Goes anywhere, rarely doubling back."""

    def choose(self, here: Cell, sight: Sight) -> Way | None:
        """Go any way that's free."""
        return self.anywhere(here, sight)


class Plod(Walk):
    """Goes straight on, and turns back at anything in its way."""

    def choose(self, here: Cell, sight: Sight) -> Way | None:
        """Go on, or back."""
        return self.first(here, [self.way, self.way.back], sight)


class Patrol(Walk):
    """Goes straight on, turning right at anything in its way, and takes the pickups it finds."""

    takes = True

    def choose(self, here: Cell, sight: Sight) -> Way | None:
        """Go on, or right, or left, or back."""
        way = self.way
        return self.first(here, [way, way.right, way.left, way.back], sight)


class Forage(Walk):
    """Makes for the nearest pickup and takes it; with none about, it wanders."""

    calmed = True
    takes = True

    def choose(self, here: Cell, sight: Sight) -> Way | None:
        """Go towards the nearest pickup."""
        if not sight.pickups:
            return self.anywhere(here, sight)
        nearest = min(sight.pickups, key=lambda cell: apart(cell, here))
        return self.towards(here, nearest, sight) or self.anywhere(here, sight)


class Chase(Walk):
    """Goes after the party's tail once it's near enough; otherwise, it wanders."""

    calmed = True

    def choose(self, here: Cell, sight: Sight) -> Way | None:
        """Go after the tail."""
        chasing = not self.keeps_off(sight) and apart(here, sight.tail) <= sight.notice
        after = self.towards(here, sight.tail, sight) if chasing else None
        return after or self.anywhere(here, sight)
