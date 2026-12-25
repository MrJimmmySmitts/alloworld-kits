"""Which cards to put down for a bid: a quick guess, and a few sets worth thinking about.

For tricks, keep trumps, aces and guarded kings, and try to be rid of a whole suit. For a bid to
win none, put down the highest, soonest from a suit with nothing low to hide under. No toolkit.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

from cardkit.bids import Bid
from cardkit.cards import KING, Card
from cardkit.trumps import HIGH_ACE, Trumps

TRUMP, ACE_KEPT, KING_KEPT = 100, 40, 14  # what they're worth keeping, over their rank
VOID = 12  # what having none of a suit is worth
LOW = 7


def keeping(cards: Sequence[Card], card: Card, bid: Bid) -> float:
    """Return how much ``card`` is worth keeping, among ``cards``."""
    trumps = bid.trumps
    rank, suit = trumps.rank(card), trumps.suit_of(card)
    alike = [trumps.rank(each) for each in cards if trumps.suit_of(each) is suit]
    if not bid.tricks:
        return sum(each <= LOW for each in alike) - rank * 2
    if suit is None or suit is trumps.suit:
        return TRUMP + rank
    if rank == HIGH_ACE:
        return ACE_KEPT
    if rank == KING and len(alike) > 1:
        return KING_KEPT + rank
    return rank + (0 if trumps.suit else len(alike) * 2)


def put_down(cards: Sequence[Card], count: int, bid: Bid) -> list[Card]:
    """Return what's left of ``cards`` once the ``count`` least worth keeping are down."""
    worst = sorted(cards, key=lambda card: keeping(cards, card, bid))[:count]
    return [card for card in cards if card not in worst]


def likely_sets(cards: Sequence[Card], count: int, bid: Bid, most: int) -> list[tuple[Card, ...]]:
    """Return the ``most`` likeliest sets of ``count`` to put down, the likeliest first."""
    worth = {card: keeping(cards, card, bid) for card in cards}
    voids = VOID if bid.tricks and bid.trumps.suit else 0

    def cost(some: tuple[Card, ...]) -> float:
        left = _suits([card for card in cards if card not in some], bid.trumps)
        return sum(worth[card] for card in some) + voids * left

    return sorted(combinations(cards, count), key=cost)[:most]


def _suits(cards: Sequence[Card], trumps: Trumps) -> int:
    """Return how many suits there are among ``cards``."""
    found = [trumps.suit_of(card) for card in cards]
    return sum(suit not in found[:place] for place, suit in enumerate(found))
