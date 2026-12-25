"""A match of a trick-taking game, played against machines: :class:`TrickGame` (no toolkit).

The player's at the foot of the table and a :class:`~cardkit.machine.Machine` in every other seat,
given only what that seat can see. A game says what's played (:class:`TrickRules`) and how its
cards look; everything between is here: whose turn it is, bidding, the kitty, naming a suit for a
joker, taking tricks, the scores, and hand after hand until a side has won::

    game = TrickGame(seed, FIVE_HUNDRED, MyLook(), ring=RING_UPRIGHT)

The machines think a little each step, so the screen never waits for them.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Mapping
from dataclasses import dataclass, field
from typing import Any

from arcadekit.core import ArcadeGame, Control, Phase, steps
from arcadekit.seats import SeatedTurns, Seats
from arcadekit.vector import Vec
from cardkit.bidding import Auction, Call, Exchange, PutDown
from cardkit.bids import Bid, Contract, Ladder
from cardkit.cards import Card, Suit
from cardkit.handtable import HandTable
from cardkit.laid import Glow, Light
from cardkit.look import CardLook
from cardkit.machine import Machine, Thought
from cardkit.ring import RING_WIDE, Ring
from cardkit.scoring import Match, Result, Scoring
from cardkit.seeing import Secrets
from cardkit.sight import Sight
from cardkit.stages import Choice, Stage
from cardkit.trickpieces import usual
from cardkit.tricks import Play, Tricks
from hudkit.pieces import Page, Piece
from sketchkit.sketch import Sketch

PACE = steps(0.7)  # at least this long for a machine's turn, so it can be followed
HOLD = steps(1.1)  # and a trick that's done, or the last pass, stays this long
REFUSED = steps(0.5)
KEYS: Mapping[str, Control] = {"Return": Control.ACTION, "Enter": Control.ACTION}
"""Enter deals, puts cards down and goes on to the next hand."""


@dataclass(frozen=True)
class TrickRules:
    """What's played: how a hand is dealt, who's with whom, who sees what, and the scoring."""

    begin: Callable[[int, int], Stage]  # a deal's number, and who bids first
    seats: Seats
    secrets: Secrets
    ladder: Ladder
    scoring: Scoring = field(default_factory=Scoring)
    names: tuple[str, ...] = ("You", "West", "North", "East")


class TrickGame(ArcadeGame):
    """One match, the player in seat 0."""

    me = 0

    def __init__(
        self,
        seed: int,
        rules: TrickRules,
        look: CardLook | None = None,
        *,
        ring: Ring = RING_WIDE,
        machine: Machine | None = None,
    ) -> None:
        """Deal the first hand of the match ``seed`` picks."""
        super().__init__(seed)
        self.rules, self.ring = rules, ring
        self.width, self.height = ring.width, ring.height
        self.look = look or CardLook()
        self.look.under = True
        self.machine = machine or Machine(rules.scoring)
        self.match = Match(rules.seats, rules.scoring, starter=seed % rules.seats.count)
        self.result: Result | None = None  # the hand just played, until the next is dealt
        self.naming: Card | None = None  # a joker to be led, once its suit's named
        self.note = ""
        self.hand: SeatedTurns[Stage]
        self.top: HandTable
        self._wait = 0
        self._thought: Thought | None = None
        self._ready: Choice | None = None
        self._deal()
        self.page: Page[Any] = Page(self.pieces())

    # ----- for a game to add to -----

    def pieces(self) -> list[Piece[Any]]:
        """Return all that's on the table, from the cloth up."""
        return usual(self)

    def draw(self, sketch: Sketch) -> None:
        """Draw it all."""
        self.page.draw(sketch, self.ring.whole, self)

    # ----- how it stands -----

    @property
    def stage(self) -> Stage:
        """Return where the hand has got to."""
        return self.hand.now

    @property
    def my_turn(self) -> bool:
        """Return whether it's the player's turn, with nothing still to be seen first."""
        playing = self.phase is Phase.PLAYING and self.result is None
        return playing and not self._wait and self.stage.turn == self.me

    @property
    def contract(self) -> Contract | None:
        """Return what's been bid: the highest so far, or what's being played for."""
        stage = self.stage
        return stage.highest if isinstance(stage, Auction) else getattr(stage, "contract", None)

    @property
    def putting(self) -> int:
        """Return how many cards the player has to put down now (0: it isn't time)."""
        return self.stage.count if self.my_turn and isinstance(self.stage, Exchange) else 0

    def may_bid(self, bid: Bid | None) -> bool:
        """Return whether the player may bid ``bid`` now (``None``: pass)."""
        return self.my_turn and Call(bid) in self._choices

    @property
    def seen(self) -> Hashable:
        """Return what decides how it looks: while cards glide, every step does."""
        return self.top.changes, self.ticks if self.top.gliding else 0, self.phase, self.my_turn

    # ----- what the player does -----

    def bid(self, bid: Bid | None) -> None:
        """Bid ``bid``, or pass."""
        if self.may_bid(bid):
            self._do(Call(bid))

    def tap(self, card: Card) -> None:
        """Play ``card`` from the player's hand, or pick it out to be put down."""
        self._say("")
        self.naming = None
        if self.putting:
            if card in self.top.raised or len(self.top.raised) < self.putting:
                self.top.pick(card)
            else:
                self._say(f"Only {self.putting}, tap one again to keep it")
        elif self.my_turn and isinstance(self.stage, Tricks):
            plays = [play for play in self._choices if isinstance(play, Play)]
            plays = [play for play in plays if play.card == card]
            if len(plays) > 1:
                self.naming = card
            elif plays:
                self._do(plays[0])
            else:
                self._refuse(card, self.stage)

    def _refuse(self, card: Card, stage: Tricks) -> None:
        self.top.light(Glow(REFUSED, Light.REFUSED, (card,)))
        led = stage.trick.led(stage.trumps)
        if led is not None:
            self._say(f"Follow {led.value} if you can")

    def name(self, suit: Suit) -> None:
        """Lead the joker, naming ``suit``."""
        if self.naming is not None:
            self._do(Play(self.naming, suit))

    def put_down(self) -> None:
        """Put down the cards picked out, if there are enough."""
        if self.putting and len(self.top.raised) == self.putting:
            self._do(PutDown(tuple(self.top.raised)))

    def next_hand(self) -> None:
        """Go on to the next hand, once the last has been scored."""
        if self.result is not None and not self.over:
            self.result = None
            self._deal()

    def _say(self, note: str) -> None:
        self.note = note
        self.top.changes += 1

    # ----- playing on -----

    def _deal(self) -> None:
        number = self.seed * 1000 + self.match.dealt
        stage = self.rules.begin(number, self.match.first)
        self.hand = SeatedTurns(stage)
        self.top = HandTable(stage, self.rules.seats, self.me, self.rules.secrets, self.ring)
        self.top.deal(stage, number)
        self._choices = stage.choices()
        self.naming = None

    def _do(self, choice: Choice) -> None:
        """Have whoever's turn it is do ``choice``, one they may."""
        turn = self.stage.turn
        if turn is None or not self.hand.by(turn, choice):
            raise ValueError(f"{choice} can't be done now")
        self.note, self.naming = "", None
        self._thought = self._ready = None
        self._choices = self.stage.choices()
        self.top.show(self.stage)
        done = isinstance(self.stage, Tricks) and self.stage.full
        self._wait = HOLD if done or self.stage.turn is None else 0

    def update(self) -> None:
        """Let the cards move, and whoever's turn it is take it."""
        self.top.step()
        self._wait = max(self._wait - 1, 0)
        if not self._wait and self.result is None and not self.top.gliding:
            stage = self.stage
            if isinstance(stage, Tricks) and stage.full and not self.top.swept:
                self.top.show(stage, swept=True)
            elif stage.turn is None:
                self._finished()
            elif stage.turn != self.me:
                self._machine(stage, stage.turn)

    def _machine(self, stage: Stage, seat: int) -> None:
        """Let the machine in ``seat`` think a little more, or do what it's decided."""
        if self._thought is None:
            sight = Sight.of(stage, seat, self.rules.secrets)
            self._thought = self.machine.thinking(sight, self.random)
            self._since = self.ticks
        if self._ready is None:
            try:
                next(self._thought)
            except StopIteration as done:
                self._ready = done.value
        elif self.ticks - self._since >= PACE:
            self._do(self._ready)

    def _finished(self) -> None:
        """Score the hand, or deal again if nobody bid."""
        before = len(self.match.results)
        self.match = self.match.after(self.stage)
        if len(self.match.results) == before:
            self._deal()
            self._say("Everyone passed, dealt again")
            return
        self.result = self.match.results[-1]
        side = self.rules.seats.side(self.me)
        self.score = self.match.scores[side]
        self.top.changes += 1
        if self.match.winner is not None:
            self.won = self.match.winner == side
            self.end()

    # ----- as arcadekit tells it -----

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """Start, press what's there, or play the card there."""
        del alt
        at = Vec(x, y)
        if self.phase is Phase.READY:
            self.start()
        elif self.page.press(at, self.ring.whole, self) is None:
            card = self.top.mine(at)
            if card is not None:
                self.tap(card)
            elif self.naming is not None:
                self.naming = None
                self._say("")

    def pressed(self, control: Control) -> None:
        """Do what there is to go on with."""
        if control is Control.ACTION:
            self.start()
            self.put_down()
            self.next_hand()

    def called(self, seat: int) -> str:
        """Return what ``seat`` last bid, or that it passed (``""``: it hasn't been its turn)."""
        if not isinstance(self.stage, Auction):
            return ""
        calls = [call for who, call in self.stage.calls if who == seat]
        return "" if not calls else calls[-1].bid.name if calls[-1].bid else "Pass"
