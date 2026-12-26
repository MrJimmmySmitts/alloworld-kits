"""A machine that plays a hand of tricks: a :class:`Machine`, given only what its seat can see.

It imagines many ways the cards it can't see might lie, plays each out, and does what comes out
best over all of them. Bidding, it tries each bid as if it had won; with the kitty, each likely set
of cards to put down; in the tricks, each card it may play. Whoever has bid a suit is imagined with
more of it::

    machine = Machine(SCORING)
    choice = machine.choose(Sight.of(stage, seat, SECRETS), rolls)

Thinking can be spread over a game's steps: :meth:`Machine.thinking` stops after each imagined
deal, and returns the choice at the end. The same sight and the same ``rolls`` always come to the
same choice. No toolkit.
"""

from __future__ import annotations

import random
from collections.abc import Generator, Mapping, Sequence
from dataclasses import dataclass

from cardkit.bidding import KITTY, PASS, Auction, Exchange, PutDown
from cardkit.bids import Bid, Contract
from cardkit.cards import Card
from cardkit.playout import Playout
from cardkit.putting import likely_sets, put_down
from cardkit.scoring import Scoring
from cardkit.sight import Sight
from cardkit.stages import Choice, Stage
from cardkit.table import Spot
from cardkit.tricks import Tricks

Thought = Generator[None, None, Choice]
"""Thinking: it stops now and then, and ends with a choice."""
Hands = Mapping[int, Sequence[Card]]
SHY, WARY, CARELESS, UNSURE = 45.0, 1.0, 130.0, 22.0
"""What a player with no skill adds to a machine's margin, doubt and errors (measured by ``task
skills``: any more careless and they play no worse, their cards being as good as random)."""


@dataclass(frozen=True)
class Machine:
    """A player: how many deals it imagines, and how bold it is."""

    scoring: Scoring
    deals: int = 24
    """How many ways it imagines the cards for each choice it makes."""
    leaning: int = 3
    """How many deals it looks at for each it keeps: the one that suits what's been bid best."""
    margin: float = 15.0
    """How many points better than passing a bid must look."""
    doubt: float = 0.4
    """How much of its value a bid to win none must look better by: people defend it well."""
    sets: int = 8
    """How many sets of cards it thinks of putting down."""
    wobble: float = 0.0
    """How many points out it tends to be about each card: how it makes mistakes in play."""
    misjudging: float = 0.0
    """How many points out it tends to be about its hand, in each suit it might bid."""

    @classmethod
    def skilled(cls, scoring: Scoring, skill: float) -> Machine:
        """Return a player of ``skill``, from 0 (new to it: careless, and shy to bid) to 1.

        Raises:
            ValueError: if there's no such skill.
        """
        if not 0.0 <= skill <= 1.0:
            raise ValueError(f"skill goes from 0 to 1, not {skill}")
        short = 1.0 - skill
        slips = short * short  # (the last of them are the hardest to lose)
        return cls(
            scoring,
            margin=cls.margin + SHY * short,
            doubt=cls.doubt + WARY * short,
            wobble=CARELESS * slips,
            misjudging=UNSURE * slips,
        )

    def choose(self, sight: Sight, rolls: random.Random) -> Choice:
        """Return what it does, thought through at once."""
        thought = self.thinking(sight, rolls)
        while True:
            try:
                next(thought)
            except StopIteration as done:
                choice: Choice = done.value
                return choice

    def thinking(self, sight: Sight, rolls: random.Random) -> Thought:
        """Think about what to do, stopping after each deal imagined; return the choice.

        Raises:
            ValueError: if there's nothing for it to do.
        """
        choices = sight.choices()
        if not choices:
            raise ValueError("it isn't its turn")
        stage = sight.stage
        if len(choices) > 1 and isinstance(stage, Auction):
            return (yield from self._bidding(sight, stage, rolls))
        if len(choices) > 1 and isinstance(stage, Exchange):
            return (yield from self._putting(sight, stage, rolls))
        if len(choices) > 1 and isinstance(stage, Tricks):
            return (yield from self._playing(sight, stage, rolls))
        return choices[0]

    # ----- each stage -----

    def _bidding(self, sight: Sight, stage: Auction, rolls: random.Random) -> Thought:
        """Try each bid it could make, against leaving it to whoever's highest now."""
        calls = [call for call in stage.choices() if call.bid is not None]
        kinds: list[tuple[tuple[object, ...], Playout, Contract]] = []
        for call in calls:
            if call.bid is not None and _kind(call.bid) not in [kind for kind, _, _ in kinds]:
                contract = Contract(sight.seat, call.bid)
                kinds.append((_kind(call.bid), self._playout(stage, contract), contract))
        now = stage.highest
        standing = None if now is None else (self._playout(stage, now), now)
        worth, passing = [0.0] * len(calls), 0.0
        for _ in range(self.deals):
            hands, kitty = _held(self.imagined(sight, rolls))
            if standing is not None:
                passing += self._outcome(*standing, sight.seat, hands, kitty)
            for kind, playout, contract in kinds:
                won = self._won(playout, contract, hands, kitty)
                for place, call in enumerate(calls):
                    if call.bid is not None and _kind(call.bid) == kind:
                        mine = Contract(sight.seat, call.bid)
                        worth[place] += self._points(stage, mine, won, sight.seat)
            yield
        for place, call in enumerate(calls):
            if call.bid is not None and not call.bid.tricks:
                worth[place] -= self.doubt * call.bid.value * self.deals
        out = dict(
            zip(
                (kind for kind, _, _ in kinds),
                self._out(len(kinds), self.misjudging, rolls),
                strict=True,
            )
        )
        for place, call in enumerate(calls):
            if call.bid is not None:  # (a hand misjudged is, however high it's bid)
                worth[place] += out[_kind(call.bid)]
        best = max(range(len(calls)), key=worth.__getitem__)
        return calls[best] if worth[best] > passing + self.margin * self.deals else PASS

    def _putting(self, sight: Sight, stage: Exchange, rolls: random.Random) -> Thought:
        """Try each likely set of cards."""
        hand, contract = Spot("hand", sight.seat), stage.contract
        held = stage.table[hand].cards
        sets = likely_sets(held, stage.count, contract.bid, self.sets)
        playout, worth = self._playout(stage, contract), [0.0] * len(sets)
        for _ in range(self.deals):
            hands, _kitty = _held(self.imagined(sight, rolls))
            for place, cards in enumerate(sets):
                left = {**hands, sight.seat: [card for card in held if card not in cards]}
                won = playout.won(playout.start(left))
                worth[place] += self._points(stage, contract, won, sight.seat)
            yield
        return PutDown(sets[self._best(worth, rolls)])

    def _playing(self, sight: Sight, stage: Tricks, rolls: random.Random) -> Thought:
        """Try each card it may play, the lowest of those as good."""
        choices = sorted(stage.choices(), key=lambda play: stage.trumps.power(play.card, None))
        contract = stage.contract or Contract(stage.leader, Bid("", 1, stage.trumps))
        playout, worth = Playout(contract, stage.seats, stage.out), [0.0] * len(choices)
        for _ in range(self.deals):
            world = self.imagined(sight, rolls)
            if not isinstance(world, Tricks):
                raise TypeError("a stage imagined is another of its kind")
            position = playout.from_stage(world)
            for place, play in enumerate(choices):
                won = playout.won(position, play)
                worth[place] += self._points(stage, contract, won, sight.seat)
            yield
        return choices[self._best(worth, rolls)]

    # ----- how well it judges -----

    def _out(self, count: int, points: float, rolls: random.Random) -> list[float]:
        """Return how far out it is about each of ``count`` things, over all it imagined."""
        if not points:
            return [0.0] * count
        return [rolls.gauss(0.0, points) * self.deals for _ in range(count)]

    def _best(self, worth: Sequence[float], rolls: random.Random) -> int:
        """Return which it takes to be worth most, the first of those as good."""
        out = self._out(len(worth), self.wobble, rolls)
        return max(range(len(worth)), key=lambda place: worth[place] + out[place])

    # ----- how it might go -----

    def imagined(self, sight: Sight, rolls: random.Random) -> Stage:
        """Return the hand as it might be: of a few, the one that best suits what's been bid."""
        leans = _bid_for(sight.stage, sight.seat)
        if not leans:
            return sight.imagined(rolls)
        found = [sight.imagined(rolls) for _ in range(self.leaning)]
        return max(found, key=lambda stage: sum(_length(stage, each) for each in leans))

    @staticmethod
    def _playout(stage: Auction | Exchange, contract: Contract) -> Playout:
        mates = stage.seats.mates(contract.seat) if contract.bid.alone else ()
        return Playout(contract, stage.seats, frozenset(mates))

    def _outcome(
        self, playout: Playout, contract: Contract, seat: int, hands: Hands, kitty: Sequence[Card]
    ) -> float:
        won = self._won(playout, contract, hands, kitty)
        return self._worth(playout.side, contract, won, seat)

    @staticmethod
    def _won(
        playout: Playout, contract: Contract, hands: Hands, kitty: Sequence[Card]
    ) -> tuple[int, ...]:
        """Return the tricks each side wins, once the bidder's had the ``kitty``."""
        held = put_down((*hands[contract.seat], *kitty), len(kitty), contract.bid)
        return playout.won(playout.start({**hands, contract.seat: held}))

    def _points(
        self,
        stage: Auction | Exchange | Tricks,
        contract: Contract,
        won: tuple[int, ...],
        seat: int,
    ) -> float:
        side = [stage.seats.side(each) for each in stage.seats.all]
        return self._worth(side, contract, won, seat)

    def _worth(
        self, side: Sequence[int], contract: Contract, won: tuple[int, ...], seat: int
    ) -> float:
        """Return what that's worth to ``seat``: their points, less the best of the others'."""
        points = self.scoring.scored(contract, side[contract.seat], won).points
        mine = side[seat]
        others = max((each for at, each in enumerate(points) if at != mine), default=0)
        return points[mine] - others + (won[mine] if contract.bid.tricks else 0)


def _kind(bid: Bid) -> tuple[object, ...]:
    """Return what makes bids play out alike, however many tricks they're for."""
    return bid.trumps, bid.alone, not bid.tricks


def _held(stage: Stage) -> tuple[dict[int, tuple[Card, ...]], tuple[Card, ...]]:
    """Return each seat's hand, and the kitty."""
    hands = {spot.number: pile.cards for spot, pile in stage.table.piles.items()
             if spot.kind == "hand"}  # fmt: skip
    return hands, stage.table[KITTY].cards


def _bid_for(stage: Stage, seat: int) -> list[Contract]:
    """Return the last suit each other player bid, as far as ``stage`` says."""
    if isinstance(stage, Auction):
        bids = [Contract(who, call.bid) for who, call in stage.calls if call.bid is not None]
    else:
        contract = stage.contract if isinstance(stage, Exchange | Tricks) else None
        bids = [] if contract is None else [contract]
    last = {each.seat: each for each in bids if each.seat != seat and each.bid.trumps.suit}
    return list(last.values())


def _length(stage: Stage, contract: Contract) -> int:
    """Return how many trumps whoever bid them has."""
    trumps = contract.bid.trumps
    cards = stage.table[Spot("hand", contract.seat)].cards
    return sum(trumps.suit_of(card) is trumps.suit for card in cards)
