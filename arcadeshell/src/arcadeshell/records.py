"""The record to beat, and the records shown after a game (no toolkit).

A game's records are recordkit boards: its top 10 at each variant (a size, a
mode), ranked by the fastest win for a game against the clock, else by score
(:attr:`~arcadeshell.spec.GameSpec.ranking`). The app keeps them (and may sync
them); a screen holds the board for the game it shows, its best is the record to
beat, and after a game that wins or places, the screen shows the board with the
new game marked (:func:`after_game`), any other variant's a pick away
(:func:`browsing`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import tzinfo

from recordkit.board import Board
from recordkit.entry import Entry
from recordkit.words import clock_text, date_text, place_text, value_text

NO_TIME = "–"
"""Shown as the best time before a game against the clock has been won."""


def record_text(board: Board, score: int) -> str:
    """Return the record to beat, counting the game on screen's ``score`` as it goes."""
    best = board.best
    if board.ranking.timed:
        return clock_text(best.seconds) if best is not None else NO_TIME
    return f"{max(best.score if best is not None else 0, score):,}"


def shows_after(entry: Entry, place: int | None) -> bool:
    """Return whether a finished game shows the records: a win always, else if it placed."""
    return entry.won or place is not None


@dataclass(frozen=True)
class Row:
    """One game on a board, as the records show it."""

    place: str  # "1st"
    value: str  # its time or score
    when: str  # the day it was played
    new: bool = False  # the game just played


@dataclass(frozen=True)
class Standings:
    """A board as the records show it: a heading, a row a game, and a note under them."""

    heading: str
    rows: tuple[Row, ...]
    note: str = ""


def _rows(board: Board, new: int | None, zone: tzinfo | None) -> tuple[Row, ...]:
    return tuple(
        Row(
            place_text(n),
            value_text(entry, board.ranking),
            date_text(entry.at, zone),
            new=n == new,
        )
        for n, entry in enumerate(board.entries, start=1)
    )


def after_game(
    board: Board, entry: Entry, place: int | None, zone: tzinfo | None = None
) -> Standings:
    """Return ``board`` after ``entry`` was played and placed at ``place`` (``None``: didn't)."""
    measure = "fastest" if board.ranking.timed else "best"
    if place == 1:
        heading = "New record!"
    elif place is not None:
        heading = f"Your {place_text(place)} {measure}"
    else:
        heading = "Won!"
    if entry.won and place is not None:
        heading = f"Won! {heading}"
    note = ""
    if place is None:
        note = f"This game: {value_text(entry, board.ranking)}, not in your top {board.size}"
    return Standings(heading, _rows(board, place, zone), note)


def browsing(board: Board, zone: tzinfo | None = None) -> Standings:
    """Return ``board`` as the records show it when picked to look at."""
    note = "" if board.entries else "No games here yet"
    return Standings(f"Your top {board.size}", _rows(board, None, zone), note)
