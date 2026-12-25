"""Bidding for a hand of tricks: an :class:`Auction`, then the kitty (:class:`Exchange`).

Players bid in turn from ``first``, each beating the last or passing; one who's passed is out of
it. It ends when only the highest bidder's left, or nothing beats their bid. They take the kitty,
put as many cards down, and lead. If everyone passes, nobody plays (:attr:`Auction.passed_in`): a
game deals again. No toolkit.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from itertools import combinations

from arcadekit.seats import Seats
from cardkit.bids import Bid, Contract, Ladder
from cardkit.cards import Card
from cardkit.piles import Pile
from cardkit.seeing import in_order
from cardkit.stages import Choice, Stage
from cardkit.table import Spot, Table
from cardkit.tricks import Tricks

KITTY = Spot("kitty")


@dataclass(frozen=True)
class Call(Choice):
    """A bid, or a pass (``None``)."""

    bid: Bid | None
    key: str = field(default="call", kw_only=True)
    name: str = field(default="Call", kw_only=True)


PASS = Call(None)


@dataclass(frozen=True)
class Auction(Stage):
    """The bidding: every call so far, and who made it."""

    table: Table
    seats: Seats
    ladder: Ladder
    first: int
    calls: tuple[tuple[int, Call], ...] = ()

    @property
    def passed(self) -> frozenset[int]:
        """Return who's out of it."""
        return frozenset(seat for seat, call in self.calls if call.bid is None)

    @property
    def passed_in(self) -> bool:
        """Return whether everyone's passed, so there's no hand to play."""
        return len(self.passed) == self.seats.count

    @property
    def highest(self) -> Contract | None:
        """Return the bid to beat, and whose it is (``None``: there's none yet)."""
        bids = [Contract(seat, call.bid) for seat, call in self.calls if call.bid is not None]
        return bids[-1] if bids else None

    @property
    def turn(self) -> int | None:
        """Return whose turn it is to call (``None``: everyone's passed)."""
        if self.passed_in:
            return None
        return self.seats.after(self.calls[-1][0], self.passed) if self.calls else self.first

    def choices(self) -> tuple[Call, ...]:
        """Return a pass, and every bid that may be made, the lowest first."""
        return () if self.passed_in else (PASS, *map(Call, self._bids()))

    def _bids(self) -> tuple[Bid, ...]:
        return self.ladder.open_to(call.bid for _seat, call in self.calls if call.bid is not None)

    def _made(self, seat: int, choice: Call) -> Stage:
        now = replace(self, calls=(*self.calls, (seat, choice)))
        won = now.highest
        if won is None or (len(now.passed) < self.seats.count - 1 and now._bids()):
            return now
        return self._taken(won)

    def _taken(self, won: Contract) -> Stage:
        """Return what comes next for whoever ``won``: the kitty, if there is one."""
        kitty, hand = self.table[KITTY].cards, Spot("hand", won.seat)
        if not kitty:
            return led(self.table, self.seats, won)
        held = self.table[hand].with_cards(kitty)
        return Exchange(self.table.put({hand: held, KITTY: Pile()}), self.seats, won, len(kitty))


@dataclass(frozen=True)
class PutDown(Choice):
    """Cards put down out of a hand: the same ones, in whatever order they're named."""

    cards: tuple[Card, ...]
    key: str = field(default="put down", kw_only=True)
    name: str = field(default="Put down", kw_only=True)

    def __post_init__(self) -> None:
        """Put them in order."""
        object.__setattr__(self, "cards", tuple(sorted(self.cards, key=in_order)))


@dataclass(frozen=True)
class Exchange(Stage):
    """The highest bidder, with the kitty in their hand, choosing ``count`` cards to put down.

    They go to ``Spot("down", seat)``, which is theirs alone to see.
    """

    table: Table
    seats: Seats
    contract: Contract
    count: int

    @property
    def turn(self) -> int:
        """Return who's choosing."""
        return self.contract.seat

    def choices(self) -> tuple[PutDown, ...]:
        """Return every set of cards that may be put down."""
        held = self.table[Spot("hand", self.turn)].cards
        return tuple(map(PutDown, combinations(held, self.count)))

    def _made(self, seat: int, choice: PutDown) -> Tricks:
        hand = Spot("hand", seat)
        held = tuple(card for card in self.table[hand].cards if card not in choice.cards)
        table = self.table.put({hand: Pile(held), Spot("down", seat): Pile(choice.cards)})
        return led(table, self.seats, self.contract)


def led(table: Table, seats: Seats, contract: Contract) -> Tricks:
    """Return the tricks about to be played for ``contract``, its bidder to lead."""
    seat, bid = contract.seat, contract.bid
    out = frozenset(seats.mates(seat) if bid.alone else ())
    return Tricks(table, seats, bid.trumps, seat, out, contract=contract)
