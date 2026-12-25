"""Players round a table: :class:`Seats`, their sides, and whose turn it is (no toolkit).

A seat is a number, from 0, going round the way play does. Partners are on a side: with two sides
of four seats, each sits opposite their own::

    PAIRS = Seats(4, sides=2)
    PAIRS.mates(0)                 # (2,)
    PAIRS.after(3)                 # 0
    PAIRS.round(1, out={3})        # (1, 2, 0): one of them's sitting this out

A game whose state says whose ``turn`` it is plays in :class:`SeatedTurns`, which lets nobody
else move.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, Protocol, Self, TypeVar

from arcadekit.actions import Action
from arcadekit.turns import Turns


@dataclass(frozen=True)
class Seats:
    """How many players there are, and how many sides they're on (0: each for themselves)."""

    count: int
    sides: int = 0

    def __post_init__(self) -> None:
        """Refuse a table nobody could sit at.

        Raises:
            ValueError: if there's nobody, or the sides wouldn't be even.
        """
        if self.count < 1 or self.sides < 0 or (self.sides and self.count % self.sides):
            raise ValueError(f"{self.count} seats don't make {self.sides} sides")

    @property
    def all(self) -> range:
        """Return every seat."""
        return range(self.count)

    @property
    def each_side(self) -> range:
        """Return every side: as many as there are seats, if each is for themselves."""
        return range(self.sides or self.count)

    def round(self, first: int, out: Collection[int] = ()) -> tuple[int, ...]:
        """Return the seats in the order they play from ``first``, but for those sitting ``out``.

        Raises:
            ValueError: if there's no such seat as ``first``.
        """
        if first not in self.all:
            raise ValueError(f"no seat {first} of {self.count}")
        seats = ((first + step) % self.count for step in self.all)
        return tuple(seat for seat in seats if seat not in out)

    def after(self, seat: int, out: Collection[int] = ()) -> int:
        """Return who's next after ``seat``: itself, if everyone else is sitting ``out``.

        Raises:
            ValueError: if there's no such seat, or everyone's out.
        """
        order = self.round(seat, out)
        if not order:
            raise ValueError("everyone's sitting out")
        return next((other for other in order if other != seat), seat)

    def side(self, seat: int) -> int:
        """Return which side ``seat`` is on: its own number, if each is for themselves."""
        return seat % len(self.each_side)

    def members(self, side: int) -> tuple[int, ...]:
        """Return the seats on ``side``."""
        return tuple(seat for seat in self.all if self.side(seat) == side)

    def mates(self, seat: int) -> tuple[int, ...]:
        """Return the others on ``seat``'s side."""
        return tuple(other for other in self.members(self.side(seat)) if other != seat)

    def rivals(self, seat: int) -> tuple[int, ...]:
        """Return those on any other side, in the order they play after ``seat``."""
        return tuple(other for other in self.round(seat) if self.side(other) != self.side(seat))


class HasTurn(Protocol):
    """A game's state that says whose turn it is."""

    @property
    def turn(self) -> int | None:
        """Return the seat to play (``None``: nobody, it's over)."""


H = TypeVar("H", bound=HasTurn)


class SeatedTurns(Turns[H]):
    """Turns taken by players in seats: only the one whose turn it is can do anything."""

    def by(self, seat: int, action: Action[Self, Any]) -> bool:
        """Have ``seat`` do ``action``, if it's their turn and can be; return whether it was."""
        return self.now.turn == seat and self.do(action)
