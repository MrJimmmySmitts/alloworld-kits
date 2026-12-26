"""Something long that goes from square to square: a :class:`Line` (no toolkit).

What makes it feel right to steer:

* **Turns are queued.** Two quick presses between moves (up, then left, to double back along the
  next row) are both kept, and made on the next two moves. A turn that changes nothing, or goes
  straight back into its own neck, is ignored.
* **The back moves first.** The head may go into the cell the back is leaving, unless it's growing:
  then the back stays put.

Its neck is read from its cells, not from the way it faces: one that ran into something faces the
way it bumped, but hasn't moved.
"""

from __future__ import annotations

from collections import deque

from arcadekit.paths import Cell
from trekkit.ways import Way


class Line:
    """A line of cells, the head first, going :attr:`way`."""

    def __init__(
        self, start: Cell, length: int, *, shown: int | None = None, queues: int = 2
    ) -> None:
        """Lay it out leftwards from ``start``, heading right, ``length`` long.

        Only ``shown`` of it (all of it, unless said) is there at first: it grows into the rest.
        ``queues`` turns are kept ahead of it at most.
        """
        x, y = start
        there = length if shown is None else max(min(length, shown), 1)
        self.cells: deque[Cell] = deque((x - i, y) for i in range(there))
        self.grow = length - there  # cells still to come
        self.way = Way.RIGHT
        self.turns: deque[Way] = deque()
        self.queues = queues

    @property
    def head(self) -> Cell:
        """Return its first cell."""
        return self.cells[0]

    @property
    def tail(self) -> Cell:
        """Return its last cell."""
        return self.cells[-1]

    @property
    def length(self) -> int:
        """Return how long it is, counting what's still to come."""
        return len(self.cells) + self.grow

    # ----- steering -----

    def into_neck(self, way: Way) -> bool:
        """Return whether ``way`` leads straight back into its neck."""
        return len(self.cells) > 1 and way.beyond(self.cells[0]) == self.cells[1]

    def face(self, way: Way) -> None:
        """Face ``way`` before it first sets off, unless that's straight back."""
        if way is not self.way.back:
            self.way = way

    def turn(self, way: Way) -> bool:
        """Queue a turn to ``way``; return whether it was one to keep."""
        last = self.turns[-1] if self.turns else self.way
        if way in {last, last.back} or len(self.turns) >= self.queues:
            return False
        if not self.turns and self.into_neck(way):
            return False
        self.turns.append(way)
        return True

    def drop_turns_back(self) -> None:
        """Drop the next turns if they'd lead into its neck.

        A turn queued after one that ran into something would follow a move that never happened (up
        into a boulder, then left: left is now the neck).
        """
        while self.turns and self.into_neck(self.turns[0]):
            self.turns.popleft()

    # ----- moving -----

    def next(self) -> Cell:
        """Make the next turn queued, if any; return the cell now ahead."""
        self.drop_turns_back()
        if self.turns:
            self.way = self.turns.popleft()
        return self.way.beyond(self.head)

    def tangles(self, cell: Cell) -> bool:
        """Return whether moving into ``cell`` runs it into itself."""
        return cell in self.cells and (self.grow > 0 or cell != self.tail)

    def advance(self, cell: Cell) -> None:
        """Move its head into ``cell``, the rest following (or growing)."""
        self.cells.appendleft(cell)
        if self.grow:
            self.grow -= 1
        else:
            self.cells.pop()

    def shorten(self) -> bool:
        """Take one off it, from what's still to come first; return ``False`` if none's left."""
        if self.grow:
            self.grow -= 1
        elif len(self.cells) > 1:
            self.cells.pop()
        else:
            return False
        return True
