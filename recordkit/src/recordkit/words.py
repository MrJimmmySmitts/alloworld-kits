"""A record as the player reads it: a time, a score, a place, a date (no toolkit)."""

from __future__ import annotations

from datetime import datetime, tzinfo

from recordkit.entry import Entry
from recordkit.ranking import Ranking

NO_DATE = "earlier"
"""Shown for a game kept from before the records had dates."""


def clock_text(seconds: float) -> str:
    """Return a time played, such as ``1:05`` (``1:02:05`` past an hour)."""
    minutes, rest = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{rest:02d}"
    return f"{minutes}:{rest:02d}"


def value_text(entry: Entry, ranking: Ranking) -> str:
    """Return what ``entry`` is ranked by: its time, or its score."""
    return clock_text(entry.seconds) if ranking.timed else f"{entry.score:,}"


def place_text(place: int) -> str:
    """Return a place as it's said: ``1st``, ``2nd``, ``3rd``, ``4th`` ... ``11th``."""
    ending = "th" if 10 <= place % 100 <= 20 else _ENDINGS.get(place % 10, "th")
    return f"{place}{ending}"


_ENDINGS = {1: "st", 2: "nd", 3: "rd"}


def date_text(at: datetime | None, zone: tzinfo | None = None) -> str:
    """Return the day a game finished, in ``zone`` (the device's, by default)."""
    if at is None:
        return NO_DATE
    day = at.astimezone(zone)
    return f"{day.day} {day:%b %Y}"
