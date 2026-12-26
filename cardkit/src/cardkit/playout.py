"""Playing a hand of tricks out quickly, every card known, each player by habit.

A machine player imagines how the cards might lie, then needs to know how each such hand would go,
hundreds of times a turn. A :class:`Playout` does it with cards as whole numbers, ranked by the
hand's own :class:`~cardkit.trumps.Trumps`, and played by :mod:`cardkit.habits`. No toolkit.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

from arcadekit.seats import Seats
from cardkit.bids import Contract
from cardkit.cards import Card
from cardkit.habits import NO_SUIT, SUITS, WIDTH, Ducking, Habit, Lying, Taking
from cardkit.tricks import Play, Tricks


@dataclass(frozen=True)
class Position:
    """Hands as they are at some point: whose turn it is, what each side's won, and the trick."""

    hands: Mapping[int, Sequence[int]]
    turn: int
    won: tuple[int, ...]
    trick: Lying


class Playout:
    """How hands would go, played for one contract."""

    def __init__(self, contract: Contract, seats: Seats, out: Collection[int] = ()) -> None:
        """Be ready to play for ``contract``, those ``out`` sitting it out."""
        self.contract, self.seats = contract, seats
        self.trumps = contract.bid.trumps
        self.playing = seats.round(contract.seat, out)
        self.side = [seats.side(seat) for seat in seats.all]
        self.ducking = not contract.bid.tricks
        trump = -1 if self.trumps.suit is None else SUITS.index(self.trumps.suit)
        kind = Ducking if self.ducking else Taking
        self.habit: Habit = kind(trump, contract.seat, len(self.playing), self.side)
        self._next = {seat: seats.after(seat, out) for seat in self.playing}

    def code(self, card: Card) -> int:
        """Return ``card`` as a number: the suit it counts as, and how high it is in it."""
        suit = self.trumps.suit_of(card)
        return (NO_SUIT if suit is None else SUITS.index(suit)) * WIDTH + self.trumps.rank(card)

    def start(self, hands: Mapping[int, Sequence[Card]]) -> Position:
        """Return where a hand begins, the bidder to lead."""
        coded = {seat: [self.code(card) for card in hands[seat]] for seat in self.playing}
        return Position(coded, self.contract.seat, (0,) * len(self.seats.each_side), Lying())

    def from_stage(self, stage: Tricks) -> Position:
        """Return where ``stage`` has got to (it mustn't be over)."""
        trick = Lying()
        led = stage.trick.led(self.trumps)
        for seat, card in stage.trick.plays:
            trick.led = NO_SUIT if led is None else SUITS.index(led)
            self._put(trick, seat, self.code(card))
        hands = {seat: [self.code(card) for card in stage.hand(seat)] for seat in self.playing}
        won = tuple(stage.won(side) for side in self.seats.each_side)
        turn = stage.turn
        return Position(hands, self.contract.seat if turn is None else turn, won, trick)

    def won(self, position: Position, first: Play | None = None) -> tuple[int, ...]:
        """Return how many tricks each side has once ``position`` is played right through.

        ``first`` is what's played next, instead of what habit says.
        """
        hands = {seat: list(hand) for seat, hand in position.hands.items()}
        tally, turn, trick = list(position.won), position.turn, replace(position.trick)
        while hand := hands[turn]:
            card = self.habit.choose(hand, turn, trick) if first is None else self.code(first.card)
            hand.remove(card)
            if not trick.down:
                trick.led = card // WIDTH
                if trick.led == NO_SUIT:
                    named = None if first is None else first.named
                    trick.led = _longest(hand) if named is None else SUITS.index(named)
            first = None
            self._put(trick, turn, card)
            if trick.down < self.habit.size:
                turn = self._next[turn]
                continue
            turn = trick.winner
            tally[self.side[turn]] += 1
            if self.ducking and turn == self.contract.seat:
                break
            trick = Lying()
        return tuple(tally)

    def _put(self, trick: Lying, seat: int, card: int) -> None:
        power = self.habit.power(card, trick.led)
        if power > trick.best:
            trick.best, trick.winner = power, seat
        trick.down += 1


def _longest(hand: Sequence[int]) -> int:
    """Return the suit there's most of in ``hand``."""
    suits = [card // WIDTH for card in hand if card // WIDTH != NO_SUIT]
    return max(range(NO_SUIT), key=suits.count)
