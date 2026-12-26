"""A whole trek: a party in single file, whose length is its health (no toolkit).

* **Running into anything solid** doesn't end it. The party stalls, hits the thing, and loses the
  one at the back (unless it's spared). A moment's grace follows: turning in it moves the party
  off that way; pressing on, or doing nothing until it ends, hits again. What runs out of health
  breaks, and the party goes on.
* **Creatures** get about; one that comes into the party takes the one at the back, then keeps off
  a while.
* **Pickups** feed it, and some do something for a while.
* **Keys** are picked up by walking over them. A key opens what's locked; without one the party
  only stalls: a lock never harms it.
* **It ends** when there's no one left, or its leader walks into it.

A game describes its things and pickups, lays them out on a :class:`~trekkit.ground.Ground`, and
says how fast the party goes::

    class Meadow(TrekGame):
        pace = 20

        def __init__(self, seed):
            super().__init__(seed, Field([Thing(WOLF, (9, 3))], size=(20, 12)), (6, 6), 5)
"""

from __future__ import annotations

from abc import ABC
from collections import Counter
from dataclasses import dataclass

from arcadekit.core import Phase
from arcadekit.effects import Effects
from arcadekit.paths import Cell
from trekkit.filing import FileGame
from trekkit.ground import Ground
from trekkit.line import Line
from trekkit.pickups import Pickup, blocked, braced, calm, have, hits
from trekkit.things import Kind, Thing
from trekkit.walks import Sight, Walk
from trekkit.ways import Way

SPENT = "spent"
"""What a party with no one left fell to."""


@dataclass(frozen=True)
class Party:
    """What a party can do, and what a trek asks of it."""

    damage: int = 1  # what one hit does
    spared: float = 0.0  # the chance a bump costs nothing
    grace: int = 36  # steps to turn away in, after a bump
    more: int = 0  # cells more from the food it makes more of
    notice: int = 8  # how near a creature must be to chase it, in cells
    shown: int = 3  # how many there are at first: the rest join as it sets off
    drag: int = 10  # steps more a move takes while it's slowed
    bite_rest: int = 120  # steps a creature that's bitten it keeps off


PLAIN = Party()


class TrekGame(FileGame, ABC):
    """One trek, across :attr:`ground`."""

    def __init__(
        self, seed: int, ground: Ground, start: Cell, length: int, party: Party = PLAIN
    ) -> None:
        """Set a party ``length`` long at ``start`` on ``ground``, waiting for the first arrow."""
        super().__init__(seed, Line(start, length, shown=party.shown))
        self.ground = ground
        self.party = party
        self.had: Effects[Pickup] = Effects()  # what's still doing something
        self.keys = 0
        self.beaten: Counter[Kind] = Counter()  # everything broken or opened
        self.stall = 0  # steps of grace left (0: not stalled)
        self.bumped: Cell | None = None  # what it's stalled at
        self.slowed = 0  # moves left slowed
        self._again = False  # it's to hit again now

    @property
    def stalled(self) -> bool:
        """Return whether it's stalled at something, in its moment of grace."""
        return self.stall > 0

    # ----- what a game may say -----

    def came_to(self, cell: Cell) -> None:
        """Do what the leader coming to ``cell`` does, once it's had what was there."""

    # ----- the party -----

    def steered(self, way: Way) -> None:
        """Queue a turn; pressing on, stalled, hits again."""
        if self.stalled and way is self.line.way and not self.line.turns:
            self._again = True
            return
        super().steered(way)

    def update(self) -> None:
        """Count down what it's had, move it (or hit again) when it's time, then the creatures."""
        self.had.tick()
        if self.stalled:
            self.line.drop_turns_back()
            if self.line.turns or self._again or self.stall == 1:
                self.stall = 0
                self.move()
            else:
                self.stall -= 1
        else:
            self.since_move += 1
            if self.since_move >= self.pace + (self.party.drag if self.slowed else 0):
                self.move()
        if self.phase is Phase.PLAYING:
            self._move_creatures()

    def stops(self, cell: Cell) -> bool:
        """Run into what's at ``cell``, if it's solid."""
        self._again = False
        thing = self.ground.thing_at(cell)
        if thing is None or not thing.kind.solid:
            return False
        self.bumped = cell
        if thing.kind.locked:
            self._try_lock(thing)
        else:
            self._bump(thing)
        return True

    def reached(self, cell: Cell) -> None:
        """Walk over what's at ``cell``, and pick up what's to be picked up."""
        self.slowed = max(self.slowed - 1, 0)
        thing = self.ground.thing_at(cell)
        if thing is not None:
            self.ground.remove(thing)
            self.keys += thing.kind.keys
            self.slowed = thing.kind.slows or self.slowed
        pickup = self.ground.pickup_at(cell)
        if pickup is not None:
            self.ground.take(cell)
            self.score += pickup.worth
            self.line.grow += pickup.grows + (self.party.more if pickup.shared else 0)
            have(self.had, pickup)
        self.came_to(cell)

    def lose_one(self) -> None:
        """Lose the one at the back; with no one left, it's over."""
        if not self.line.shorten():
            self.fall(self.line.head, SPENT)

    def _try_lock(self, thing: Thing) -> None:
        if self.keys:
            self.keys -= 1
            self._beat(thing)
        else:
            self.stall = self.party.grace

    def _bump(self, thing: Thing) -> None:
        broke = thing.harm(self.party.damage * hits(self.had))
        spared = braced(self.had) or blocked(self.had)
        if not spared and self.random.random() >= self.party.spared:
            self.lose_one()
        if self.over:
            return
        if broke:
            self._beat(thing)
        else:
            self.stall = self.party.grace

    def _beat(self, thing: Thing) -> None:
        self.ground.remove(thing)
        self.bumped = None
        self.score += thing.kind.worth
        self.beaten[thing.kind] += 1
        leaves = thing.kind.leaves
        if leaves and (leaves.chance >= 1 or self.random.random() < leaves.chance):
            self.ground.leave(thing.cell, leaves.pickup)

    # ----- the creatures -----

    def _move_creatures(self) -> None:
        sight: Sight | None = None  # the same for all that move this step
        for thing in self.ground.walkers(self.line.head):
            walk = thing.walk
            if walk is None or not walk.due(thing.kind.every):
                continue
            sight = sight or self._sight()
            cell = walk.aim(thing.cell, sight)
            if cell is None:
                continue
            if cell in self.line.cells:
                self._bitten(walk)
                if self.over:
                    return
                continue
            self.ground.move(thing, cell)
            if walk.takes:
                self.ground.take(cell)

    def _sight(self) -> Sight:
        return Sight(
            frozenset(self.line.cells),
            self.line.tail,
            self.ground.pickups(self.line.head),
            self.party.notice,
            lambda cell: self.ground.thing_at(cell) is not None,
            self.random,
            calm(self.had),
        )

    def _bitten(self, walk: Walk) -> None:
        if not blocked(self.had):
            self.lose_one()
        walk.bit(self.party.bite_rest)
