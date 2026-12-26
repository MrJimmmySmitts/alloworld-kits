"""Where a trek's things and pickups are: the :class:`Ground`, and a :class:`Field` (no toolkit).

What's asked of the ground is by cell, or by what's near one, so a small field and an endless world
answer the same questions.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence

from arcadekit.paths import Cell
from trekkit.pickups import Pickup
from trekkit.things import Kind, Thing

EDGE = Kind(" ", "Edge")
"""What's all round a walled field."""


class Ground(ABC):
    """What a trek asks of where it is."""

    @abstractmethod
    def thing_at(self, cell: Cell) -> Thing | None:
        """Return the thing at ``cell``, if any."""

    @abstractmethod
    def put(self, thing: Thing) -> None:
        """Put ``thing`` where it says it is."""

    @abstractmethod
    def remove(self, thing: Thing) -> None:
        """Take ``thing`` away."""

    def move(self, thing: Thing, cell: Cell) -> None:
        """Move ``thing`` to ``cell``."""
        self.remove(thing)
        thing.cell = cell
        self.put(thing)

    @abstractmethod
    def walkers(self, near: Cell) -> Sequence[Thing]:
        """Return the things that get about ``near`` there, in an order that holds."""

    @abstractmethod
    def pickup_at(self, cell: Cell) -> Pickup | None:
        """Return the pickup at ``cell``, if any."""

    @abstractmethod
    def leave(self, cell: Cell, pickup: Pickup) -> None:
        """Leave ``pickup`` at ``cell``."""

    @abstractmethod
    def take(self, cell: Cell) -> None:
        """Take away what's to be picked up at ``cell``."""

    @abstractmethod
    def pickups(self, near: Cell) -> tuple[Cell, ...]:
        """Return the cells with pickups ``near`` there, in an order that holds."""

    @abstractmethod
    def over(
        self, corner: Cell, columns: int, rows: int
    ) -> tuple[list[Thing], list[tuple[Cell, Pickup]]]:
        """Return the things and pickups in a box, its top left at ``corner``, by cell."""


def by_row(cell: Cell) -> tuple[int, int]:
    """Return what sorts cells a row at a time, as they're read."""
    return cell[1], cell[0]


def boxed(
    things: Iterable[Thing],
    pickups: Iterable[tuple[Cell, Pickup]],
    corner: Cell,
    columns: int,
    rows: int,
) -> tuple[list[Thing], list[tuple[Cell, Pickup]]]:
    """Return those of ``things`` and ``pickups`` in a box, its top left at ``corner``, by cell."""
    left, top = corner

    def inside(cell: Cell) -> bool:
        return left <= cell[0] < left + columns and top <= cell[1] < top + rows

    return (
        sorted((thing for thing in things if inside(thing.cell)), key=lambda thing: thing.cell),
        sorted((one for one in pickups if inside(one[0])), key=lambda one: one[0]),
    )


class Field(Ground):
    """One field: ``size`` across and down with an edge round it, or open every way."""

    def __init__(self, things: Iterable[Thing] = (), size: tuple[int, int] | None = None) -> None:
        """Start with ``things`` on it."""
        self.size = size
        self._things = {thing.cell: thing for thing in things}
        self._pickups: dict[Cell, Pickup] = {}

    def thing_at(self, cell: Cell) -> Thing | None:
        """Return the thing at ``cell``: past the edge, more of the edge."""
        if self.size is not None:
            across, down = self.size
            if not (0 <= cell[0] < across and 0 <= cell[1] < down):
                return Thing(EDGE, cell)
        return self._things.get(cell)

    def put(self, thing: Thing) -> None:
        """Put ``thing`` where it says it is."""
        self._things[thing.cell] = thing

    def remove(self, thing: Thing) -> None:
        """Take ``thing`` away."""
        self._things.pop(thing.cell, None)

    def walkers(self, near: Cell) -> Sequence[Thing]:
        """Return all that get about, wherever they are."""
        del near
        found = [thing for thing in self._things.values() if thing.walk is not None]
        return sorted(found, key=lambda thing: by_row(thing.cell))

    def pickup_at(self, cell: Cell) -> Pickup | None:
        """Return the pickup at ``cell``, if any."""
        return self._pickups.get(cell)

    def leave(self, cell: Cell, pickup: Pickup) -> None:
        """Leave ``pickup`` at ``cell``."""
        self._pickups[cell] = pickup

    def take(self, cell: Cell) -> None:
        """Take away what's to be picked up at ``cell``."""
        self._pickups.pop(cell, None)

    def pickups(self, near: Cell) -> tuple[Cell, ...]:
        """Return every cell with a pickup."""
        del near
        return tuple(sorted(self._pickups, key=by_row))

    def over(
        self, corner: Cell, columns: int, rows: int
    ) -> tuple[list[Thing], list[tuple[Cell, Pickup]]]:
        """Return the things and pickups in a box, its top left at ``corner``, by cell."""
        return boxed(self._things.values(), self._pickups.items(), corner, columns, rows)
