"""Which cards go on which, and runs of them (no toolkit)."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from cardkit.cards import ACE, Card

Goes = Callable[[Card, Card], bool]
"""Whether the second card goes on the first."""


def next_in_suit(under: Card | None, card: Card) -> bool:
    """Return whether ``card`` goes on ``under`` building a suit up from its ace."""
    if under is None:
        return card.rank == ACE
    return card.suit is under.suit and card.rank == under.rank + 1


def alternates(under: Card, card: Card) -> bool:
    """Return whether ``card`` goes on ``under`` building down in turns of red and black."""
    return card.red != under.red and card.rank == under.rank - 1


def run_length(cards: Sequence[Card], goes: Goes = alternates) -> int:
    """Return how many cards at the end of ``cards`` are one run, each going on the last."""
    if not cards:
        return 0
    length = 1
    while length < len(cards) and goes(cards[-length - 1], cards[-length]):
        length += 1
    return length
