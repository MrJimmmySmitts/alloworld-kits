"""What makes one finished game better than another: a :class:`Ranking` (no toolkit).

A game against the clock (a puzzle) ranks its wins by time, fastest first; a
game for points ranks every game by score, highest first, and a game with no
points doesn't place. Two games level on time or score keep the order they were
played in, so a later game never pushes an equal one down.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum

from recordkit.entry import Entry

_LONG_AGO = datetime.min.replace(tzinfo=UTC)  # a game with no date: before any with one


class Ranking(Enum):
    """How a board ranks its games."""

    FASTEST = "fastest"  # wins only, the quickest first
    HIGHEST = "highest"  # any game that scored, the most points first

    @property
    def timed(self) -> bool:
        """Return whether the board is ranked by time (its records are times, not scores)."""
        return self is Ranking.FASTEST

    def counts(self, entry: Entry) -> bool:
        """Return whether ``entry`` can place on a board ranked this way."""
        return entry.won if self is Ranking.FASTEST else entry.score > 0

    def order(self, entry: Entry) -> tuple[float, datetime]:
        """Return ``entry``'s place in the ranking, to sort by: the best first."""
        first = entry.seconds if self is Ranking.FASTEST else -entry.score
        return first, entry.at or _LONG_AGO

    def beats(self, entry: Entry, other: Entry) -> bool:
        """Return whether ``entry`` is strictly better than ``other`` (a tie isn't)."""
        if self is Ranking.FASTEST:
            return entry.seconds < other.seconds
        return entry.score > other.score
