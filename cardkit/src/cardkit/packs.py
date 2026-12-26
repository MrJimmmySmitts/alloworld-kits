"""The cards a game is played with: a :class:`Pack`, whole or short, with jokers or without.

Many games leave the low cards out, or add a joker. The one for Australian 500, with four
players, has the red cards down to the four, the black down to the five, and a joker::

    FIVE_HUNDRED = Pack(reds=down_to(4), blacks=down_to(5), jokers=1)  # 43 cards
    cards = mixed(FIVE_HUNDRED.cards, 1234)

No toolkit.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from cardkit.cards import ACE, KING, RANKS, Card, Suit, joker


def down_to(lowest: int) -> tuple[int, ...]:
    """Return the ranks from ``lowest`` up to the king, and the ace: it's high in these games."""
    return (ACE, *range(max(lowest, ACE + 1), KING + 1))


@dataclass(frozen=True)
class Pack:
    """Which ranks there are in each red suit and each black one, and how many jokers."""

    reds: tuple[int, ...] = tuple(RANKS)
    blacks: tuple[int, ...] = tuple(RANKS)
    jokers: int = 0

    def __post_init__(self) -> None:
        """Refuse a pack there couldn't be.

        Raises:
            ValueError: if a rank isn't one, or is there twice, or there are fewer than no jokers.
        """
        for ranks in (self.reds, self.blacks):
            if len(set(ranks)) < len(ranks) or not set(ranks) <= set(RANKS):
                raise ValueError(f"not the ranks of a suit: {ranks}")
        if self.jokers < 0:
            raise ValueError(f"{self.jokers} jokers")

    @cached_property
    def cards(self) -> tuple[Card, ...]:
        """Return every card in order: each suit, then the jokers."""
        suited = (Card(rank, suit) for suit in Suit for rank in self.ranks(suit))
        return (*suited, *map(joker, range(self.jokers)))

    def ranks(self, suit: Suit) -> tuple[int, ...]:
        """Return the ranks there are of ``suit``."""
        return self.reds if suit.red else self.blacks

    def __len__(self) -> int:
        """Return how many cards it has."""
        return len(self.cards)
