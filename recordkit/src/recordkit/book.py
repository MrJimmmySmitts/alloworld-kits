"""Every board a game keeps, as its save holds them: a :class:`RecordBook` (no toolkit).

A game on its own keeps its records in its save: a book of boards, each under
its key (a size, a mode, the two joined). The book is read with the rest of the
save and checked as it is (anything wrong raises savekit's ``DamagedError``, so
the save is put aside whole).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from recordkit.board import Board
from recordkit.entry import Entry
from recordkit.ranking import Ranking
from savekit import check
from savekit.check import DamagedError

MOST_BOARDS = 128  # far more than any game's sizes and modes together
LONGEST_KEY = 64


@dataclass
class RecordBook:
    """A game's boards, by key."""

    boards: dict[str, Board] = field(default_factory=dict)

    def board(self, key: str, ranking: Ranking) -> Board:
        """Return the board at ``key``, ranked by ``ranking`` (an empty one before any game)."""
        found = self.boards.get(key)
        if found is None:
            return Board(ranking)
        return found if found.ranking is ranking else Board.of(found.entries, ranking)

    def note(self, key: str, entry: Entry, ranking: Ranking) -> int | None:
        """Add ``entry`` to the board at ``key``; return its place (``None``: it didn't place)."""
        board, place = self.board(key, ranking).with_entry(entry)
        if place is not None:
            self.boards[key] = board
        return place

    def to_dict(self) -> dict[str, Any]:
        """Return the book as JSON can hold it."""
        return {key: board.to_dict() for key, board in self.boards.items()}

    @classmethod
    def from_dict(cls, data: object) -> RecordBook:
        """Return the book ``data`` holds (``None``: an empty one), checked.

        Raises:
            DamagedError: if it isn't a table of at most :data:`MOST_BOARDS` boards.
        """
        if data is None:
            return cls()
        if not isinstance(data, dict) or len(data) > MOST_BOARDS:
            raise DamagedError(f"the records aren't a table of at most {MOST_BOARDS} boards")
        return cls(
            {
                check.text(key, "a board's key", LONGEST_KEY): Board.from_dict(board)
                for key, board in data.items()
            }
        )
