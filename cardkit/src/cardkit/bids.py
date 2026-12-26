"""What may be bid: a :class:`Bid`, and a game's :class:`Ladder` of them, the lowest first.

A ladder is described. Most are rows, so many tricks in each suit, with others slotted in::

    ORDER = (Suit.SPADES, Suit.CLUBS, Suit.DIAMONDS, Suit.HEARTS, None)     # None: no trumps
    MISERE = Bid("Mis\N{LATIN SMALL LETTER E WITH GRAVE}re", 0, alone=True, after=7)
    LADDER = Ladder((*row(6, ORDER), *row(7, ORDER), MISERE, *row(8, ORDER)))

No toolkit.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property

from cardkit.cards import Suit
from cardkit.trumps import Trumps


@dataclass(frozen=True)
class Bid:
    """What's undertaken: at least so many ``tricks`` with these ``trumps`` (0: to win none)."""

    name: str
    tricks: int
    trumps: Trumps = Trumps()  # noqa: RUF009 - it's frozen
    alone: bool = False
    """Whether the bidder's partners sit it out."""
    opens: bool = False
    """Whether the bidder's hand is laid open once the first trick's done."""
    value: int = 0
    """What it's worth, made or missed."""
    after: int = 0
    """How many tricks the bidding must have reached before it may be bid (0: it needn't)."""


def row(
    tricks: int,
    order: Iterable[Suit | None],
    *,
    bowers: bool = False,
    value: int = 0,
    step: int = 0,
) -> tuple[Bid, ...]:
    """Return bids of so many ``tricks`` in each suit, in ``order`` (``None``: no trumps).

    The first is worth ``value``, and each after it ``step`` more than the last.
    """
    bids = []
    for place, suit in enumerate(order):
        name = suit.value.title() if suit else "No Trumps"
        worth = value + place * step
        bids.append(Bid(f"{tricks} {name}", tricks, Trumps(suit, bowers), value=worth))
    return tuple(bids)


@dataclass(frozen=True)
class Ladder:
    """Every bid there is, each beating those before it."""

    bids: tuple[Bid, ...]

    def __post_init__(self) -> None:
        """Refuse a ladder with a rung twice.

        Raises:
            ValueError: if two bids have the same name.
        """
        if len(self._places) < len(self.bids):
            raise ValueError("two bids have the same name")

    @cached_property
    def _places(self) -> dict[str, int]:
        return {bid.name: place for place, bid in enumerate(self.bids)}

    def __getitem__(self, name: str) -> Bid:
        """Return the bid called ``name``."""
        return self.bids[self._places[name]]

    def open_to(self, made: Iterable[Bid]) -> tuple[Bid, ...]:
        """Return the bids that may be made once those ``made`` have been: any that beats them all.

        One that has to wait for the bidding to reach so many tricks is left out until it does.
        """
        made = tuple(made)
        above = max((self._places[bid.name] + 1 for bid in made), default=0)
        reached = max((bid.tricks for bid in made), default=0)
        return tuple(bid for bid in self.bids[above:] if bid.after <= reached)


@dataclass(frozen=True)
class Contract:
    """The ``bid`` that won the bidding, and the ``seat`` it's up to."""

    seat: int
    bid: Bid
