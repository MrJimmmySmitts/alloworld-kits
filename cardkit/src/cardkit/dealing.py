"""Shuffling cards by number, and sharing them out (no toolkit).

The same number is always the same shuffle (:func:`mixed`), so a deal can be played again, or
listed by its number. :class:`Shares` deals hands from it, as a table of players does.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import NamedTuple

from cardkit.cards import Card, deck
from cardkit.piles import Pile
from cardkit.table import Spot, Table


def mixed(cards: Iterable[Card], number: int) -> list[Card]:
    """Return ``cards`` in the order shuffle ``number`` puts them in: always the same.

    It shuffles by itself with ``random()``, whose numbers Python promises never to
    change for a seed; ``random.shuffle`` promises no such thing, and a game that keeps a
    list of deals by number needs it.
    """
    rolls = random.Random(number)  # noqa: S311 - a card game's shuffle, not a secret
    shuffled_cards = list(cards)
    for last in range(len(shuffled_cards) - 1, 0, -1):
        other = int(rolls.random() * (last + 1))
        shuffled_cards[last], shuffled_cards[other] = shuffled_cards[other], shuffled_cards[last]
    return shuffled_cards


def shuffled(number: int, packs: int = 1) -> list[Card]:
    """Return ``packs`` whole packs shuffled as deal ``number``."""
    return mixed(deck(packs), number)


class Hands(NamedTuple):
    """Cards shared out: each player's hand, those put aside for a kitty, and any left over."""

    each: tuple[tuple[Card, ...], ...]
    aside: tuple[Card, ...]
    left: tuple[Card, ...]

    def laid(self, hand: str = "hand", aside: str = "kitty", left: str = "stock") -> Table:
        """Return them on a table: a ``hand`` for each seat, what's ``aside``, and any ``left``.

        They're all face up in their piles: who sees which is for the game's ``Secrets`` to say.
        """
        piles = {Spot(hand, seat): Pile(cards) for seat, cards in enumerate(self.each)}
        rest = {Spot(aside): Pile(self.aside), Spot(left): Pile(self.left)}
        return Table(piles | {spot: pile for spot, pile in rest.items() if pile})


@dataclass(frozen=True)
class Shares:
    """How cards are dealt to ``players``: so many each at a time, some put aside after a round.

    500 is three each, one aside, four each, one aside, three each, one aside::

        FIVE_HUNDRED = Shares(4, rounds=(3, 4, 3), aside=(1, 1, 1))
        hands, kitty, _ = FIVE_HUNDRED.deal(cards)
    """

    players: int
    rounds: tuple[int, ...]
    aside: tuple[int, ...] = ()  # after each round (fewer: none after the rest)

    def __post_init__(self) -> None:
        """Refuse a deal nobody could make.

        Raises:
            ValueError: if there's nobody to deal to, fewer than no cards, or more put aside
                than there are rounds.
        """
        if self.players < 1 or min((*self.rounds, *self.aside), default=0) < 0:
            raise ValueError(f"can't deal {self.rounds} and {self.aside} to {self.players}")
        if len(self.aside) > len(self.rounds):
            raise ValueError(f"{len(self.aside)} put aside in {len(self.rounds)} rounds")

    @property
    def needs(self) -> int:
        """Return how many cards it takes."""
        return self.players * sum(self.rounds) + sum(self.aside)

    def deal(self, cards: Sequence[Card]) -> Hands:
        """Return ``cards`` dealt from the first, the player after the dealer having theirs first.

        Raises:
            ValueError: if there are too few.
        """
        if len(cards) < self.needs:
            raise ValueError(f"{len(cards)} cards, but the deal takes {self.needs}")
        hands: list[list[Card]] = [[] for _ in range(self.players)]
        aside: list[Card] = []
        coming = iter(cards)
        for number, each in enumerate(self.rounds):
            for hand in hands:
                hand += (next(coming) for _ in range(each))
            if number < len(self.aside):
                aside += (next(coming) for _ in range(self.aside[number]))
        return Hands(tuple(map(tuple, hands)), tuple(aside), tuple(coming))
