"""Scoring hands of tricks, and a match of them: :class:`Scoring` and :class:`Match`.

Whoever bid scores what their bid's worth if they make it, and loses as much if they don't; each
other side scores for the tricks it won. A match goes on until a side reaches the target by making
its own bid, or one falls as far the other way::

    match = Match(Seats(4, sides=2), Scoring(target=500))
    match = match.after(hand)      # a hand played right through, or one nobody bid for
    match.scores                   # (140, 30)
    match.winner                   # None: it goes on
    match.first                    # who bids first in the next

No toolkit.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from arcadekit.seats import Seats
from cardkit.bidding import Auction
from cardkit.bids import Contract
from cardkit.stages import Stage
from cardkit.tricks import Tricks


@dataclass(frozen=True)
class Result:
    """How a hand went: what was bid, whether it was made, and each side's tricks and points."""

    contract: Contract
    made: bool
    won: tuple[int, ...]
    points: tuple[int, ...]


@dataclass(frozen=True)
class Scoring:
    """What tricks are worth, and how many points a match is to."""

    target: int = 500
    """What a side must reach by making a bid. As far below nothing, and it's lost."""
    each: int = 10
    """What each trick is worth to a side that didn't bid (nothing, if the bid's to win none)."""
    all_won: int = 100
    """What winning every trick adds to a bid made, if it was for fewer."""

    def result(self, hand: Tricks) -> Result:
        """Return how ``hand`` went.

        Raises:
            ValueError: if it isn't over, or nobody bid for it.
        """
        contract = hand.contract
        if contract is None or hand.turn is not None:
            raise ValueError("there's nothing to score yet")
        won = tuple(hand.won(side) for side in hand.seats.each_side)
        return self.scored(contract, hand.seats.side(contract.seat), won)

    def scored(self, contract: Contract, bidders: int, won: tuple[int, ...]) -> Result:
        """Return how a hand went that ``bidders`` bid for, each side having ``won`` so many."""
        bid = contract.bid
        made = won[bidders] >= bid.tricks if bid.tricks else not won[bidders]
        points = [count * self.each if bid.tricks else 0 for count in won]
        points[bidders] = bid.value if made else -bid.value
        if made and bid.tricks < won[bidders] == sum(won):
            points[bidders] += self.all_won
        return Result(contract, made, won, tuple(points))


@dataclass(frozen=True)
class Match:
    """Hands played one after another, the first to bid moving round a seat after each.

    One nobody bids for is dealt again, to the same first bidder.
    """

    seats: Seats
    scoring: Scoring = field(default_factory=Scoring)
    starter: int = 0
    """Who bids first in the first hand."""
    dealt: int = 0
    """How many times it's been dealt, those nobody bid for among them: a number for the next."""
    results: tuple[Result, ...] = ()

    @property
    def first(self) -> int:
        """Return who bids first in the next hand."""
        return (self.starter + len(self.results)) % self.seats.count

    @property
    def scores(self) -> tuple[int, ...]:
        """Return each side's points so far."""
        return tuple(sum(each.points[side] for each in self.results)
                     for side in self.seats.each_side)  # fmt: skip

    @property
    def winner(self) -> int | None:
        """Return the side that's won (``None``: it goes on)."""
        if not self.results:
            return None
        last, scores = self.results[-1], self.scores
        bidders = self.seats.side(last.contract.seat)
        if last.made and scores[bidders] >= self.scoring.target:
            return bidders
        if scores[bidders] <= -self.scoring.target:
            return max(self.seats.each_side, key=scores.__getitem__)
        return None

    def after(self, hand: Stage) -> Match:
        """Return the match once ``hand`` is over: scored, or dealt again if everyone passed.

        Raises:
            ValueError: if the match is won already, or the hand isn't over.
        """
        if self.winner is not None:
            raise ValueError("it's won already")
        if isinstance(hand, Tricks):
            result = self.scoring.result(hand)
            return replace(self, dealt=self.dealt + 1, results=(*self.results, result))
        if isinstance(hand, Auction) and hand.passed_in:
            return replace(self, dealt=self.dealt + 1)
        raise ValueError("the hand isn't over")
