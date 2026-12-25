"""How a hand of tricks is played by habit: quickly, with a little sense and no thought.

For :mod:`cardkit.playout`, whose cards are whole numbers: a card's suit times :data:`WIDTH`, and
its rank. A :class:`Habit` is what someone does with a hand and the trick so far. To win tricks,
:class:`Taking`: win as cheaply as you can, leave your partner's trick alone, throw your least.
Against a bid to win none, :class:`Ducking`: the bidder ducks, and the others duck under them.
No toolkit.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from cardkit.cards import KING, Suit

SUITS = tuple(Suit)
NO_SUIT = len(SUITS)  # a joker's, with no trumps
WIDTH = 32  # more than any card's rank
TRUMP = 1000  # more than any card of another suit is worth
KEPT = 2  # trumps a bidder keeps back from drawing the others'


@dataclass(slots=True)
class Lying:
    """The trick as it lies: the suit led, how good the best card is, whose, and how many."""

    led: int = -1
    best: int = 0
    winner: int = -1
    down: int = 0


def suit_of(card: int) -> int:
    """Return the suit ``card`` counts as."""
    return card // WIDTH


def rank_of(card: int) -> int:
    """Return how high ``card`` is in its suit."""
    return card % WIDTH


@dataclass(frozen=True)
class Habit:
    """Someone's way of playing a hand, given who's who."""

    trump: int  # the trump suit (-1: none)
    bidder: int
    size: int  # cards to a trick
    side: Sequence[int]  # which side each seat is on

    def is_trump(self, card: int) -> bool:
        """Return whether ``card`` beats every plain suit: a trump, or a joker."""
        return card // WIDTH in (self.trump, NO_SUIT)

    def power(self, card: int, led: int) -> int:
        """Return what ``card`` is worth to a trick where ``led`` was led (0: it can't win)."""
        if self.is_trump(card):
            return TRUMP + card % WIDTH
        return card % WIDTH if card // WIDTH == led else 0

    def choose(self, hand: Sequence[int], seat: int, trick: Lying) -> int:
        """Return the card ``seat`` plays of ``hand``."""
        if not trick.down:
            return self.lead(hand, seat)
        return self.follow([c for c in hand if c // WIDTH == trick.led] or hand, seat, trick)

    @abstractmethod
    def lead(self, hand: Sequence[int], seat: int) -> int:
        """Return the card led."""

    @abstractmethod
    def follow(self, cards: Sequence[int], seat: int, trick: Lying) -> int:
        """Return which of the ``cards`` that may be is played."""


class Taking(Habit):
    """To win as many as they can."""

    def lead(self, hand: Sequence[int], seat: int) -> int:
        """Draw trumps if it's their side's bid, or lead a sure winner, or their lowest."""
        trumps = [card for card in hand if self.is_trump(card)]
        others = [card for card in hand if not self.is_trump(card)]
        ours = self.side[seat] == self.side[self.bidder]
        if not others or (ours and len(trumps) > KEPT):
            return max(trumps)
        top = max(others, key=rank_of)
        return top if rank_of(top) >= KING else min(others, key=rank_of)

    def follow(self, cards: Sequence[int], seat: int, trick: Lying) -> int:
        """Win it if it isn't their partner's already, or throw their least."""
        last = trick.down == self.size - 1
        safe = last or trick.best >= KING
        if self.side[trick.winner] != self.side[seat] or not safe:
            winning = [card for card in cards if self.power(card, trick.led) > trick.best]
            if winning and (last or suit_of(winning[0]) != trick.led):
                return min(winning, key=lambda card: self.power(card, trick.led))
            if winning:
                return max(winning)
        return min(cards, key=lambda card: (self.is_trump(card), rank_of(card)))


class Ducking(Habit):
    """So that the bidder wins none, if they're the bidder; so that they do, if not."""

    def lead(self, hand: Sequence[int], seat: int) -> int:
        """Lead their lowest, and a joker only if it's all there is."""
        del seat
        return min(hand, key=lambda card: (suit_of(card) == NO_SUIT, rank_of(card)))

    def follow(self, cards: Sequence[int], seat: int, trick: Lying) -> int:
        """Get rid of the highest that's safe, or go under the bidder."""
        if seat == self.bidder:
            under = [card for card in cards if self.power(card, trick.led) < trick.best]
            return max(under, key=rank_of) if under else min(cards, key=rank_of)
        if trick.winner == self.bidder or trick.down == 1:
            return min(cards, key=lambda card: (self.power(card, trick.led), -rank_of(card)))
        return max(cards, key=lambda card: (suit_of(card) != NO_SUIT, rank_of(card)))
