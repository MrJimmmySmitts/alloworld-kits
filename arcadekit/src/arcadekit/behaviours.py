"""Where entities go next: wander, pace, patrol, chase, flee, and noticing a target (no toolkit).

A :class:`Behaviour` answers one question a step, :meth:`Behaviour.aim`: where to head
for now (a spot, or ``None`` to stand still), given where the entity is and what it
can know (:class:`World`: the room's :class:`~arcadekit.paths.Grid`, the target,
the game's seeded randomness). It goes cell by cell round the walls, so any of them
works for a game on a grid as well as one where enemies move freely:
:meth:`Behaviour.steer` turns the spot into a step's movement for any
:class:`~arcadekit.entities.Entity`, at its speed. A game makes its own by inheriting from it.

A game on squares, where things jump from one to the next, can say so:
``Behaviour[Cell, Sight]`` answers with a square, given what that game's own ``Sight`` knows,
and is asked only when a move is due. Said nothing, it's ``Behaviour[Vec, World]``, as here.

* :class:`Wander` roams from cell to cell, at random, rarely doubling back.
* :class:`Pace` walks straight until something's in the way, then turns back (or right,
  to follow the walls round).
* :class:`Patrol` walks a route of spots in turn, round again or back along it.
* :class:`Chase` heads for the target by the shortest way round the walls, all the way or
  till it's near enough.
* :class:`Flee` heads away from it.
* :class:`Hunter` sets one of those (its ``idle``) about its business until its
  :class:`Senses` notice the target; then it chases, keeping its distance if told to
  (and backing off from one that comes too close), and once the target is lost,
  goes to where it was last seen before giving up.

Behaviours keep their own state (where they're headed, what they've seen), so each
enemy needs its own. Everything is counted in the game's steps and drawn from its
seeded randomness, so a game replays exactly.
"""

from __future__ import annotations

import random
from abc import abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Generic

from arcadekit.core import steps
from arcadekit.element import Element
from arcadekit.entities import Entity
from arcadekit.paths import Cell, Grid, cell_of, centre
from arcadekit.vector import Vec

ARRIVED = 0.05
"""How near a spot (in units) counts as there."""


@dataclass
class World:
    """What an enemy can know this step: the room, the target (``None``: none), the dice."""

    grid: Grid
    target: Vec | None
    rng: random.Random


if TYPE_CHECKING:  # (a default is only typing's from Python 3.13: the type checker has its own)
    from typing_extensions import TypeVar

    Place = TypeVar("Place", default=Vec)
    Known = TypeVar("Known", default=World)
else:
    from typing import TypeVar

    Place = TypeVar("Place")
    Known = TypeVar("Known")


class Behaviour(Element, Generic[Place, Known]):
    """Where an entity heads for: a ``Place``, by what's ``Known`` (a spot, by a World)."""

    @abstractmethod
    def aim(self, here: Place, world: Known) -> Place | None:
        """Return the place to head for from ``here`` (``None``: stand still)."""

    def steer(self: Behaviour[Vec, World], entity: Entity, world: World, speed: float) -> Vec:
        """Return ``entity``'s movement this step, at ``speed`` units a step at most."""
        return velocity(entity.position, self.aim(entity.position, world), speed)


def velocity(here: Vec, spot: Vec | None, speed: float) -> Vec:
    """Return a step's movement from ``here`` towards ``spot`` at ``speed`` units a step.

    It never overshoots: a spot nearer than ``speed`` is reached in this step.
    """
    if spot is None:
        return Vec()
    offset = spot - here
    if offset.length == 0:
        return Vec()
    return offset.normalised() * min(speed, offset.length)


def _arrived(here: Vec, spot: Vec) -> bool:
    return (spot - here).length <= ARRIVED


def _beside(here: Cell, to: Cell) -> bool:
    """Return whether ``to`` is ``here`` or one of its eight neighbours."""
    return abs(here[0] - to[0]) <= 1 and abs(here[1] - to[1]) <= 1


@dataclass
class Wander(Behaviour):
    """Roam a cell at a time, at random, doubling back only when there's nothing else.

    On reaching each cell there's a ``rest_chance`` of standing for ``rest`` seconds.
    """

    rest: float = 0.0
    rest_chance: float = 0.0
    heading: Cell | None = None
    left: Cell | None = None  # the cell it last set off from
    resting: int = 0  # steps left to stand

    def aim(self, here: Vec, world: World) -> Vec | None:
        """Head for the cell picked, or pick the next one on getting there."""
        if self.resting:
            self.resting -= 1
            return None
        grid = world.grid
        cell = cell_of(here)
        if self.heading is not None:
            if _beside(cell, self.heading) and grid.open(self.heading):
                spot = centre(self.heading)
                if not _arrived(here, spot):
                    return spot
                self.heading = None
                if self.rest_chance and world.rng.random() < self.rest_chance:
                    self.resting = steps(self.rest)
                    return None
            else:
                self.heading = None  # knocked off its way: pick again from here
        choices = [to for to in grid.steps(cell) if to != self.left]
        if not choices and self.left is not None and grid.open(self.left):
            choices = [self.left]
        if not choices:
            return None
        self.left, self.heading = cell, world.rng.choice(choices)
        return centre(self.heading)


class Turn(Enum):
    """Which way a :class:`Pace` turns when something's in the way."""

    BACK = "back"  # turn round
    RIGHT = "right"  # turn right (then left, then back): it follows the walls round


@dataclass
class Pace(Behaviour):
    """Walk straight along ``way`` (a cell step, such as ``(1, 0)``); turn when blocked."""

    way: Cell = (1, 0)
    turn: Turn = Turn.BACK
    heading: Cell | None = None

    def aim(self, here: Vec, world: World) -> Vec | None:
        """Head on along its way, turning at anything in the way."""
        cell = cell_of(here)
        if self.heading is not None and _beside(cell, self.heading):
            spot = centre(self.heading)
            if not _arrived(here, spot):
                return spot
        x, y = self.way
        if self.turn is Turn.BACK:
            ways = [(x, y), (-x, -y)]
        else:
            ways = [(x, y), (-y, x), (y, -x), (-x, -y)]
        for way in ways:
            to = (cell[0] + way[0], cell[1] + way[1])
            if world.grid.open(to):
                self.way, self.heading = way, to
                return centre(to)
        self.heading = None
        return None


@dataclass
class Patrol(Behaviour):
    """Walk ``route`` (spots) in turn, the shortest way between them.

    At the end it goes round again (``loop``) or back along the route.
    """

    route: Sequence[Vec]
    loop: bool = True
    next: int = 0
    onward: bool = True  # along the route (or back along it)

    def aim(self, here: Vec, world: World) -> Vec | None:
        """Head for the next spot on the route, by way of the cells between."""
        if not self.route:
            return None
        if _arrived(here, self.route[self.next]):
            self._advance()
        goal = self.route[self.next]
        return _by_way_of(here, goal, world.grid)

    def _advance(self) -> None:
        last = len(self.route) - 1
        if self.loop:
            self.next = (self.next + 1) % len(self.route)
            return
        if last == 0:
            return
        if self.next == (last if self.onward else 0):
            self.onward = not self.onward
        self.next += 1 if self.onward else -1


def _by_way_of(here: Vec, goal: Vec, grid: Grid) -> Vec | None:
    """Return the next cell's middle on the way to ``goal``, or ``goal`` once in its cell.

    ``None``: there's no way there.
    """
    cell, last = cell_of(here), cell_of(goal)
    if cell == last:
        return goal
    to = grid.towards(cell, last)
    return None if to is None else centre(to)


@dataclass
class Chase(Behaviour):
    """Head for the target by the shortest way round the walls.

    From the next cell over, with nothing in between, it goes straight at it (farther
    off, a straight line could snag a wide body on a wall's corner). With ``keep`` above 0,
    it stands once it's that near: to keep by a friend, say.
    """

    keep: float = 0.0

    def aim(self, here: Vec, world: World) -> Vec | None:
        """Head for the target (stand still if there's none, or no way to it)."""
        target = world.target
        if target is None or (self.keep > 0 and (target - here).length <= self.keep):
            return None
        if _beside(cell_of(here), cell_of(target)) and world.grid.sees(here, target):
            return target
        return _by_way_of(here, target, world.grid)


@dataclass
class Flee(Behaviour):
    """Head away from the target, round the walls, until cornered."""

    def aim(self, here: Vec, world: World) -> Vec | None:
        """Head for the neighbouring cell farthest from the target."""
        if world.target is None:
            return None
        to = world.grid.away(cell_of(here), cell_of(world.target))
        return None if to is None else centre(to)


@dataclass(frozen=True)
class Senses:
    """How an enemy notices a target, and how long it remembers one lost.

    It notices one within ``sight`` units with nothing blocking the line between (or
    anything in range, ``through_walls``); once lost, it's remembered for ``memory``
    seconds.
    """

    sight: float
    through_walls: bool = False
    memory: float = 2.0

    def notice(self, here: Vec, target: Vec | None, grid: Grid) -> bool:
        """Return whether a target at ``target`` is noticed from ``here``."""
        if target is None or (target - here).length > self.sight:
            return False
        return self.through_walls or grid.sees(here, target)


class Mood(Enum):
    """What a :class:`Hunter` is up to (a game can show it: a ``!`` over its head)."""

    IDLE = "idle"  # about its own business
    HUNTING = "hunting"  # it has the target in its senses
    SEARCHING = "searching"  # it lost the target, and goes to where it was last seen


@dataclass
class Hunter(Behaviour):
    """Go about ``idle`` until ``senses`` notice the target; then chase it.

    With ``keep`` above 0, it stops that far off while the target's in sight (to
    shoot, say); with ``back_off`` above 0 too, it backs away, round the walls, from a
    target that comes nearer than that (until cornered). Losing the target, it
    searches where it was last seen for ``senses.memory`` seconds, then goes back to
    being idle.
    """

    idle: Behaviour
    senses: Senses
    keep: float = 0.0
    back_off: float = 0.0
    mood: Mood = Mood.IDLE
    last_seen: Vec | None = None
    forgetting: int = 0  # steps of searching left
    _chase: Chase = field(default_factory=Chase)
    _flee: Flee = field(default_factory=Flee)

    def aim(self, here: Vec, world: World) -> Vec | None:
        """Chase what it notices, search where it was lost, or else go about its business."""
        target = world.target
        if target is not None and self.senses.notice(here, target, world.grid):
            self.mood, self.last_seen = Mood.HUNTING, target
            self.forgetting = steps(self.senses.memory)
            apart = (target - here).length
            if self.back_off > 0 and apart < self.back_off:
                return self._flee.aim(here, world)
            if self.keep > 0 and apart <= self.keep:
                return None
            return self._chase.aim(here, world)
        if self.last_seen is not None and self.forgetting > 0:
            self.mood = Mood.SEARCHING
            self.forgetting -= 1
            spot = _by_way_of(here, self.last_seen, world.grid)
            if spot is not None and not _arrived(here, self.last_seen):
                return spot
        self.mood, self.last_seen, self.forgetting = Mood.IDLE, None, 0
        return self.idle.aim(here, world)
