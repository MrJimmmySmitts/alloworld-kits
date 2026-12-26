"""Playing cards: a :class:`Card` of a :class:`Suit`, a joker, and a :func:`deck` (no toolkit).

The suits are the usual four, in two colours. A game that calls them something else
(cups for hearts, say) does so where it draws them and writes of them.
"""

from __future__ import annotations

from enum import Enum
from typing import NamedTuple

ACE = 1
JACK = 11
QUEEN = 12
KING = 13
JOKER = 20
"""A joker's rank: next to no other, so it never goes on a card, nor one on it, by mistake."""
RANKS = range(ACE, KING + 1)
LETTERS = {ACE: "A", JACK: "J", QUEEN: "Q", KING: "K", JOKER: "Joker"}


class Suit(Enum):
    """One of the four suits."""

    CLUBS = "clubs"
    DIAMONDS = "diamonds"
    HEARTS = "hearts"
    SPADES = "spades"

    @property
    def red(self) -> bool:
        """Return whether it's a red suit (not a black one)."""
        return self in {Suit.DIAMONDS, Suit.HEARTS}


class Card(NamedTuple):
    """One card: its rank, 1 (the ace) to 13 (the king), its suit, and which pack it's from.

    A game with two packs has two of every card, told apart only by their ``pack``.
    A joker (:func:`joker`) has no suit, and is neither red nor black.
    """

    rank: int
    suit: Suit | None
    pack: int = 0

    @property
    def red(self) -> bool:
        """Return whether it's red (a black card isn't, nor a joker)."""
        return self.suit is not None and self.suit.red

    @property
    def letter(self) -> str:
        """Return its rank as printed: ``A``, ``2`` to ``10``, ``J``, ``Q``, ``K`` or ``Joker``."""
        return LETTERS.get(self.rank, str(self.rank))

    @property
    def court(self) -> bool:
        """Return whether it's a jack, queen or king."""
        return JACK <= self.rank <= KING


def joker(number: int = 0) -> Card:
    """Return a joker: the first, or another, told apart by its ``pack``."""
    return Card(JOKER, None, number)


def deck(packs: int = 1) -> list[Card]:
    """Return every card of ``packs`` packs in order: each suit, ace to king."""
    return [Card(rank, suit, pack) for pack in range(packs) for suit in Suit for rank in RANKS]
