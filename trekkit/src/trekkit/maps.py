"""Ground written out as maps: what each letter stands for, and reading one (no toolkit).

A map is a string for each row, from the top: each character a cell. A space is free, and so is the
rest of a short row; :attr:`Legend.start` is where the party's leader starts; any other is a kind's
mark or a pickup's. :func:`read` refuses a map that's wrong, so a mistake shows as soon as it's
read.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field

from arcadekit.paths import Cell
from trekkit.pickups import Pickup
from trekkit.things import Kind, Thing

FREE = " "
"""What stands for a cell with nothing in it."""

Rows = tuple[str, ...]


@dataclass(frozen=True)
class Legend:
    """What the letters on a game's maps stand for."""

    things: tuple[Kind, ...]
    pickups: tuple[Pickup, ...] = ()
    start: str = "S"
    kinds: dict[str, Kind] = field(init=False, repr=False, compare=False)
    foods: dict[str, Pickup] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        """Check that each has a letter of its own.

        Raises:
            ValueError: if a mark isn't one character, or stands for two things.
        """
        taken = {FREE, self.start}
        described: tuple[Kind | Pickup, ...] = (*self.things, *self.pickups)
        for one in described:
            if len(one.mark) != 1:
                raise ValueError(f"{one.name}: its mark is one character, not {one.mark!r}")
            if one.mark in taken:
                raise ValueError(f"{one.name}: {one.mark!r} already stands for something")
            taken.add(one.mark)
        object.__setattr__(self, "kinds", {kind.mark: kind for kind in self.things})
        object.__setattr__(self, "foods", {food.mark: food for food in self.pickups})


@dataclass(frozen=True)
class MapRead:
    """A map, read: its things, its pickups and where the leader starts, if it says."""

    things: tuple[Thing, ...]
    pickups: dict[Cell, Pickup]
    start: Cell | None


def read(rows: Rows, size: int, legend: Legend, origin: Cell = (0, 0)) -> MapRead:
    """Read a map ``size`` cells each way whose top left cell is ``origin``.

    Raises:
        ValueError: if it's the wrong size, has a letter that stands for nothing, or more than one
            start.
    """
    if len(rows) != size:
        raise ValueError(f"{len(rows)} rows, not {size}")
    starts: list[Cell] = []
    things: list[Thing] = []
    pickups: dict[Cell, Pickup] = {}
    for y, row in enumerate(rows):
        if len(row) > size:
            raise ValueError(f"row {y} is longer than {size}")
        for x, mark in enumerate(row):
            cell = (origin[0] + x, origin[1] + y)
            if mark == legend.start:
                starts.append(cell)
            elif mark in legend.foods:
                pickups[cell] = legend.foods[mark]
            elif mark in legend.kinds:
                things.append(Thing(legend.kinds[mark], cell))
            elif mark != FREE:
                raise ValueError(f"{mark!r} at ({x}, {y}) stands for nothing")
    if len(starts) > 1:
        raise ValueError(f"{len(starts)} starts, not 1")
    return MapRead(tuple(things), pickups, starts[0] if starts else None)


def padded(size: int, *rows: str) -> Rows:
    """Return ``rows`` with free rows after them, ``size`` in all."""
    return rows + ("",) * (size - len(rows))


def joined(blocked: Collection[Cell], size: int) -> bool:
    """Return whether a map with ``blocked`` cells joins its neighbours, no cell of it cut off.

    Its edge must be all open; then reaching every open cell from a corner is reaching each from
    any neighbour.
    """
    last = size - 1
    if any(x in {0, last} or y in {0, last} for x, y in blocked):
        return False
    seen, edge = {*blocked, (0, 0)}, [(0, 0)]
    while edge:  # only whether, never how far: it's asked of every clump of every area made
        x, y = edge.pop()
        for cell in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
            if 0 <= cell[0] <= last and 0 <= cell[1] <= last and cell not in seen:
                seen.add(cell)
                edge.append(cell)
    return len(seen) == size * size
