"""Ground made up by chance, from a recipe (no toolkit).

A :class:`Recipe` says what an area holds: :class:`Clumps` of something that blocks the way, then
each :class:`Scatter` of one thing and each :class:`Cast` of creatures, in order. How much of each
there is goes by the area's **ring**, how far out it is, so a game gets harder further out::

    Recipe(
        Clumps(BOULDER, Amount(0, 1, most=3, least=0), extra=1),
        (
            Scatter(CACHE, extra=1),                               # one or two
            Scatter(BREAD, Amount(3, -1, every=2)),                # fewer, two rings at a time
            Scatter(TONIC, first=2, chance=0.2),                   # from the second ring
            Cast(((WOLF, 1), (GOBLIN, 3)), Amount(0, 1, every=3, least=0), extra=1, most=3),
        ),
    )

:func:`made` writes out a map from it with the randomness it's given, so the same seed makes the
same ground. Clumps never touch the edge, and one that would cut any cell off is taken back.
"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random

from arcadekit.goals import ONCE, Amount
from arcadekit.paths import Cell
from trekkit.maps import FREE, Rows, joined
from trekkit.pickups import Pickup
from trekkit.things import Kind

NONE = Amount(0, least=0)
"""None for certain: only the ``extra`` there may be."""


def _many(count: Amount, extra: int, ring: int, random: Random) -> int:
    """Return how many ring ``ring`` has (the start, ring 0, is an amount's first stage)."""
    surely = count.at(ring + 1)
    return surely + random.randrange(extra + 1) if extra else surely


@dataclass(frozen=True)
class Clumps:
    """Short lines of one kind, some with a bend, that break up the open."""

    kind: Kind
    count: Amount = ONCE
    extra: int = 0  # up to this many more, by chance
    shortest: int = 2
    longest: int = 5
    bends: float = 0.3  # the chance one has a cell more off its end, the other way


@dataclass(frozen=True)
class Scatter:
    """Some of one thing or pickup, anywhere free."""

    what: Kind | Pickup
    count: Amount = ONCE
    extra: int = 0  # up to this many more, by chance
    first: int = 1  # the first ring it's found in
    chance: float = 1.0  # that an area has any


@dataclass(frozen=True)
class Cast:
    """Some creatures, each any of those found this far out."""

    who: tuple[tuple[Kind, int], ...]  # each with the first ring it's found in
    count: Amount = ONCE
    extra: int = 0  # up to this many more, by chance
    most: int | None = None  # in all


@dataclass(frozen=True)
class Recipe:
    """What a made-up area holds."""

    clumps: Clumps | None = None
    holds: tuple[Scatter | Cast, ...] = ()

    @property
    def marks(self) -> set[str]:
        """Return every mark it may write."""
        found = {self.clumps.kind.mark} if self.clumps else set()
        for part in self.holds:
            whats = [part.what] if isinstance(part, Scatter) else [kind for kind, _ in part.who]
            found |= {what.mark for what in whats}
        return found


def made(recipe: Recipe, size: int, ring: int, random: Random) -> Rows:
    """Return the map of an area ``size`` cells each way in ``ring``, made to ``recipe``."""
    grid = [[FREE] * size for _ in range(size)]
    if recipe.clumps:
        blocked: set[Cell] = set()
        for _ in range(_many(recipe.clumps.count, recipe.clumps.extra, ring, random)):
            clump = _clump(recipe.clumps, size, random)
            if not blocked & clump and joined(blocked | clump, size):
                blocked |= clump
        for x, y in blocked:
            grid[y][x] = recipe.clumps.kind.mark
    for part in recipe.holds:
        if isinstance(part, Cast):
            _cast(part, grid, ring, random)
        elif ring >= part.first and (part.chance >= 1 or random.random() < part.chance):
            _scatter(grid, part.what.mark, _many(part.count, part.extra, ring, random), random)
    return tuple("".join(row).rstrip() for row in grid)


def _clump(clumps: Clumps, size: int, random: Random) -> set[Cell]:
    """Return the cells of a line inside the edge (a bend may reach it)."""
    length = random.randint(clumps.shortest, clumps.longest)
    across = random.random() < 0.5
    x = random.randrange(1, size - 1 - (length if across else 0))
    y = random.randrange(1, size - 1 - (0 if across else length))
    cells = [(x + i, y) if across else (x, y + i) for i in range(length)]
    if random.random() < clumps.bends:
        last_x, last_y = cells[-1]
        cells.append((last_x, last_y + 1) if across else (last_x + 1, last_y))
    return set(cells)


def _cast(cast: Cast, grid: list[list[str]], ring: int, random: Random) -> None:
    found = [kind for kind, first in cast.who if ring >= first]
    many = _many(cast.count, cast.extra, ring, random)
    if not found:
        return
    for _ in range(many if cast.most is None else min(many, cast.most)):
        _scatter(grid, random.choice(found).mark, 1, random)


def _scatter(grid: list[list[str]], mark: str, count: int, random: Random) -> None:
    free = [(x, y) for y, row in enumerate(grid) for x, one in enumerate(row) if one == FREE]
    for x, y in random.sample(free, min(count, len(free))):
        grid[y][x] = mark
