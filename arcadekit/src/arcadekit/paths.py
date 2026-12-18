"""Ways round a grid of cells: shortest paths, stepping away, and line of sight (no toolkit).

A :class:`Grid` is a room's cells, some blocked. From any goal it counts the steps
from every open cell (:meth:`Grid.distances`, a breadth-first search, kept for the
next ask while the grid lasts); then :meth:`Grid.towards` is the neighbour a step
nearer the goal, and :meth:`Grid.away` a step farther. A step is to any of the eight
neighbours (four with ``diagonal=False``), never across a blocked cell's corner.
:meth:`Grid.sees` says whether a straight line between two spots crosses no blocked
cell.

A cell is ``(column, row)``; cell ``(c, r)`` covers ``c <= x < c + 1``, ``r <= y < r + 1``,
so a game whose tiles are a unit across can pass its positions straight in. A grid
is fixed: when a door opens, make a new one.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field

from arcadekit.vector import Vec

Cell = tuple[int, int]
STRAIGHT = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAGONAL = ((1, 1), (1, -1), (-1, 1), (-1, -1))
KEPT = 32
"""The most goals a grid keeps the distances from."""


def cell_of(spot: Vec) -> Cell:
    """Return the cell ``spot`` is in."""
    return math.floor(spot.x), math.floor(spot.y)


def centre(cell: Cell) -> Vec:
    """Return the middle of ``cell``."""
    return Vec(cell[0] + 0.5, cell[1] + 0.5)


@dataclass(eq=False)
class Grid:
    """A ``width`` by ``height`` grid of cells, the ``blocked`` ones walls."""

    width: int
    height: int
    blocked: frozenset[Cell]
    diagonal: bool = True
    _kept: dict[Cell, dict[Cell, int]] = field(default_factory=dict, repr=False)

    @classmethod
    def of(
        cls, width: int, height: int, blocked: Iterable[Cell], *, diagonal: bool = True
    ) -> Grid:
        """Return the grid with ``blocked`` cells (any iterable of them)."""
        return cls(width, height, frozenset(blocked), diagonal)

    def open(self, cell: Cell) -> bool:
        """Return whether ``cell`` is on the grid and not blocked."""
        column, row = cell
        return 0 <= column < self.width and 0 <= row < self.height and cell not in self.blocked

    def steps(self, cell: Cell) -> list[Cell]:
        """Return the open cells a step from ``cell``, straight first (none if it's blocked)."""
        if not self.open(cell):
            return []
        column, row = cell
        found = []
        for across, down in STRAIGHT + (DIAGONAL if self.diagonal else ()):
            to = (column + across, row + down)
            if not self.open(to):
                continue
            beside = self.open((column + across, row)) and self.open((column, row + down))
            if across and down and not beside:
                continue  # a blocked cell's corner in the way
            found.append(to)
        return found

    def distances(self, goal: Cell) -> dict[Cell, int]:
        """Return how many steps each cell that can reach ``goal`` is from it."""
        kept = self._kept.get(goal)
        if kept is not None:
            return kept
        found: dict[Cell, int] = {}
        if self.open(goal):
            found[goal] = 0
            waiting = deque([goal])
            while waiting:
                cell = waiting.popleft()
                for to in self.steps(cell):
                    if to not in found:
                        found[to] = found[cell] + 1
                        waiting.append(to)
        if len(self._kept) >= KEPT:
            self._kept.pop(next(iter(self._kept)))
        self._kept[goal] = found
        return found

    def towards(self, here: Cell, goal: Cell) -> Cell | None:
        """Return the neighbour of ``here`` a step nearer ``goal`` (``None``: there, or no way)."""
        field = self.distances(goal)
        steps = field.get(here)
        if not steps:
            return None
        for to in self.steps(here):
            if field.get(to, steps) < steps:
                return to
        return None  # (a field from distances always has one)

    def away(self, here: Cell, threat: Cell) -> Cell | None:
        """Return the neighbour of ``here`` farthest from ``threat`` and farther than here.

        ``None``: cornered (nothing farther), or ``threat`` can't reach here anyway.
        """
        field = self.distances(threat)
        steps = field.get(here)
        if steps is None:
            return None
        best = max(self.steps(here), key=lambda to: field.get(to, -1), default=None)
        if best is None or field.get(best, -1) <= steps:
            return None
        return best

    def path(self, start: Cell, goal: Cell) -> list[Cell]:
        """Return a shortest way from ``start`` (not itself) to ``goal`` (``[]``: none)."""
        cells = []
        here: Cell | None = start
        while here is not None and here != goal:
            here = self.towards(here, goal)
            if here is not None:
                cells.append(here)
        return cells if here == goal else []

    def sees(self, a: Vec, b: Vec) -> bool:
        """Return whether the straight line from ``a`` to ``b`` crosses no blocked cell."""
        return all(self.open(cell) for cell in crossed(a, b))


def crossed(a: Vec, b: Vec) -> list[Cell]:
    """Return every cell the straight line from ``a`` to ``b`` passes through, in order."""
    cell = cell_of(a)
    last = cell_of(b)
    cells = [cell]
    offset = b - a
    step_x = 1 if offset.x > 0 else -1
    step_y = 1 if offset.y > 0 else -1
    # how far along the line (0 to 1) the next column and row edges are, and each one on
    next_x = _first(a.x, offset.x)
    next_y = _first(a.y, offset.y)
    each_x = abs(1 / offset.x) if offset.x else math.inf
    each_y = abs(1 / offset.y) if offset.y else math.inf
    for _ in range(abs(last[0] - cell[0]) + abs(last[1] - cell[1])):
        if cell == last:
            break
        if next_x < next_y:
            cell = (cell[0] + step_x, cell[1])
            next_x += each_x
        elif next_y < next_x:
            cell = (cell[0], cell[1] + step_y)
            next_y += each_y
        else:  # through a corner: both cells beside it count
            cells.append((cell[0] + step_x, cell[1]))
            cells.append((cell[0], cell[1] + step_y))
            cell = (cell[0] + step_x, cell[1] + step_y)
            next_x += each_x
            next_y += each_y
        cells.append(cell)
    return cells


def _first(start: float, length: float) -> float:
    """Return how far along a line from ``start`` (``length`` long) it first meets a cell edge."""
    if length > 0:
        return (math.floor(start) + 1 - start) / length
    if length < 0:
        return (start - math.floor(start)) / -length if start != math.floor(start) else 0.0
    return math.inf
