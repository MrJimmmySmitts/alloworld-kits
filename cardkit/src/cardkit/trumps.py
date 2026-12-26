"""Which card beats which in a game of tricks: :class:`Trumps`, bowers and the joker among them.

From the top, with a trump suit: the joker, then (if a game has ``bowers``) the jack of trumps and
the other jack of its colour, then the ace down. That other jack, the left bower, is a trump, not
a card of the suit it's printed with. A game with no bowers has its jacks under the queens.

With no trumps the joker still beats everything, but has no suit: whoever leads it names one. No
toolkit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from cardkit.cards import ACE, JACK, JOKER, KING, Card, Suit

HIGH_ACE, LEFT, RIGHT, TOP = range(KING + 1, KING + 5)
TRUMP = 100  # more than any card of another suit is worth


@dataclass(frozen=True)
class Trumps:
    """The trump ``suit`` (``None``: no trumps), and whether its jacks are ``bowers``."""

    suit: Suit | None = None
    bowers: bool = False

    def suit_of(self, card: Card) -> Suit | None:
        """Return the suit ``card`` counts as (``None``: a joker, with no trumps)."""
        return self.suit if card.suit is None or self.is_left(card) else card.suit

    def is_left(self, card: Card) -> bool:
        """Return whether it's the left bower: the other jack of the trumps' colour."""
        if not self.bowers or self.suit is None or card.suit is None or card.rank != JACK:
            return False
        return card.suit is not self.suit and card.suit.red == self.suit.red

    def rank(self, card: Card) -> int:
        """Return how high ``card`` is in the suit it counts as."""
        if card.rank == JOKER:
            return TOP
        if self.is_left(card):
            return LEFT
        if self.bowers and card.rank == JACK and card.suit is self.suit:
            return RIGHT
        return HIGH_ACE if card.rank == ACE else card.rank

    def power(self, card: Card, led: Suit | None) -> int:
        """Return what ``card`` is worth to a trick where ``led`` was led (0: it can't win)."""
        suit = self.suit_of(card)
        if card.suit is None or suit is self.suit:
            return TRUMP + self.rank(card)
        return self.rank(card) if suit is led else 0

    def playable(self, hand: Sequence[Card], led: Suit | None) -> tuple[Card, ...]:
        """Return the cards of ``hand`` that may follow ``led`` (``None``: nothing's been led).

        A suit must be followed by anyone who can; anyone who can't may play what they like. A
        joker with no trumps is of no suit, so it's only played by someone who can't follow.
        """
        following = tuple(card for card in hand if led is not None and self.suit_of(card) is led)
        return following or tuple(hand)
