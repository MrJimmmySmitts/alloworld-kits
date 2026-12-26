"""A hand of cards goes through stages: bidding, say, then taking the kitty, then the tricks.

Each :class:`Stage` is a value that's never changed. It knows whose turn it is and everything they
may do, each a :class:`Choice`; the last choice of one stage leads to the next. So a whole hand is
one ``SeatedTurns[Stage]``, however many stages it has::

    hand = SeatedTurns[Stage](Auction(table, seats, ladder, first=1))
    hand.by(1, hand.now.choices()[0])

No toolkit.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, Self

from arcadekit.actions import Action
from arcadekit.seats import SeatedTurns
from cardkit.cards import Card
from cardkit.table import Spot, Table


class Stage:
    """One part of a hand: what's on its ``table``, and what may be done."""

    table: Table

    @property
    @abstractmethod
    def turn(self) -> int | None:
        """Return whose turn it is (``None``: it's over)."""

    @property
    def laid_open(self) -> frozenset[Spot]:
        """Return the piles everyone sees now, whoever's they are."""
        return frozenset()

    def on(self, table: Table) -> Self:
        """Return the same stage with other cards on the table."""
        return replace(self, table=table)  # type: ignore[type-var] # every stage is a dataclass

    def ruled_out(self, cards: Collection[Card]) -> Mapping[int, frozenset[Card]]:
        """Return which of ``cards`` each seat has shown it doesn't hold (none, unless it's said).

        It must come of what everyone's seen, never of the hands themselves.
        """
        del cards
        return {}

    @abstractmethod
    def choices(self) -> tuple[Choice, ...]:
        """Return everything the one whose turn it is may do."""

    def after(self, choice: Choice) -> Stage:
        """Return what comes of ``choice``: this stage gone on, or the next.

        Raises:
            ValueError: if it can't be done.
        """
        if self.turn is None or choice not in self.choices():
            raise ValueError(f"{choice} can't be done now")
        return self._made(self.turn, choice)

    @abstractmethod
    def _made(self, seat: int, choice: Any) -> Stage:
        """Return what comes of ``seat``'s ``choice``, one of those there are."""


@dataclass(frozen=True)
class Choice(Action[SeatedTurns[Any], Any]):
    """Something a player may do at a stage: a bid, cards put down, or a card played."""

    key: str = field(default="choice", kw_only=True)
    name: str = field(default="Choice", kw_only=True)

    def ready(self, by: SeatedTurns[Any]) -> bool:
        """Return whether the rules allow it now."""
        return self in by.now.choices()

    def land(self, by: SeatedTurns[Any]) -> None:
        """Do it."""
        by.play(by.now.after(self))
