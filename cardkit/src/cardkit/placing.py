"""What may go on a pile, and what lifts off it: a :class:`PileRule`, and the usual ones.

A kind of pile is described by the rules on it, not written: every one of them must agree to
cards going there, and the fewest any allows is how many lift together. A column of Klondike's
is ``(Builds(alternates), Starts(KING), LiftsRun(alternates))``, and its waste
``(Closed(), Lifts(1))``. A game with a rule of its own adds a class with one method.
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.rules import Rule
from cardkit.cards import Card, Suit
from cardkit.runs import Goes, alternates, run_length
from cardkit.table import Spot, Table


class PileRule(Rule):
    """A rule on a kind of pile: alone, any cards go there, and all that are face up lift."""

    __slots__ = ()

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return whether ``cards`` (the lowest first) may go on the pile at ``spot``."""
        del table, spot, cards
        return True

    def most(self, table: Table, spot: Spot) -> int:
        """Return how many cards, at most, lift together off the pile at ``spot``."""
        return len(table[spot].cards) - table[spot].down


# ----- what goes on -----


@dataclass(frozen=True, slots=True)
class Builds(PileRule):
    """A card goes on the top one if it ``goes`` on it (an empty pile takes any)."""

    goes: Goes = alternates

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return whether the lowest of them goes on the top one there."""
        top = table[spot].top
        return top is None or self.goes(top, cards[0])


@dataclass(frozen=True, slots=True)
class Starts(PileRule):
    """An empty pile takes only a card of ``rank``."""

    rank: int

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return whether there's a card there, or the lowest of them starts one."""
        return bool(table[spot]) or cards[0].rank == self.rank


@dataclass(frozen=True, slots=True)
class OwnSuit(PileRule):
    """Each pile is for a suit: the first for the first of ``suits``, and so on, round again."""

    suits: tuple[Suit, ...]

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return whether the lowest of them is of the pile's suit."""
        del table
        return cards[0].suit is self.suits[spot.number % len(self.suits)]


@dataclass(frozen=True, slots=True)
class Takes(PileRule):
    """No more than ``count`` cards go there at once."""

    count: int

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return whether there are few enough."""
        del table, spot
        return len(cards) <= self.count


@dataclass(frozen=True, slots=True)
class Holds(PileRule):
    """The pile has room for ``count`` cards."""

    count: int

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return whether they fit."""
        return len(table[spot]) + len(cards) <= self.count


@dataclass(frozen=True, slots=True)
class OneByOne(PileRule):
    """Cards move one at a time, so no more go at once than there's room to set down on the way.

    That's one more than the empty ``cells``, doubled for each empty pile of its own kind they
    could pass through.
    """

    cells: str = "cell"

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return whether there's room to have moved them one by one."""
        if len(cards) == 1:
            return True
        through = sum(empty != spot for empty in table.empty(spot.kind))
        return len(cards) <= (len(table.empty(self.cells)) + 1) << through


@dataclass(frozen=True, slots=True)
class Closed(PileRule):
    """The player puts nothing there."""

    def takes(self, table: Table, spot: Spot, cards: tuple[Card, ...]) -> bool:
        """Return that they don't go."""
        del table, spot, cards
        return False


# ----- what lifts -----


@dataclass(frozen=True, slots=True)
class Lifts(PileRule):
    """No more than ``count`` cards lift at once (0: none do)."""

    count: int

    def most(self, table: Table, spot: Spot) -> int:
        """Return that many."""
        del table, spot
        return self.count


@dataclass(frozen=True, slots=True)
class LiftsRun(PileRule):
    """Only a run lifts together: each card ``goes`` on the last."""

    goes: Goes = alternates

    def most(self, table: Table, spot: Spot) -> int:
        """Return how long the run on top is."""
        return run_length(table[spot].up, self.goes)
