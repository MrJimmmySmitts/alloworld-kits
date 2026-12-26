"""An endless land, described: what every area of it is (no toolkit).

A land goes on every way in square areas. The one at (0, 0) is where a party starts, by its own
map; any other is made up from the :class:`~trekkit.recipes.Recipe`, or now and then is a handmade
:class:`Landmark`. Each is made from the game's seed and its own place, with randomness of its own,
so it comes out the same whichever way a party comes at it, and the game's own randomness is left
alone.

An area's **ring** is how many areas out it is: the larger of across and down.

A :class:`Land` checks itself when it's made: each map reads, every edge is open, nothing is cut
off, and what's locked in a landmark needs no key from anywhere else (:func:`openable`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from random import Random

from arcadekit.paths import Cell, Grid
from trekkit.maps import Legend, MapRead, Rows, joined, read
from trekkit.pickups import Pickup
from trekkit.recipes import Recipe, made
from trekkit.things import Thing
from trekkit.ways import Way

Place = tuple[int, int]
"""Where an area is: (across, down), in areas from the start."""
START: Place = (0, 0)


@dataclass
class Area:
    """One area as it is now: its things and pickups by cell, and where a party starts in it."""

    place: Place
    things: dict[Cell, Thing] = field(default_factory=dict)
    pickups: dict[Cell, Pickup] = field(default_factory=dict)
    start: Cell | None = None


Maker = Callable[[int, Place], Area]
"""Makes an area, from a game's seed and the area's place."""


@dataclass(frozen=True)
class Landmark:
    """A handmade area: its name, the first ring it's found in, and its map."""

    name: str
    first: int
    rows: Rows


def ring_of(place: Place) -> int:
    """Return how many areas out ``place`` is."""
    return max(abs(place[0]), abs(place[1]))


@dataclass(frozen=True)
class Land:
    """What every area is, ``size`` cells each way."""

    size: int
    legend: Legend
    start: Rows
    recipe: Recipe
    landmarks: tuple[Landmark, ...] = ()
    chance: float = 0.12  # that an area far enough out is a landmark

    def __post_init__(self) -> None:
        """Check it.

        Raises:
            ValueError: if a map doesn't read, shuts a cell or a neighbour off, or can't be
                opened; if the start has no start; or if the recipe doesn't fit.
        """
        if self._checked("the start", self.start).start is None:
            raise ValueError(f"the start has no {self.legend.start!r}")
        for landmark in self.landmarks:
            if not openable(self._checked(landmark.name, landmark.rows), self.size):
                raise ValueError(f"{landmark.name}: its keys don't open all that's worth opening")
        unknown = self.recipe.marks - {*self.legend.kinds, *self.legend.foods}
        if unknown:
            raise ValueError(f"the recipe has {sorted(unknown)}, which the legend hasn't")
        clumps = self.recipe.clumps
        if clumps and not 1 <= clumps.shortest <= clumps.longest <= self.size - 3:
            raise ValueError(f"clumps are 1 to {self.size - 3} long here")

    def _checked(self, name: str, rows: Rows) -> MapRead:
        try:
            found = read(rows, self.size, self.legend)
        except ValueError as wrong:
            raise ValueError(f"{name}: {wrong}") from wrong
        if not joined([thing.cell for thing in found.things if _bars(thing)], self.size):
            raise ValueError(f"{name}: something's cut off, or its edge isn't open")
        return found

    def landmark(self, seed: int, place: Place) -> Landmark | None:
        """Return the landmark the area at ``place`` is, in a game with ``seed``, if it is one."""
        ring = ring_of(place)
        found = [landmark for landmark in self.landmarks if ring >= landmark.first]
        if not found or place == START:
            return None
        random = Random(f"{seed}:{place}:landmark")  # noqa: S311 - a game, seeded to repeat
        return random.choice(found) if random.random() < self.chance else None

    def rows(self, seed: int, place: Place) -> Rows:
        """Return the map of the area at ``place``."""
        if place == START:
            return self.start
        landmark = self.landmark(seed, place)
        if landmark is not None:
            return landmark.rows
        random = Random(f"{seed}:{place}")  # noqa: S311 - a game, seeded to repeat
        return made(self.recipe, self.size, ring_of(place), random)

    def area(self, seed: int, place: Place) -> Area:
        """Return the area at ``place`` as a game with ``seed`` first finds it."""
        origin = (place[0] * self.size, place[1] * self.size)
        found = read(self.rows(seed, place), self.size, self.legend, origin)
        if place != START:
            random = Random(f"{seed}:{place}:ways")  # noqa: S311 - a game, seeded to repeat
            for thing in found.things:
                if thing.walk is not None:
                    thing.walk.way = random.choice(tuple(Way))
        things = {thing.cell: thing for thing in found.things}
        return Area(place, things, found.pickups, found.start)


def _bars(thing: Thing) -> bool:
    """Return whether there's never a way through ``thing``."""
    return thing.kind.solid and thing.kind.health is None and not thing.kind.locked


def openable(found: MapRead, size: int) -> bool:
    """Return whether everything on a map worth opening can be opened with the keys there.

    That's coming in from the edge, and spending the keys well. Anything that breaks can be got
    past; a lock with nothing in it (a gate) is only a way through.
    """
    bars = {thing.cell for thing in found.things if _bars(thing)}
    keys = {thing.cell: thing.kind.keys for thing in found.things if thing.kind.keys}
    locks = {thing.cell: thing.kind for thing in found.things if thing.kind.locked}
    wanted = {cell for cell, kind in locks.items() if kind.worth or kind.leaves}
    tried: set[frozenset[Cell]] = set()
    waiting: list[frozenset[Cell]] = [frozenset()]  # what's been opened so far, each way
    while waiting:
        opened = waiting.pop()
        if wanted <= opened:
            return True
        if opened in tried:
            continue
        tried.add(opened)
        shut = locks.keys() - opened
        reached = Grid.of(size, size, bars | shut, diagonal=False).distances((0, 0))
        if sum(many for cell, many in keys.items() if cell in reached) > len(opened):
            beside = [lock for lock in shut if any(way.beyond(lock) in reached for way in Way)]
            waiting += [opened | {lock} for lock in beside]
    return False
