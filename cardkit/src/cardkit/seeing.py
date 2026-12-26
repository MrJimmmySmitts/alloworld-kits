"""What each player can see of a table: a :class:`View`, by a game's :class:`Secrets`.

A game says who sees each kind of pile. A hand is its owner's (``Spot("hand", 2)`` is seat 2's)::

    SECRETS = Secrets({
        "hand": Seen.OWNER, "kitty": Seen.NOBODY, "trick": Seen.EVERYONE,
    })
    view = SECRETS.view(table, seat=0)
    view[Spot("hand", 0)]     # the cards in it
    view[Spot("hand", 1)]     # (None, None, None, ...): there are cards, and no more is known
    view.unseen               # every card that's somewhere out of sight, in the pack's own order

A machine player is given a view, never the table. Nothing in a view leads back to the table, and
two tables that look the same from a seat give it equal views: so it can't cheat, by mistake or by
design. No toolkit.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from enum import Enum

from cardkit.cards import Card, Suit
from cardkit.table import Spot, Table

SUITS = {suit: place for place, suit in enumerate(Suit)}


class Seen(Enum):
    """Who sees the cards of a kind of pile (never those face down in it)."""

    NOBODY = "nobody"
    OWNER = "owner"  # the seat its spot is numbered for
    EVERYONE = "everyone"


@dataclass(frozen=True, slots=True)
class View:
    """What ``seat`` sees: each pile's cards from the bottom up, ``None`` for one it can't."""

    seat: int
    piles: tuple[tuple[Spot, tuple[Card | None, ...]], ...]
    unseen: tuple[Card, ...]
    """The cards that are somewhere out of sight, in order: it says nothing of where."""

    def __getitem__(self, spot: Spot) -> tuple[Card | None, ...]:
        """Return the pile at ``spot`` (an empty one, if there's no such spot)."""
        return next((cards for at, cards in self.piles if at == spot), ())

    def seen(self, spot: Spot) -> tuple[Card, ...]:
        """Return the cards at ``spot`` that it sees."""
        return tuple(card for card in self[spot] if card is not None)


@dataclass(frozen=True)
class Secrets:
    """Who sees each kind of pile. A game must say for every kind it has."""

    kinds: Mapping[str, Seen]

    def view(self, table: Table, seat: int, laid_open: Collection[Spot] = ()) -> View:
        """Return what ``seat`` sees of ``table``, any piles ``laid_open`` shown to everyone.

        Raises:
            ValueError: if a kind of pile isn't one it knows, rather than guess and show it.
        """
        piles: list[tuple[Spot, tuple[Card | None, ...]]] = []
        unseen: list[Card] = []
        for spot, pile in table.piles.items():
            if spot.kind not in self.kinds:
                raise ValueError(f"who sees a {spot.kind!r}?")
            who = Seen.EVERYONE if spot in laid_open else self.kinds[spot.kind]
            shown = who is Seen.EVERYONE or (who is Seen.OWNER and spot.number == seat)
            down = pile.down if shown else len(pile)
            unseen += pile.cards[:down]
            piles.append((spot, (*(None for _ in range(down)), *pile.cards[down:])))
        return View(seat, tuple(piles), tuple(sorted(unseen, key=in_order)))


def in_order(card: Card) -> tuple[int, int, int]:
    """Return what puts cards in a pack's own order: each suit, ace to king, then the jokers."""
    return (len(SUITS) if card.suit is None else SUITS[card.suit], card.rank, card.pack)
