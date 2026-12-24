"""A pile of cards, some of them face down (no toolkit).

A :class:`Pile` is never changed: each move makes new ones. So a game can keep the piles
as they were, and undoing a move is putting them back.
"""

from __future__ import annotations

from dataclasses import dataclass

from cardkit.cards import Card


@dataclass(frozen=True)
class Pile:
    """Cards from the bottom up, the first ``down`` of them face down."""

    cards: tuple[Card, ...] = ()
    down: int = 0

    def __post_init__(self) -> None:
        """Refuse more cards face down than there are.

        Raises:
            ValueError: if ``down`` is out of range.
        """
        if not 0 <= self.down <= len(self.cards):
            raise ValueError(f"{self.down} of {len(self.cards)} cards face down")

    def __len__(self) -> int:
        """Return how many cards it has (so an empty one is false)."""
        return len(self.cards)

    @property
    def top(self) -> Card | None:
        """Return the top card (``None``: it's empty)."""
        return self.cards[-1] if self.cards else None

    @property
    def up(self) -> tuple[Card, ...]:
        """Return the cards face up."""
        return self.cards[self.down :]

    def last(self, count: int) -> tuple[Card, ...]:
        """Return the top ``count`` cards, the lowest of them first."""
        return self.cards[len(self.cards) - count :]

    def without(self, count: int) -> Pile:
        """Return it with the top ``count`` cards gone (what's under them stays as it was)."""
        left = self.cards[: len(self.cards) - count]
        return Pile(left, min(self.down, len(left)))

    def with_cards(self, cards: tuple[Card, ...]) -> Pile:
        """Return it with ``cards`` put on top, face up."""
        return Pile(self.cards + cards, self.down)

    def turned_up(self) -> Pile:
        """Return it with its top card face up."""
        return Pile(self.cards, min(self.down, max(len(self.cards) - 1, 0)))
