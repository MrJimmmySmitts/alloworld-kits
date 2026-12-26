"""Named combos: deeds done one after another, each soon after the last (no toolkit).

A :class:`Combo` is a rule always in force, asked at every :class:`~arcadekit.deeds.Deed` whether
it's just been made. Three sorts cover most: :class:`InOrder` (a rune, then the stairs),
:class:`Different` (three different monsters) and :class:`Same` (one of them three times). Another
is a class of the game's own.

A :class:`Chain` keeps the deeds and does the asking. Too long after the last, a deed starts the
chain again, and so does a combo made. The first combo to say yes is the one made, so put the
harder ones first. Some kinds may be ``passing``: they keep a chain going without breaking a
combo, and only a combo that names one sees it::

    chain = Chain(
        (Different("Ambush", 3000, "monster", 3), InOrder("Charge", 1000, ("wall", "monster"))),
        seconds=3,
        passing=("wall",),
    )
    made = chain.did(Deed("monster", 0), game.ticks)
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from itertools import pairwise

from arcadekit.core import steps
from arcadekit.deeds import Deed
from arcadekit.rules import Rule


@dataclass(frozen=True)
class Done:
    """A deed in a chain, and the tick it was done."""

    deed: Deed
    tick: int


@dataclass(frozen=True)
class Combo(Rule):
    """A named run of deeds, and what it's worth."""

    name: str
    worth: int

    @property
    @abstractmethod
    def kinds(self) -> Collection[str]:
        """Return the kinds of deed it looks for."""

    @abstractmethod
    def made(self, run: tuple[Done, ...]) -> bool:
        """Return whether ``run`` (the deeds it sees, the last just done) ends in it."""


@dataclass(frozen=True)
class InOrder(Combo):
    """Certain deeds in order: any of a kind, or one deed exactly."""

    wanted: tuple[str | Deed, ...]
    within: float | None = None  # seconds at most between two of them, if less than the chain's

    @property
    def kinds(self) -> Collection[str]:
        """Return the kinds in it."""
        return {each.kind if isinstance(each, Deed) else each for each in self.wanted}

    def made(self, run: tuple[Done, ...]) -> bool:
        """Return whether the last deeds are those wanted, each soon enough."""
        last = run[-len(self.wanted) :]
        if len(last) < len(self.wanted):
            return False
        if not all(done.deed.matches(each) for done, each in zip(last, self.wanted, strict=True)):
            return False
        gaps = (after.tick - before.tick for before, after in pairwise(last))
        return self.within is None or all(gap <= steps(self.within) for gap in gaps)


@dataclass(frozen=True)
class Different(Combo):
    """So many different ones of a kind, in any order."""

    kind: str
    count: int

    @property
    def kinds(self) -> Collection[str]:
        """Return its kind."""
        return {self.kind}

    def made(self, run: tuple[Done, ...]) -> bool:
        """Return whether the last ones were all of the kind, no two the same."""
        return _of(self.kind, self.count, run) == self.count


@dataclass(frozen=True)
class Same(Combo):
    """The same one of a kind, so many times."""

    kind: str
    count: int

    @property
    def kinds(self) -> Collection[str]:
        """Return its kind."""
        return {self.kind}

    def made(self, run: tuple[Done, ...]) -> bool:
        """Return whether the last ones were all the same one."""
        return _of(self.kind, self.count, run) == 1


def _of(kind: str, count: int, run: tuple[Done, ...]) -> int:
    """Return how many different ones the last ``count`` were, if all were ``kind`` (else 0)."""
    last = [done.deed for done in run[-count:]]
    if len(last) < count or any(deed.kind != kind for deed in last):
        return 0
    return len(set(last))


class Chain:
    """The deeds done one after another, so far."""

    def __init__(
        self, combos: Iterable[Combo], *, seconds: float = 3.0, passing: Collection[str] = ()
    ) -> None:
        """Watch for ``combos``, with ``seconds`` at most from one deed to the next."""
        self.combos = tuple(combos)
        self.seconds = seconds
        self.passing = frozenset(passing)
        self.run: list[Done] = []

    def did(self, deed: Deed, tick: int) -> Combo | None:
        """Hear of ``deed`` at ``tick``; return the combo it makes, if any."""
        if self.run and tick - self.run[-1].tick > steps(self.seconds):
            self.clear()
        self.run.append(Done(deed, tick))
        made = next((combo for combo in self.combos if combo.made(self._seen(combo))), None)
        if made:
            self.clear()
        return made

    def clear(self) -> None:
        """Start again."""
        self.run.clear()

    def _seen(self, combo: Combo) -> tuple[Done, ...]:
        """Return the deeds ``combo`` sees: all but the passing ones it doesn't name."""
        unseen = self.passing.difference(combo.kinds)
        return tuple(done for done in self.run if done.deed.kind not in unseen)
