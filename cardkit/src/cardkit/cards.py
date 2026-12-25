"""Playing cards: a :class:`Card` of a :class:`Suit`, and a whole :func:`deck` (no toolkit).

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
RANKS = range(ACE, KING + 1)
LETTERS = {ACE: "A", JACK: "J", QUEEN: "Q", KING: "K"}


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
    """

    rank: int
    suit: Suit
    pack: int = 0

    @property
    def red(self) -> bool:
        """Return whether it's red (not black)."""
        return self.suit.red

    @property
    def letter(self) -> str:
        """Return its rank as it's printed: ``A``, ``2`` to ``10``, ``J``, ``Q`` or ``K``."""
        return LETTERS.get(self.rank, str(self.rank))

    @property
    def court(self) -> bool:
        """Return whether it's a jack, queen or king."""
        return self.rank >= JACK


def deck(packs: int = 1) -> list[Card]:
    """Return every card of ``packs`` packs in order: each suit, ace to king."""
    return [Card(rank, suit, pack) for pack in range(packs) for suit in Suit for rank in RANKS]
