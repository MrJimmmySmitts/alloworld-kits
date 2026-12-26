"""Any game of a line steered from square to square: a :class:`FileGame` (no toolkit).

It waits for the first arrow, which also says which way it sets off, then moves a cell once in
every :attr:`~FileGame.pace` steps. A game says how fast it goes, what stops it, and what
reaching a cell leads to::

    class Worm(FileGame):
        pace = 12

        def stops(self, cell):
            return not (0 <= cell[0] < 20 and 0 <= cell[1] < 20) and self.fall(cell, "wall")

        def reached(self, cell):
            self.score += 1
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from arcadekit.core import ArcadeGame, Control, Phase
from arcadekit.paths import Cell
from trekkit.line import Line
from trekkit.ways import ARROWS, Way
from trekkit.worn import PLAIN, Worn

ITSELF = "self"
"""What a line that ran into itself fell to."""


@dataclass(frozen=True)
class Fall:
    """How a game ended: the cell its head was going into, and what it met there."""

    cell: Cell
    into: str


class FileGame(ArcadeGame, ABC):
    """A game of a :class:`~trekkit.line.Line`."""

    def __init__(self, seed: int, line: Line) -> None:
        """Start a game of ``line``, waiting for the first arrow."""
        super().__init__(seed)
        self.line = line
        self.fell: Fall | None = None  # how it ended
        self.since_move = 0
        self.worn: Worn = PLAIN  # what it's dressed in

    # ----- what a game says -----

    @property
    @abstractmethod
    def pace(self) -> int:
        """Return how many steps pass between moves, now."""

    def stops(self, cell: Cell) -> bool:
        """Do what running into ``cell`` does, if anything's there; return whether it stops it."""
        del cell
        return False

    @abstractmethod
    def reached(self, cell: Cell) -> None:
        """Do what the head coming to ``cell`` does."""

    # ----- input -----

    def pressed(self, control: Control) -> None:
        """Queue a turn, or set off on the first."""
        way = ARROWS.get(control)
        if way is None:
            return
        if self.phase is Phase.READY:
            self.line.face(way)
            self.start()
            return
        self.steered(way)

    def steered(self, way: Way) -> None:
        """Do what pressing the arrow ``way`` does once it's going."""
        self.line.turn(way)

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """Set off the way it faces, on a click or tap (turns are the arrows')."""
        del x, y, alt
        self.start()

    # ----- the rules -----

    def update(self) -> None:
        """Move once enough steps have passed."""
        self.since_move += 1
        if self.since_move >= self.pace:
            self.move()

    def move(self) -> None:
        """Move a cell on: into it, or into what's there."""
        self.since_move = 0
        cell = self.line.next()
        if self.stops(cell):
            return
        if self.line.tangles(cell):
            self.fall(cell, ITSELF)
            return
        self.line.advance(cell)
        self.reached(cell)

    def fall(self, cell: Cell, into: str) -> bool:
        """End the game, its head having met ``into`` at ``cell``; return ``True``."""
        self.fell = Fall(cell, into)
        self.end()
        return True
