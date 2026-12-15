"""One board's best games, the top 10: a :class:`Board` (no toolkit).

A game keeps a board for each thing it ranks apart (a size of puzzle, a mode),
named by a key of the game's choosing. A board holds only the games that place,
best first, so it stays small however much is played; an app that keeps every
game played (and syncs them) can make a board from them at any time
(:meth:`Board.of`), and two boards made apart join into one (:meth:`Board.merged`).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Any

from recordkit.entry import Entry
from recordkit.ranking import Ranking
from savekit.check import DamagedError

TOP = 10
"""How many games a board keeps."""


@dataclass(frozen=True)
class Board:
    """A board's best games, best first, ranked by ``ranking``."""

    ranking: Ranking
    entries: tuple[Entry, ...] = ()
    size: int = TOP

    @classmethod
    def of(cls, entries: Iterable[Entry], ranking: Ranking, size: int = TOP) -> Board:
        """Return the board ``entries`` make: those that count, best first, the top ``size``."""
        ranked = sorted((e for e in entries if ranking.counts(e)), key=ranking.order)
        return cls(ranking, tuple(ranked[:size]), size)

    @property
    def best(self) -> Entry | None:
        """Return the best game on the board (``None`` while it's empty)."""
        return self.entries[0] if self.entries else None

    def place(self, entry: Entry) -> int | None:
        """Return where ``entry`` would place, from 1 (``None``: it wouldn't).

        A game level with one already on the board places after it.
        """
        if not self.ranking.counts(entry):
            return None
        place = 1 + sum(1 for e in self.entries if not self.ranking.beats(entry, e))
        return place if place <= self.size else None

    def with_entry(self, entry: Entry) -> tuple[Board, int | None]:
        """Return the board with ``entry`` added where it places, and the place (or ``None``)."""
        place = self.place(entry)
        if place is None:
            return self, None
        entries = (*self.entries[: place - 1], entry, *self.entries[place - 1 :])
        return replace(self, entries=entries[: self.size]), place

    def merged(self, other: Board) -> Board:
        """Return this board and ``other`` as one (a game on both counts once).

        For boards kept apart, such as on two devices, or one sent to a leaderboard.
        """
        seen = dict.fromkeys((*self.entries, *other.entries))
        return Board.of(seen, self.ranking, self.size)

    def to_dict(self) -> dict[str, Any]:
        """Return the board as JSON can hold it."""
        return {"ranking": self.ranking.value, "entries": [e.to_dict() for e in self.entries]}

    @classmethod
    def from_dict(cls, data: object, size: int = TOP) -> Board:
        """Return the board ``data`` holds, checked, ranked afresh.

        Raises:
            DamagedError: if it isn't a board of at most ``size`` games.
        """
        if not isinstance(data, dict):
            raise DamagedError("a board isn't a table")
        try:
            ranking = Ranking(data.get("ranking"))
        except ValueError:
            raise DamagedError(f"no ranking called {data.get('ranking')!r}") from None
        entries = data.get("entries", [])
        if not isinstance(entries, list) or len(entries) > size:
            raise DamagedError(f"a board's games aren't a list of at most {size}")
        return cls.of((Entry.from_dict(e) for e in entries), ranking, size)
