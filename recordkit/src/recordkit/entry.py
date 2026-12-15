"""One finished game, as the records keep it: an :class:`Entry` (no toolkit).

An entry is everything a board needs to rank a game and show it, and nothing of
the game itself: its score, how long it lasted, whether it was won, when it
finished, and the name of who played (kept for a leaderboard one day; the
boards on the device don't show it). A game finished before its game kept
records has no date (``at`` is ``None``): it came from an old best score.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from savekit import check
from savekit.check import DamagedError

MOST_SCORE = 10**12  # far beyond any game's score
MOST_SECONDS = 10**7  # about four months of play
LONGEST_NAME = 40


def utc_now() -> datetime:
    """Return the time now, in UTC (when a game finished)."""
    return datetime.now(UTC)


@dataclass(frozen=True)
class Entry:
    """One finished game: its score, its time, whether it was won, when, and who played."""

    score: int
    seconds: float
    won: bool = False
    at: datetime | None = None  # when it finished, in UTC (None: before records were kept)
    name: str = ""  # who played, for a leaderboard; never shown on the device

    def to_dict(self) -> dict[str, Any]:
        """Return the entry as JSON can hold it."""
        data: dict[str, Any] = {
            "score": self.score,
            "seconds": round(self.seconds, 3),  # to the millisecond
            "won": self.won,
        }
        if self.at is not None:
            data["at"] = self.at.astimezone(UTC).isoformat(timespec="seconds")
        if self.name:
            data["name"] = self.name
        return data

    @classmethod
    def from_dict(cls, data: object) -> Entry:
        """Return the entry ``data`` holds, checked.

        Raises:
            DamagedError: if it isn't an entry, or a value is out of range.
        """
        if not isinstance(data, Mapping):
            raise DamagedError("a record isn't a table")
        seconds = data.get("seconds", 0)
        if isinstance(seconds, bool) or not isinstance(seconds, int | float):
            raise DamagedError("a record's time isn't a number")
        if not 0 <= seconds <= MOST_SECONDS:
            raise DamagedError(f"a record's time isn't from 0 to {MOST_SECONDS} seconds")
        won = data.get("won", False)
        if not isinstance(won, bool):
            raise DamagedError("a record's win isn't yes or no")
        return cls(
            score=check.whole(data.get("score", 0), "a record's score", MOST_SCORE),
            seconds=float(seconds),
            won=won,
            at=_when(data.get("at")),
            name=check.text(data.get("name", ""), "a record's name", LONGEST_NAME),
        )


def _when(value: object) -> datetime | None:
    if value is None:
        return None
    text = check.text(value, "a record's date", 40)
    try:
        at = datetime.fromisoformat(text)
    except ValueError:
        raise DamagedError(f"a record's date {text!r} isn't a date") from None
    if at.tzinfo is None:
        raise DamagedError(f"a record's date {text!r} has no time zone")
    return at.astimezone(UTC)
