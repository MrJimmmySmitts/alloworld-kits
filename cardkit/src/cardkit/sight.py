"""What a player knows of a hand: a :class:`Sight`, and how the rest might lie.

It's the stage as they see it. Its table has only the cards in their view, and everything else a
stage knows, everyone does: the calls, the contract, the tricks. So what they may do can be worked
out from it, and so can what they've no way of seeing: :meth:`Sight.imagined` deals the unseen
cards out at random, but never gives a player a card they've shown they don't hold::

    sight = Sight.of(stage, seat, SECRETS)
    sight.choices()                         # what they may do
    sight.imagined(rolls)                   # a whole stage, as it might be

No toolkit.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass

from cardkit.cards import Card
from cardkit.piles import Pile
from cardkit.seeing import Secrets, View
from cardkit.stages import Choice, Stage
from cardkit.table import Spot, Table


@dataclass(frozen=True)
class Sight:
    """What the player in ``view.seat`` sees of ``stage``, with no other cards on its table."""

    view: View
    stage: Stage

    @classmethod
    def of(cls, stage: Stage, seat: int, secrets: Secrets) -> Sight:
        """Return what ``seat`` sees of ``stage``."""
        view = secrets.view(stage.table, seat, stage.laid_open)
        return cls(view, stage.on(Table({spot: Pile(view.seen(spot)) for spot, _ in view.piles})))

    @property
    def seat(self) -> int:
        """Return whose it is."""
        return self.view.seat

    def choices(self) -> tuple[Choice, ...]:
        """Return everything they may do (nothing, if it isn't their turn)."""
        return self.stage.choices() if self.stage.turn == self.seat else ()

    def imagined(self, rolls: random.Random) -> Stage:
        """Return the stage as it might be, the cards they can't see dealt out by ``rolls``."""
        barred = self.stage.ruled_out(self.view.unseen)
        rooms = [(spot, cards.count(None)) for spot, cards in self.view.piles]
        hidden = [(spot, room) for spot, room in rooms if room]
        coming = _dealt(self.view.unseen, hidden, barred, rolls)
        piles = {spot: Pile(_filled(seen, coming.get(spot, []))) for spot, seen in self.view.piles}
        return self.stage.on(Table(piles))


def _filled(seen: Sequence[Card | None], coming: list[Card]) -> tuple[Card, ...]:
    """Return a pile with the cards ``coming`` where it couldn't be ``seen``."""
    cards = iter(coming)
    return tuple(next(cards) if card is None else card for card in seen)


def _dealt(
    cards: Sequence[Card],
    hidden: Sequence[tuple[Spot, int]],
    barred: Mapping[int, frozenset[Card]],
    rolls: random.Random,
) -> dict[Spot, list[Card]]:
    """Return ``cards`` dealt to the ``hidden`` places, each to one it could be in, if it can."""

    def fits(card: Card, spot: Spot) -> bool:
        return spot.kind != "hand" or card not in barred.get(spot.number, ())

    dealt: dict[Spot, list[Card]] = {spot: [] for spot, _size in hidden}
    order = sorted(cards, key=lambda _card: rolls.random())
    if barred:  # (those with the fewest places to go, first)
        order.sort(key=lambda card: -sum(card in lacks for lacks in barred.values()))
    for card in order:
        room = {spot: size - len(dealt[spot]) for spot, size in hidden if size > len(dealt[spot])}
        places = [spot for spot in room if fits(card, spot)]
        if places:
            spot = rolls.choices(places, [room[place] for place in places])[0]
            dealt[spot].append(card)
        elif not _squeezed(card, dealt, room, fits, []):
            dealt[next(iter(room))].append(card)  # (what's been shown can't all be so)
    return dealt


def _squeezed(
    card: Card,
    dealt: dict[Spot, list[Card]],
    room: Collection[Spot],
    fits: Callable[[Card, Spot], bool],
    tried: list[Spot],
) -> bool:
    """Put ``card`` where it fits, moving others on to where there's ``room``, if that can be."""
    for spot, there in dealt.items():
        if spot in tried or not fits(card, spot):
            continue
        tried.append(spot)
        if spot in room:
            there.append(card)
            return True
        for other in list(there):
            if _squeezed(other, dealt, room, fits, tried):
                there[there.index(other)] = card
                return True
    return False
