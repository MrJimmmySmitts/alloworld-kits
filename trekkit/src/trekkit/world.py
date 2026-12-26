"""An endless world as a game has left it: every area found so far, changed (no toolkit).

An area is made the first time anything looks at it, then kept, so what changes in it (a crate
broken, a loaf eaten, a wolf moved) stays changed. Something that walks into another area is that
area's from then on. Only what's within :attr:`World.near` areas of the party gets about.
"""

from __future__ import annotations

from collections.abc import Sequence

from arcadekit.paths import Cell
from trekkit.ground import Ground, boxed, by_row
from trekkit.land import START, Area, Maker, Place
from trekkit.pickups import Pickup
from trekkit.things import Thing


class World(Ground):
    """The areas found in a game with ``seed``, each as it is now."""

    def __init__(self, seed: int, size: int, maker: Maker, near: int = 2) -> None:
        """Start one of areas ``size`` cells each way, made by ``maker`` (a land's ``area``)."""
        self.seed = seed
        self.size = size
        self.maker = maker
        self.near = near
        self.areas: dict[Place, Area] = {}

    @property
    def start(self) -> Cell:
        """Return where the leader starts: where the first area says, or its middle."""
        return self.area(START).start or (self.size // 2, self.size // 2)

    # ----- the areas -----

    def place_of(self, cell: Cell) -> Place:
        """Return the place of the area ``cell`` is in."""
        return cell[0] // self.size, cell[1] // self.size

    def area(self, place: Place) -> Area:
        """Return the area at ``place``, making it the first time."""
        found = self.areas.get(place)
        if found is None:
            found = self.areas[place] = self.maker(self.seed, place)
        return found

    def area_at(self, cell: Cell) -> Area:
        """Return the area ``cell`` is in."""
        return self.area(self.place_of(cell))

    def around(self, cell: Cell) -> list[Area]:
        """Return the areas near ``cell``, making any that aren't yet."""
        across, down = self.place_of(cell)
        reach = range(-self.near, self.near + 1)
        return [self.area((across + dx, down + dy)) for dy in reach for dx in reach]

    def found_over(self, corner: Cell, columns: int, rows: int) -> list[Area]:
        """Return the areas found already under a box with its top left at ``corner``."""
        left, top = self.place_of(corner)
        right, bottom = self.place_of((corner[0] + columns - 1, corner[1] + rows - 1))
        places = [(x, y) for y in range(top, bottom + 1) for x in range(left, right + 1)]
        return [self.areas[place] for place in places if place in self.areas]

    # ----- what's there -----

    def thing_at(self, cell: Cell) -> Thing | None:
        """Return the thing at ``cell``, if any."""
        return self.area_at(cell).things.get(cell)

    def put(self, thing: Thing) -> None:
        """Put ``thing`` where it says it is, in whichever area that's in."""
        self.area_at(thing.cell).things[thing.cell] = thing

    def remove(self, thing: Thing) -> None:
        """Take ``thing`` away."""
        self.area_at(thing.cell).things.pop(thing.cell, None)

    def walkers(self, near: Cell) -> Sequence[Thing]:
        """Return the things that get about in the areas near ``near``."""
        things = (thing for area in self.around(near) for thing in area.things.values())
        found = [thing for thing in things if thing.walk is not None]
        return sorted(found, key=lambda thing: by_row(thing.cell))

    def pickup_at(self, cell: Cell) -> Pickup | None:
        """Return the pickup at ``cell``, if any."""
        return self.area_at(cell).pickups.get(cell)

    def leave(self, cell: Cell, pickup: Pickup) -> None:
        """Leave ``pickup`` at ``cell``."""
        self.area_at(cell).pickups[cell] = pickup

    def take(self, cell: Cell) -> None:
        """Take away what's to be picked up at ``cell``: it doesn't grow back."""
        self.area_at(cell).pickups.pop(cell, None)

    def pickups(self, near: Cell) -> tuple[Cell, ...]:
        """Return the cells with pickups in the areas near ``near``."""
        found = [cell for area in self.around(near) for cell in area.pickups]
        return tuple(sorted(found, key=by_row))

    def over(
        self, corner: Cell, columns: int, rows: int
    ) -> tuple[list[Thing], list[tuple[Cell, Pickup]]]:
        """Return the things and pickups found already in a box at ``corner``, by cell."""
        areas = self.found_over(corner, columns, rows)
        things = (thing for area in areas for thing in area.things.values())
        pickups = (one for area in areas for one in area.pickups.items())
        return boxed(things, pickups, corner, columns, rows)
