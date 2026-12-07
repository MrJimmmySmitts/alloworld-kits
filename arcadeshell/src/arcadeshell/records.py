"""The record to beat, and how long a game took (no toolkit).

A game's record is its best score, or, for a game against the clock, its
fastest win. An app keeps the records (and may sync them); a screen holds a
:class:`Records` for the game it shows, and moves it on as games finish.
"""

from __future__ import annotations

from dataclasses import dataclass

NO_TIME = "–"
"""Shown as the best time before a game against the clock has been won."""


def clock_text(seconds: float) -> str:
    """Return a time played, such as ``1:05``."""
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}:{rest:02d}"


@dataclass
class Records:
    """A game's best score, and its fastest win (``None`` before one)."""

    best: int = 0
    fastest: float | None = None

    def text(self, *, timed: bool, score: int) -> str:
        """Return the record to beat, counting the game on screen's ``score`` as it goes."""
        if timed:
            return clock_text(self.fastest) if self.fastest is not None else NO_TIME
        return f"{max(self.best, score):,}"

    def note(self, score: int, seconds: float, *, won: bool) -> None:
        """Count a finished game: its score, and its time if it was won."""
        self.best = max(self.best, score)
        if won and (self.fastest is None or seconds < self.fastest):
            self.fastest = seconds
