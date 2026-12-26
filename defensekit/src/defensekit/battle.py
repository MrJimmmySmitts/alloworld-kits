"""The fight, step by step: a :class:`Battle` of towers against a horde on its road (no toolkit).

It holds the foes on the road, the towers on the field, the traps lying about and whatever's in
flight, and moves them all on together (:meth:`Battle.step`), returning the foes who got through.
What's beaten pays: a coin a layer, or more near a tower that ``pays`` better; the coin and the
layers wait until the game takes them (:meth:`Battle.takings`).

* A tower does what its kind ``does`` when it's ready, and there's any point: then it waits as long
  as its numbers say. With none, it looks again a moment later.
* Whatever it does, it's done by a :class:`~defensekit.working.Working`: the tower as an action
  sees it, with the foe it aims at, those round it, and the battle to strike them in.
* Everything that hurts a foe goes through :meth:`Battle.strike`. A strike has a kind of harm
  (``"fire"``), and a :class:`~defensekit.foes.Rank` may shrug some off; a hotter flame is another
  kind of harm.
* Anything that :class:`Flies` can be put in the air (:attr:`Battle.flying`), and anything only
  seen shown for a moment (:attr:`Battle.flashes`).
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Generic, NamedTuple, Protocol, TypeVar

from arcadekit.core import steps
from arcadekit.entities import in_reach, nearest
from arcadekit.flashes import Flashes
from arcadekit.vector import Vec
from defensekit.aiding import aid
from defensekit.foes import Foe, Horde, Ladder
from defensekit.placing import Area, Blocked, blocked
from defensekit.stats import Stats
from defensekit.towers import Kind, Tower
from defensekit.track import Track
from defensekit.traps import Trap
from defensekit.working import Working

LOOK_AGAIN = 6
"""Steps a tower with nothing to do waits before it looks again."""

S = TypeVar("S", bound=Stats)


class Flies(Protocol):
    """Something in the air: a fireball, a stone, an arrow."""

    def fly(self, battle: Battle[Any]) -> bool:
        """Go on a step, striking what it meets in ``battle``; return whether it's spent."""


@dataclass(frozen=True)
class Field:
    """Where a battle is fought: the road, the ground each side of it, and what's there already."""

    track: Track
    area: Area
    road: float = 1.0  # how wide the road is
    stands: tuple[tuple[Vec, float], ...] = ()  # what no tower may stand on: spots, and radii


class Takings(NamedTuple):
    """What beating foes has brought in."""

    coin: int = 0
    layers: int = 0


class Battle(Generic[S]):
    """The foes on the road, the towers on the field, and all that's between them."""

    def __init__(self, field: Field, ladder: Ladder, rng: random.Random) -> None:
        """Start with nobody on ``field``, the game's ``rng`` for what's left to chance."""
        self.field = field
        self.horde = Horde(field.track, ladder)
        self.random = rng
        self.towers: list[Tower[S]] = []
        self.flying: list[Flies] = []
        self.traps: list[Trap] = []
        self.flashes = Flashes()
        self.ticks = 0
        self._coin = 0
        self._layers = 0
        self._placed = 0

    @property
    def track(self) -> Track:
        """Return the road."""
        return self.field.track

    # ----- the towers -----

    def blocked(self, kind: Kind[S], spot: Vec) -> Blocked | None:
        """Return what's in the way of a tower of ``kind`` at ``spot`` (``None``: nothing)."""
        others = [(tower.position, tower.radius) for tower in self.towers]
        return blocked(
            spot, kind.radius, field=self.field.area, roads=[self.track],
            road_width=self.field.road, others=[*others, *self.field.stands],
        )  # fmt: skip

    def place(self, kind: Kind[S], spot: Vec) -> Tower[S]:
        """Stand a tower of ``kind`` at ``spot`` (:meth:`blocked` says whether it may)."""
        self._placed += 1
        tower = Tower(kind, spot, self._placed)
        self.towers.append(tower)
        aid(self.towers)
        return tower

    def upgrade(self, tower: Tower[S], path: int) -> None:
        """Buy ``tower``'s next tier on ``path`` (its price is the caller's to take)."""
        tower.buy(path)
        aid(self.towers)

    def remove(self, tower: Tower[S]) -> None:
        """Take ``tower`` off the field, with its traps."""
        self.towers.remove(tower)
        self.traps = [trap for trap in self.traps if trap.by is not tower]
        aid(self.towers)

    def tower_at(self, spot: Vec, slack: float = 0.0) -> Tower[S] | None:
        """Return the tower at ``spot``, or within ``slack`` of it (``None``: there's none)."""
        return nearest(in_reach(self.towers, spot, slack), spot)

    # ----- a step -----

    def step(self, *, fighting: bool = True) -> list[Foe]:
        """Move it all on a step (the towers only if ``fighting``); return who got through."""
        self.ticks += 1
        self.flashes.tick()
        through = self.horde.step()
        if fighting:
            for tower in self.towers:
                self._turn(tower)
        flown = [thing for thing in tuple(self.flying) if thing.fly(self)]
        if flown:
            self.flying = [thing for thing in self.flying if thing not in flown]
        spent = [trap for trap in tuple(self.traps) if trap.step(self)]
        if spent:
            self.traps = [trap for trap in self.traps if trap not in spent]
        return through

    def _turn(self, tower: Tower[S]) -> None:
        if tower.waiting > 0:
            tower.waiting -= 1
            return
        does, by = tower.kind.does, Working(self, tower)
        if does is None or not does.ready(by):
            tower.waiting = LOOK_AGAIN
            return
        does.land(by)
        tower.waiting = steps(tower.stats.wait * does.load.wait)

    def calm(self) -> None:
        """Clear the air and the road, once a wave's held."""
        self.flying.clear()
        self.traps.clear()

    # ----- hurting them -----

    def strike(
        self, foe: Foe, damage: int, *, by: Tower[Any] | None = None, harm: str = ""
    ) -> int:
        """Hit ``foe`` for ``damage``, with a kind of ``harm``; return the layers beaten."""
        if harm in foe.rank.shrugs:
            return 0
        spot = foe.position
        beaten = self.horde.hit(foe, damage).beaten
        if beaten:
            self._coin += beaten * self._pay(spot)
            self._layers += beaten
            if by is not None:
                by.beaten += beaten
        return beaten

    def _pay(self, spot: Vec) -> int:
        """Return what a layer beaten at ``spot`` pays: the best of the towers near it."""
        near = (t.stats.pays for t in self.towers
                if t.stats.pays != 1 and (spot - t.position).length <= t.stats.reach)  # fmt: skip
        return max(near, default=1)

    def takings(self) -> Takings:
        """Return what's come in since this was last asked, and start again."""
        taken = Takings(self._coin, self._layers)
        self._coin = self._layers = 0
        return taken

    # ----- traps -----

    def lay(self, trap: Trap, most: int = 0) -> None:
        """Leave ``trap`` on the road; past ``most`` of its tower's (0: any), the oldest goes."""
        if most and trap.by is not None:
            its = [other for other in self.traps if other.by is trap.by]
            gone = its[: max(len(its) + 1 - most, 0)]
            self.traps = [other for other in self.traps if other not in gone]
        self.traps.append(trap)
