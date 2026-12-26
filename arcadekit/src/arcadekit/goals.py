"""What a player's asked to do, and how far they've got (no toolkit).

A :class:`Goal` is a rule in force until it's done: it's told of every
:class:`~arcadekit.deeds.Deed`, counts those it asks for, and is :attr:`~Goal.done` when there
have been enough. Two kinds cover most: a :class:`Count` of anything, and :class:`Each` of several
so many times. Another is a class of the game's own.

What a game asks, stage by stage, is described too. An :class:`Ask` makes a goal, an
:class:`Amount` says how much it asks for as the stages go on, and :func:`drawn` draws a stage's,
the same whenever it's the same game and stage::

    ASKS = (
        Ask(lambda need, random: Count(need, f"Slay {need} monsters", "monster"),
            Amount(8, more=2, most=20)),
        Ask(lambda need, random: Count(need, "Light the runes", "all runes"), first=3),
    )
    goal = drawn(ASKS, seed=game.seed, stage=game.floor)
    goal.did(Deed("monster", 1))
    goal.got, goal.need, goal.done
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Callable, Hashable, Iterable, Sequence
from dataclasses import dataclass
from random import Random

from arcadekit.deeds import Deed
from arcadekit.rules import Rule


class Goal(Rule):
    """Something to do ``need`` of, said to the player as ``text``."""

    def __init__(self, need: int, text: str) -> None:
        """Start with none of it done."""
        self.need = need
        self.text = text

    @property
    @abstractmethod
    def count(self) -> int:
        """Return how much has been done, even past :attr:`need`."""

    @abstractmethod
    def did(self, deed: Deed) -> None:
        """Hear of ``deed``, and count it if it's asked for."""

    @property
    def got(self) -> int:
        """Return how much of :attr:`need` is done."""
        return min(self.count, self.need)

    @property
    def done(self) -> bool:
        """Return whether that's all of it."""
        return self.count >= self.need


class Count(Goal):
    """Do something ``need`` times: any deed of a kind, or one deed exactly."""

    def __init__(self, need: int, text: str, of: str | Deed) -> None:
        """Ask for ``need`` of ``of``."""
        super().__init__(need, text)
        self.of = of
        self._times = 0

    @property
    def count(self) -> int:
        """Return the times it's been done."""
        return self._times

    def did(self, deed: Deed) -> None:
        """Count ``deed``, if it's one."""
        self._times += deed.matches(self.of)


class Each(Goal):
    """Do something ``need`` times to each of several, such as every monster in a lair."""

    def __init__(self, need: int, text: str, kind: str, each: Iterable[Hashable]) -> None:
        """Ask for ``need`` of ``kind`` to each of ``each``.

        Raises:
            ValueError: if there's none to do it to.
        """
        super().__init__(need, text)
        self.kind = kind
        self.times: dict[Hashable, int] = dict.fromkeys(each, 0)
        if not self.times:
            raise ValueError(f"Each {kind} needs at least one")

    @property
    def count(self) -> int:
        """Return the times for the one it's been done to least."""
        return min(self.times.values())

    def did(self, deed: Deed) -> None:
        """Count ``deed`` against the one it was done to."""
        if deed.kind == self.kind and deed.which in self.times:
            self.times[deed.which] += 1


# ----- what a game asks -----


@dataclass(frozen=True)
class Amount:
    """How much a goal asks for, by the stage; a player may be let off some of it (``ease``)."""

    first: int = 1  # at the first stage
    more: int = 0  # then this many more
    every: int = 1  # so many stages
    most: int | None = None  # before it's eased
    least: int = 1  # however much it's eased
    less: int = 0  # this many fewer
    each: int = 1  # so many steps of ease

    def at(self, stage: int, ease: int = 0) -> int:
        """Return how much stage ``stage`` (from 1) asks for, with ``ease`` steps of ease."""
        asked = self.first + self.more * ((stage - 1) // self.every)
        if self.most is not None:
            asked = min(self.most, asked)
        return max(self.least, asked - self.less * (ease // self.each))


ONCE = Amount()


@dataclass(frozen=True)
class Ask:
    """One sort of goal a game asks: how it's made, how much, and from which stage."""

    goal: Callable[[int, Random], Goal]  # given how much, and the stage's own randomness
    amount: Amount = ONCE
    first: int = 1  # the first stage that may ask it


def drawn(asks: Sequence[Ask], *, seed: int, stage: int, ease: int = 0) -> Goal:
    """Return the goal stage ``stage`` asks: one of ``asks`` that may be, by chance.

    It's the same every time for the same ``seed`` and ``stage``, however play has gone.
    """
    random = Random(f"{seed}:{stage}")  # noqa: S311 - a game's, not a secret  # nosec B311
    ask = random.choice([ask for ask in asks if stage >= ask.first])
    return ask.goal(ask.amount.at(stage, ease), random)
