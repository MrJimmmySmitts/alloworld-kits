"""A floor of rooms joined by doors, and a crawl through it, room by room (no toolkit).

* A :class:`Floor` is its rooms' places on a grid (each with a ``kind``: ``"start"``,
  ``"boss"``, ``"treasure"``, or the game's own), and where the crawl starts. Rooms side
  by side are joined by a door. :meth:`Floor.line` lays rooms in a row, left to right;
  :meth:`Floor.grown` grows a floor from the start at random, the way roguelites lay out
  their floors: no room beside more than one other as it's added, so the floor branches
  into dead ends, the farthest of them the boss's and another the treasure's.
* A :class:`Crawl` is a player's way through it: the room they're in, the rooms seen
  and cleared, and which doors are open. A room's doors are shut until it's cleared;
  then :meth:`Crawl.go` through one moves to the room beyond. A room's kind can be
  chosen as the crawl goes (:meth:`Crawl.choose`), the way some roguelites let the
  player pick what's behind the next door; :func:`offer` picks a few different kinds
  to offer, by weight.
* :func:`doorways` places a room's doors in the middle of its walls, a cell or two
  wide, and :func:`arrival` is where someone coming through one stands.

A room's own walls, enemies and things are the game's (a Tiled map, say); this is only
the floor plan, and so it serves a game of any look. All of it is drawn from the
game's seeded randomness, so a floor is the same for the same seed.
"""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum

from arcadekit.paths import Cell
from arcadekit.vector import Vec

START, BOSS, TREASURE, ROOM = "start", "boss", "treasure", "room"
"""The kinds of room :meth:`Floor.grown` lays out (any other kind is the game's)."""


class Side(Enum):
    """A side of a room, and the way across the floor it leads."""

    LEFT = (-1, 0)
    RIGHT = (1, 0)
    UP = (0, -1)
    DOWN = (0, 1)

    @property
    def opposite(self) -> Side:
        """Return the side across the room."""
        x, y = self.value
        return Side((-x, -y))

    def beyond(self, cell: Cell) -> Cell:
        """Return the place on the floor past this side of the room at ``cell``."""
        return cell[0] + self.value[0], cell[1] + self.value[1]


@dataclass(frozen=True)
class Floor:
    """Rooms at places on a grid, each of a kind, and the place the crawl starts."""

    rooms: Mapping[Cell, str]
    start: Cell

    @classmethod
    def line(cls, count: int) -> Floor:
        """Return ``count`` rooms in a row, left to right: the start first, the boss's last."""
        if count < 1:
            raise ValueError("a floor needs a room")
        rooms = {(x, 0): ROOM for x in range(count)}
        rooms[(0, 0)] = START
        if count > 1:
            rooms[(count - 1, 0)] = BOSS
        return cls(rooms, (0, 0))

    @classmethod
    def grown(cls, rng: random.Random, count: int, *, tries: int = 100) -> Floor:
        """Return a floor of ``count`` rooms grown from the start at random.

        Each room added sits beside just one room already there, so the floor branches
        rather than clumps. The dead end farthest from the start is the boss's, the
        next farthest the treasure's. It tries again (up to ``tries`` times) if a floor
        comes out without the dead ends it needs.

        Raises:
            ValueError: if no floor of ``count`` rooms came out in ``tries`` tries.
        """
        if count < 1:
            raise ValueError("a floor needs a room")
        for _ in range(tries):
            places = _grow(rng, count)
            if places is None:
                continue
            rooms = dict.fromkeys(places, ROOM)
            rooms[(0, 0)] = START
            if count == 1:
                return cls(rooms, (0, 0))
            floor = cls(rooms, (0, 0))
            ends = sorted(floor.dead_ends(), key=floor.steps_from_start().__getitem__)
            if len(ends) < (2 if count > 2 else 1):
                continue
            rooms[ends[-1]] = BOSS
            if count > 2:
                rooms[ends[-2]] = TREASURE
            return cls(rooms, (0, 0))
        raise ValueError(f"no floor of {count} rooms grew in {tries} tries")

    def kind(self, cell: Cell) -> str:
        """Return the kind of room at ``cell``."""
        return self.rooms[cell]

    def sides(self, cell: Cell) -> list[Side]:
        """Return the sides of the room at ``cell`` with a room beyond: its doors."""
        return [side for side in Side if side.beyond(cell) in self.rooms]

    def dead_ends(self) -> list[Cell]:
        """Return the rooms (but the start) with only one door."""
        return [cell for cell in self.rooms if cell != self.start and len(self.sides(cell)) == 1]

    def steps_from_start(self) -> dict[Cell, int]:
        """Return how many doors each room is from the start."""
        found = {self.start: 0}
        waiting = deque([self.start])
        while waiting:
            cell = waiting.popleft()
            for side in self.sides(cell):
                beyond = side.beyond(cell)
                if beyond not in found:
                    found[beyond] = found[cell] + 1
                    waiting.append(beyond)
        return found


def _grow(rng: random.Random, count: int) -> set[Cell] | None:
    """Return ``count`` places grown out from (0, 0), each beside just one before.

    ``None``: it got stuck (every way out would have joined two rooms).
    """
    places = {(0, 0)}
    for _ in range(count * 50):
        if len(places) >= count:
            return places
        beyond = rng.choice(list(Side)).beyond(rng.choice(sorted(places)))
        if beyond in places or sum(side.beyond(beyond) in places for side in Side) > 1:
            continue  # taken, or it would join two rooms: a loop, not a branch
        places.add(beyond)
    return places if len(places) >= count else None


@dataclass
class Crawl:
    """A way through ``floor``: the room it's in, and the rooms seen and cleared."""

    floor: Floor
    here: Cell = (0, 0)
    seen: set[Cell] = field(default_factory=set)
    cleared: set[Cell] = field(default_factory=set)
    chosen: dict[Cell, str] = field(default_factory=dict)  # kinds chosen as it went

    def __post_init__(self) -> None:
        """Start in the floor's start room (unless told otherwise), seeing it."""
        if self.here not in self.floor.rooms:
            raise ValueError(f"no room at {self.here}")
        self.seen.add(self.here)

    @classmethod
    def of(cls, floor: Floor) -> Crawl:
        """Return a crawl starting in ``floor``'s start room."""
        return cls(floor, floor.start)

    @property
    def kind(self) -> str:
        """Return the kind of room it's in."""
        return self.kind_of(self.here)

    def kind_of(self, cell: Cell) -> str:
        """Return the kind of room at ``cell``: as chosen, or else as the floor has it."""
        return self.chosen.get(cell) or self.floor.kind(cell)

    def choose(self, cell: Cell, kind: str) -> None:
        """Make the room at ``cell`` of ``kind`` (one not yet entered: what's behind a door).

        Raises:
            ValueError: if there's no room there, or it's been seen.
        """
        if cell not in self.floor.rooms:
            raise ValueError(f"no room at {cell}")
        if cell in self.seen:
            raise ValueError(f"the room at {cell} has been seen: too late to choose it")
        self.chosen[cell] = kind

    @property
    def is_cleared(self) -> bool:
        """Return whether the room it's in is cleared."""
        return self.here in self.cleared

    @property
    def done(self) -> bool:
        """Return whether every room on the floor is cleared."""
        return self.cleared >= set(self.floor.rooms)

    def clear(self) -> None:
        """Mark the room it's in cleared: its doors open."""
        self.cleared.add(self.here)

    def doors(self) -> dict[Side, bool]:
        """Return the room's doors, and whether each is open (it is once the room's cleared)."""
        return dict.fromkeys(self.floor.sides(self.here), self.is_cleared)

    def go(self, side: Side) -> Cell:
        """Go through the door on ``side`` into the room beyond; return where it now is.

        Raises:
            ValueError: if there's no door there, or it's shut.
        """
        if not self.doors().get(side, False):
            raise ValueError(f"no open door on the {side.name.lower()}")
        self.here = side.beyond(self.here)
        self.seen.add(self.here)
        return self.here


def offer(rng: random.Random, weights: Mapping[str, int], count: int) -> list[str]:
    """Return up to ``count`` different kinds, picked by weight from ``weights``.

    (Those with no weight are never picked; fewer than ``count`` kinds, all of them, in
    the order picked.)
    """
    left: Sequence[str] = sorted(kind for kind, weight in weights.items() if weight > 0)
    picked: list[str] = []
    while left and len(picked) < count:
        kind = rng.choices(left, weights=[weights[each] for each in left])[0]
        picked.append(kind)
        left = [each for each in left if each != kind]
    return picked


@dataclass(frozen=True)
class Doorway:
    """A door in a room's wall: its side, and the wall cells it takes the place of."""

    side: Side
    cells: frozenset[Cell]


def doorways(width: int, height: int) -> dict[Side, Doorway]:
    """Return the doorways of a ``width`` by ``height`` room whose walls are its outer cells.

    Each is in the middle of its wall: one cell wide on a wall an odd number of cells
    long, two on an even one.
    """

    def middle(length: int) -> list[int]:
        half = length // 2
        return [half] if length % 2 else [half - 1, half]

    return {
        Side.LEFT: Doorway(Side.LEFT, frozenset((0, y) for y in middle(height))),
        Side.RIGHT: Doorway(Side.RIGHT, frozenset((width - 1, y) for y in middle(height))),
        Side.UP: Doorway(Side.UP, frozenset((x, 0) for x in middle(width))),
        Side.DOWN: Doorway(Side.DOWN, frozenset((x, height - 1) for x in middle(width))),
    }


def arrival(width: int, height: int, side: Side) -> Vec:
    """Return where someone coming in through the door on ``side`` stands: just inside it."""
    cells = doorways(width, height)[side].cells
    x = sum(column for column, _row in cells) / len(cells) + 0.5
    y = sum(row for _column, row in cells) / len(cells) + 0.5
    inward = side.opposite.value
    return Vec(x + inward[0], y + inward[1])


def through(position: Vec, doors: Mapping[Side, Doorway]) -> Side | None:
    """Return the side whose doorway ``position`` is in (``None``: none of them)."""
    cell = (int(position.x // 1), int(position.y // 1))
    for side, doorway in doors.items():
        if cell in doorway.cells:
            return side
    return None
