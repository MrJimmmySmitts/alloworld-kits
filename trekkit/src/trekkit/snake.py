"""The classic: a line on a walled field, eating one thing after another (no toolkit).

It starts short in the middle, grows a cell with each thing it eats, and quickens every few. The
walls and itself end it; so does filling every cell, which wins.
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.paths import Cell
from trekkit.filing import FileGame
from trekkit.line import Line

WALL = "wall"
"""What a line that ran into the edge fell to."""


@dataclass(frozen=True)
class Classic:
    """A field ``columns`` by ``rows``, and how fast the line on it goes."""

    columns: int = 24
    rows: int = 16
    length: int = 3  # to start with
    slowest: int = 15  # steps between moves at first
    fastest: int = 6
    quickens: int = 4  # a step quicker for each so many eaten


class SnakeGame(FileGame):
    """One game of it. The score is what's been eaten."""

    def __init__(self, seed: int, field: Classic) -> None:
        """Start in the middle of ``field``, heading right."""
        middle = (field.columns // 2, field.rows // 2)
        super().__init__(seed, Line(middle, field.length))
        self.field = field
        self.width, self.height = float(field.columns), float(field.rows)
        self.food: Cell | None = None
        self._place_food()

    @property
    def pace(self) -> int:
        """Return the steps between moves: fewer the more it's eaten."""
        return max(self.field.slowest - self.score // self.field.quickens, self.field.fastest)

    def stops(self, cell: Cell) -> bool:
        """Fall at the walls; grow at once into the food."""
        if not (0 <= cell[0] < self.field.columns and 0 <= cell[1] < self.field.rows):
            return self.fall(cell, WALL)
        if cell == self.food:
            self.line.grow += 1
        return False

    def reached(self, cell: Cell) -> None:
        """Score the food there, and put out some more."""
        if cell == self.food:
            self.score += 1
            self._place_food()

    def _place_food(self) -> None:
        taken = set(self.line.cells)
        cells = ((x, y) for y in range(self.field.rows) for x in range(self.field.columns))
        free = [cell for cell in cells if cell not in taken]
        if free:
            self.food = self.random.choice(free)
            return
        self.food = None
        self.won = True
        self.end()
