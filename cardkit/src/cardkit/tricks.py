"""Playing for tricks: a :class:`Trick`, and a hand of them, :class:`Tricks`, played in turn.

It's the :class:`~cardkit.stages.Stage` of a hand where cards are played, for ``SeatedTurns``::

    hearts = Trumps(Suit.HEARTS, bowers=True)
    hand = SeatedTurns[Stage](Tricks(table, Seats(4, sides=2), hearts, leader=1))
    hand.by(1, Play(card))        # True, if it's in seat 1's hand
    hand.now.turn                 # 2
    hand.now.won(side=0)          # how many tricks that side has

Each hand is at ``Spot("hand", seat)``. A trick lies at ``Spot("trick", seat)`` until the next is
led, so it can be seen, then goes to ``Spot("won", side)``. All of that is in the open; what may be
played depends on nothing but a player's own hand and the trick. No toolkit.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field, replace

from arcadekit.seats import Seats
from cardkit.bids import Contract
from cardkit.cards import Card, Suit
from cardkit.piles import Pile
from cardkit.stages import Choice, Stage
from cardkit.table import Spot, Table
from cardkit.trumps import Trumps


@dataclass(frozen=True)
class Trick:
    """The cards played, by whom, in order, and the suit ``named`` for a joker led."""

    plays: tuple[tuple[int, Card], ...] = ()
    named: Suit | None = None

    def led(self, trumps: Trumps) -> Suit | None:
        """Return the suit to follow (``None``: nothing's been led)."""
        if not self.plays:
            return None
        return self.named or trumps.suit_of(self.plays[0][1])

    def winner(self, trumps: Trumps) -> int | None:
        """Return the seat that's winning it, or has won it (``None``: nothing's been led)."""
        led = self.led(trumps)
        best = max(self.plays, key=lambda play: trumps.power(play[1], led), default=None)
        return None if best is None else best[0]

    def choices(self, hand: Sequence[Card], trumps: Trumps) -> tuple[Play, ...]:
        """Return everything that may be played on it from ``hand``.

        Leading a joker with no trumps is a choice for each suit it can name.
        """
        cards = trumps.playable(hand, self.led(trumps))
        return tuple(Play(card, named) for card in cards for named in self._names(card, trumps))

    def _names(self, card: Card, trumps: Trumps) -> tuple[Suit | None, ...]:
        leads_with_no_suit = not self.plays and trumps.suit_of(card) is None
        return tuple(Suit) if leads_with_no_suit else (None,)


@dataclass(frozen=True)
class Tricks(Stage):
    """A hand being played: what's on the ``table``, and every trick so far, the last one last."""

    table: Table
    seats: Seats
    trumps: Trumps
    leader: int
    out: frozenset[int] = frozenset()
    tricks: tuple[Trick, ...] = ()
    contract: Contract | None = None
    """What was bid for it, if anything was."""

    def __post_init__(self) -> None:
        """Refuse to be led by someone who isn't playing.

        Raises:
            ValueError: if the leader's sitting out, or there's no such seat.
        """
        if self.leader not in self.seats.round(0, self.out):
            raise ValueError(f"seat {self.leader} can't lead")

    @property
    def trick(self) -> Trick:
        """Return the trick to be played to: an empty one, if the last is done."""
        return Trick() if not self.tricks or self._done(self.tricks[-1]) else self.tricks[-1]

    @property
    def turn(self) -> int | None:
        """Return whose turn it is: a trick's winner leads the next (``None``: it's over)."""
        if self.settled:
            return None
        if self.trick.plays:
            return self.seats.after(self.trick.plays[-1][0], self.out)
        last = self.tricks[-1].winner(self.trumps) if self.tricks else None
        seat = self.leader if last is None else last
        return seat if self.hand(seat) else None

    @property
    def settled(self) -> bool:
        """Return whether there's no more to play for: a bid to win none, and they've won one."""
        if self.contract is None or self.contract.bid.tricks:
            return False
        return self.won(self.seats.side(self.contract.seat)) > 0

    @property
    def laid_open(self) -> frozenset[Spot]:
        """Return the bidder's hand, if their bid opens it and the first trick's done."""
        opens = self.contract is not None and self.contract.bid.opens
        if self.contract is None or not opens or not (self.tricks and self._done(self.tricks[0])):
            return frozenset()
        return frozenset({Spot("hand", self.contract.seat)})

    @property
    def full(self) -> bool:
        """Return whether a trick's just been won, and still lies there."""
        return bool(self.tricks) and self._done(self.tricks[-1])

    @property
    def swept(self) -> Table:
        """Return the table once the last trick, if it's done, is taken by whoever won it."""
        return self.table.put(self._gathered(self.tricks[-1])) if self.full else self.table

    def hand(self, seat: int) -> tuple[Card, ...]:
        """Return the cards ``seat`` holds."""
        return self.table[Spot("hand", seat)].cards

    def won(self, side: int) -> int:
        """Return how many tricks ``side`` has won."""
        winners = [trick.winner(self.trumps) for trick in self.tricks if self._done(trick)]
        return sum(seat is not None and self.seats.side(seat) == side for seat in winners)

    def ruled_out(self, cards: Collection[Card]) -> dict[int, frozenset[Card]]:
        """Return the cards of any suit a seat didn't follow, once it was led."""
        found: dict[int, frozenset[Card]] = {}
        for trick in self.tricks:
            led = trick.led(self.trumps)
            for seat, card in trick.plays[1:]:
                if self.trumps.suit_of(card) is not led:
                    lacks = {each for each in cards if self.trumps.suit_of(each) is led}
                    found[seat] = found.get(seat, frozenset()) | lacks
        return found

    def choices(self) -> tuple[Play, ...]:
        """Return everything the one whose turn it is may play."""
        return () if self.turn is None else self.trick.choices(self.hand(self.turn), self.trumps)

    def _made(self, seat: int, play: Play) -> Tricks:
        trick, changed = self.trick, {}
        if not trick.plays and self.tricks:
            changed = self._gathered(self.tricks[-1])
        held = tuple(card for card in self.hand(seat) if card != play.card)
        changed |= {Spot("hand", seat): Pile(held), Spot("trick", seat): Pile((play.card,))}
        now = Trick((*trick.plays, (seat, play.card)), trick.named or play.named)
        before = self.tricks[:-1] if trick.plays else self.tricks
        return replace(self, table=self.table.put(changed), tricks=(*before, now))

    def _done(self, trick: Trick) -> bool:
        return len(trick.plays) == self.seats.count - len(self.out)

    def _gathered(self, trick: Trick) -> dict[Spot, Pile]:
        """Return the piles changed by whoever won ``trick`` taking it."""
        winner = trick.winner(self.trumps)
        won = Spot("won", self.seats.side(self.leader if winner is None else winner))
        cards = tuple(card for _seat, card in trick.plays)
        empty = {Spot("trick", seat): Pile() for seat, _card in trick.plays}
        return {**empty, won: self.table[won].with_cards(cards)}


@dataclass(frozen=True)
class Play(Choice):
    """A card played to the trick, a suit ``named`` if it's a joker led with no trumps."""

    card: Card
    named: Suit | None = None
    key: str = field(default="play", kw_only=True)
    name: str = field(default="Play", kw_only=True)
