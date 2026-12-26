"""A whole tower defence, played: a :class:`Defence`, from its :class:`Setup` (no toolkit).

A game says what it's made of, and builds none of it::

    SETUP = Setup(LADDER, WAVES, KINDS, coin=650, power=ROAR, recharge=45)
    game = Defence(seed, SETUP, Field(road, area=(0, 0, 24, 16)))

* The player sends each wave (:meth:`~Defence.send`), or has the next come by itself
  (:attr:`~Defence.auto`), and can play it :attr:`~Defence.fast`.
* A foe who gets through costs a life for each of its layers; with none left it's lost. Holding
  the last wave wins it.
* What's beaten pays, and so does each wave held, with what the towers earn between them
  (:class:`~defensekit.stats.EarnStats`). Coin buys towers (:meth:`~Defence.place`) and their tiers
  (:meth:`~Defence.upgrade`), and comes back in part when one's sold (:meth:`~Defence.sell`).
* The player may have a power of their own, that recharges while a wave is on.

Whatever can't be done says why (:mod:`defensekit.news`), in the game's own words.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from arcadekit.actions import Action
from arcadekit.core import ArcadeGame, steps
from arcadekit.powers import Power
from arcadekit.vector import Vec
from defensekit.battle import Battle, Field
from defensekit.foes import Foe, Ladder
from defensekit.news import News, plain
from defensekit.stats import EarnStats, Stats
from defensekit.tiers import Shut
from defensekit.towers import Kind, Tower
from defensekit.waves import Spawner, Wave


@dataclass(frozen=True)
class Setup:
    """All a tower defence is made of: who comes, who stops them, and what it's worth."""

    ladder: Ladder
    waves: Sequence[Wave]  # in the order they come; holding the last wins
    kinds: Sequence[Kind[Any]]  # the towers, in the order they're shown
    level: int = 1  # the player's, which some kinds wait for
    coin: int = 500  # to start
    lives: int = 100
    pay: int = 100  # for each wave held
    pay_more: int = 1  # and this much more for each wave after
    most_interest: int = 120  # a wave
    layer_score: int = 1
    wave_score: int = 25
    life_score: int = 10  # for each left, when it's won
    power: Action[Battle[Any], Any] | None = None  # the player's own
    recharge: float = 45.0  # seconds of a wave it takes
    fast: int = 2  # times as fast, when it's fast
    rest: float = 1.5  # seconds between waves, when they come by themselves
    says: Callable[[News, Any, Defence[Any]], str] = plain
    said_for: float = 3.0  # seconds its words stay up

    def __post_init__(self) -> None:
        """Check who comes.

        Raises:
            ValueError: if there are no waves, or one brings a rank the ladder hasn't got.
        """
        if not self.waves:
            raise ValueError("a tower defence needs a wave")
        for number, wave in enumerate(self.waves, 1):
            for group in wave.groups:
                if group.rank not in self.ladder:
                    raise ValueError(f"wave {number} brings {group.rank!r}, which isn't a rank")

    @property
    def last(self) -> int:
        """Return the number of the last wave."""
        return len(self.waves)

    def open(self, kind: Kind[Any]) -> bool:
        """Return whether ``kind`` can be placed at the player's level."""
        return self.level >= kind.level


S = TypeVar("S", bound=Stats)


class Defence(ArcadeGame, Generic[S]):
    """One game of a tower defence, on ``field``."""

    def __init__(self, seed: int, setup: Setup, field: Field) -> None:
        """Start with an empty field, the coin to begin with, and no wave on."""
        super().__init__(seed)
        self.setup = setup
        self.battle: Battle[S] = Battle(field, setup.ladder, self.random)
        self.coin = setup.coin
        self.lives = setup.lives
        self.wave = 0  # the wave on, or the last one held
        self.spawner: Spawner | None = None  # the wave coming in (None: between waves)
        self.fast = False
        self.auto = False
        self.leaks = 0  # times anyone's got through
        self.power = None if setup.power is None else Power(setup.power, setup.recharge)
        self._said = ""
        self._said_left = 0
        self._rest = 0  # steps until the next wave comes by itself

    # ----- how it stands -----

    @property
    def fighting(self) -> bool:
        """Return whether a wave is on (or was, when it was lost)."""
        return self.spawner is not None

    @property
    def waves_held(self) -> int:
        """Return how many waves have been held: not the one that's on, or that it was lost on."""
        return self.wave - self.fighting

    @property
    def note(self) -> str:
        """Return what's being said to the player (``""``: nothing just now)."""
        return self._said if self._said_left else ""

    def tell(self, news: News, about: Any = None) -> None:
        """Tell the player ``news``, in the game's words, if it has any for it."""
        words = self.setup.says(news, about, self)
        if words:
            self._said, self._said_left = words, steps(self.setup.said_for)

    # ----- waves -----

    def send(self) -> None:
        """Send the next wave (starting the game, if it's waiting), unless one is on."""
        if self.over or self.fighting:
            return
        self.start()
        self.wave += 1
        self.spawner = Spawner(self.setup.waves[self.wave - 1])
        self._rest = 0
        self.tell(News.SENT, self.wave)

    def send_or_auto(self) -> None:
        """Send the next wave; or, while one is on, have the next come by itself, or not."""
        if self.fighting:
            self.auto = not self.auto
        else:
            self.send()

    def _held_it(self) -> None:
        """The wave's held: pay for it, and see whether it was the last."""
        setup = self.setup
        self.spawner = None
        self.battle.calm()
        self.coin += self._pay()
        self.score += setup.wave_score
        if self.wave >= setup.last:
            self.won = True
            self.score += self.lives * setup.life_score
            self.tell(News.WON, self.wave)
            self.end()
        elif self.auto:
            self._rest = max(steps(setup.rest), 1)

    def _pay(self) -> int:
        """Return what this wave pays, with what the towers earn; they mend the lives lost too."""
        setup = self.setup
        earns = [stats for tower in self.battle.towers
                 if isinstance(stats := tower.stats, EarnStats)]  # fmt: skip
        share = max((stats.interest for stats in earns), default=0.0)  # (two don't add up)
        self.lives = min(self.lives + sum(stats.mends for stats in earns), setup.lives)
        gold = sum(stats.gold for stats in earns)
        interest = min(int(self.coin * share), setup.most_interest)
        return setup.pay + setup.pay_more * self.wave + gold + interest

    # ----- each step -----

    def update(self) -> None:
        """Move the game on a step (or a few, while it's fast)."""
        for _ in range(self.setup.fast if self.fast else 1):
            if not self.over:
                self._tick()

    def _tick(self) -> None:
        self._said_left = max(self._said_left - 1, 0)
        if self.spawner is not None:
            for rank in self.spawner.step():
                self.battle.horde.add(rank)
            if self.power is not None:
                self.power.step()
        through = self.battle.step(fighting=self.fighting)
        coin, layers = self.battle.takings()
        self.coin += coin
        self.score += layers * self.setup.layer_score
        if through:
            self._let_through(through)
            if self.over:
                return
        if self.spawner is not None and self.spawner.done and self.battle.horde.clear:
            self._held_it()
        elif self._rest:
            self._rest -= 1
            if not self._rest:
                self.send()

    def _let_through(self, foes: Sequence[Foe]) -> None:
        cost = sum(self.setup.ladder.harm(foe.key) for foe in foes)
        self.lives = max(self.lives - cost, 0)
        self.leaks += 1
        if self.lives:
            self.tell(News.LEAKED, cost)
        else:
            self.tell(News.LOST, self.wave)
            self.end()

    # ----- what the player buys, sells and does -----

    def _paid(self, cost: int) -> bool:
        """Take ``cost``, or say it's too dear; return whether it was paid."""
        if self.coin < cost:
            self.tell(News.DEAR, cost)
            return False
        self.coin -= cost
        return True

    def place(self, kind: Kind[S], spot: Vec) -> Tower[S] | None:
        """Stand a tower of ``kind`` at ``spot`` and pay for it; return it (``None``: it can't)."""
        why = self.battle.blocked(kind, spot)
        if not self.setup.open(kind):
            self.tell(News.LOCKED, kind)
        elif why is not None:
            self.tell(News.BLOCKED, why)
        elif self._paid(kind.cost):
            return self.battle.place(kind, spot)
        return None

    def upgrade(self, tower: Tower[S], path: int) -> bool:
        """Buy ``tower``'s next tier on ``path``; return whether it was bought."""
        why, tier = tower.shut(path), tower.next(path)
        if tier is None:
            self.tell(News.TOP if why is Shut.TOP else News.SHUT, tower)
            return False
        if not self._paid(tier.cost):
            return False
        self.battle.upgrade(tower, path)
        return True

    def sell(self, tower: Tower[S]) -> None:
        """Sell ``tower``, for what it's worth."""
        self.coin += tower.worth
        self.battle.remove(tower)

    def use_power(self) -> None:
        """Do the player's power, if a wave's on; or say it hasn't recharged."""
        if self.power is None:
            return
        if not self.power.ready:
            self.tell(News.RESTING, self.power)
        elif self.fighting:
            self.power.use(self.battle)
