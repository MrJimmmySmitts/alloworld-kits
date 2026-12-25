"""Shuffling a deck by number: the same number is always the same deal (no toolkit)."""

from __future__ import annotations

import random

from cardkit.cards import Card, deck


def shuffled(number: int, packs: int = 1) -> list[Card]:
    """Return ``packs`` packs shuffled as deal ``number``: always in the same order.

    It shuffles by itself with ``random()``, whose numbers Python promises never to
    change for a seed; ``random.shuffle`` promises no such thing, and a game that keeps a
    list of deals by number needs it.
    """
    rolls = random.Random(number)  # noqa: S311 - a card game's shuffle, not a secret
    cards = deck(packs)
    for last in range(len(cards) - 1, 0, -1):
        other = int(rolls.random() * (last + 1))
        cards[last], cards[other] = cards[other], cards[last]
    return cards
