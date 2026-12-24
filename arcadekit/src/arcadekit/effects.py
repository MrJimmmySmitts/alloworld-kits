"""Timed effects counted in a game's fixed steps: buffs, shields, stuns, burns (no toolkit).

An :class:`Effect` is one thing on someone for a while: what kind it is (its ``key``), the steps
it has left, and what it does each step (:meth:`Effect.act`, most nothing). When another of its
kind comes along, the two settle which stays (:meth:`Effect.meet`). One that takes health now and
then, whoever it's on, is a :class:`Wearing`. The usual ones are in :mod:`arcadekit.conditions`,
and a game makes its own by inheriting from either.

:class:`Effects` is all that's on someone now, one of each kind. :meth:`Effects.step`, called once
a step, has each act, counts it down and ends those that run out (:meth:`Effects.tick` only
counts). An effect may also carry charges (a shield's blocks): :meth:`Effects.use` spends one,
and the effect ends with the last, even with steps left. Counting in steps, not seconds, keeps
a game's replays exact.

A game that only wants to know whether something's on needs no class for it: a key of its own (an
enum member, say) and :meth:`Effects.start`.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import ClassVar, Generic, Protocol, TypeVar

from arcadekit.core import STEPS_A_SECOND
from arcadekit.element import Element

K = TypeVar("K", bound=Hashable)


class Host(Protocol):
    """What an effect needs of whoever it's on: their health, and what a burn takes of it."""

    health: int
    burns: int

    @property
    def alive(self) -> bool:
        """Return whether they have health left."""


@dataclass(frozen=True)
class Worn:
    """Health an effect took: which effect's key, how much, and whose doing it was."""

    key: Hashable
    lost: int
    by: object = None


@dataclass
class Effect(Element):
    """Something on someone for a while."""

    turn: ClassVar[int] = 0  # when in a step it acts, among the others on them: lowest first

    left: int  # steps
    charges: int = field(default=0, kw_only=True)  # uses, the last of which ends it (0: any)
    endless: bool = field(default=False, kw_only=True)  # it's on till it's ended, or used up

    @property
    @abstractmethod
    def key(self) -> Hashable:
        """Return what kind it is: there's one of each on someone at most."""

    def meet(self, newer: Effect) -> Effect:
        """Return which stays on, this or a ``newer`` of its kind: the one that lasts longer."""
        if self.endless:
            return self
        return newer if newer.endless or newer.left > self.left else self

    def act(self, host: Host) -> Sequence[Worn]:
        """Do what it does to ``host`` each step (most: nothing); return what it took."""
        del host
        return ()

    def over(self) -> None:
        """Have it end this step, once it has acted."""
        self.left, self.endless = 0, False


@dataclass
class Timer(Effect):
    """An effect that does nothing itself: the game asks whether it's on."""

    of: Hashable = None

    @property
    def key(self) -> Hashable:
        """Return the key it was started with."""
        return self.of


class Wearing(Effect):
    """An effect that takes health every so often: a burn, a poison."""

    def act(self, host: Host) -> Sequence[Worn]:
        """Take what's due from ``host``, and be over if they're down."""
        worn = []
        if host.alive and self.due():
            for harm, by in self.harms(host):
                lost = min(harm, host.health)
                host.health -= lost
                worn.append(Worn(self.key, lost, by))
            if not host.alive:
                self.over()
        return worn

    @abstractmethod
    def due(self) -> bool:
        """Return whether it hurts this step (asked once a step)."""

    @abstractmethod
    def harms(self, host: Host) -> Iterable[tuple[int, object]]:
        """Return each harm it does to ``host`` when it's due, and whose doing it is."""


class Effects(Generic[K]):
    """The effects on something now, one of each kind."""

    def __init__(self, kinds: Mapping[K, Callable[[int], Effect]] | None = None) -> None:
        """Start with none; ``kinds``: what makes the effect for a key :meth:`start` is given."""
        self._kinds = kinds or {}
        self._on: dict[Hashable, Effect] = {}

    @property
    def left(self) -> Mapping[Hashable, int]:
        """Return the steps each effect on has left, by its key, to read."""
        return MappingProxyType({key: effect.left for key, effect in self._on.items()})

    # ----- putting them on -----

    def start(self, key: K, steps: int, charges: int = 0) -> None:
        """Start ``key``'s effect afresh for ``steps``, with ``charges`` to use (0: none)."""
        if steps <= 0:
            return
        kind = self._kinds.get(key)
        effect = Timer(steps, key) if kind is None else kind(steps)
        effect.charges = max(charges, 0)
        self.replace(effect)

    def put(self, effect: Effect) -> None:
        """Put ``effect`` on; if one of its kind is, they settle which stays."""
        if effect.left <= 0 and not effect.endless:
            return
        on = self._on.get(effect.key)
        self._on[effect.key] = effect if on is None else on.meet(effect)

    def replace(self, effect: Effect) -> None:
        """Put ``effect`` on in place of any of its kind."""
        self._on[effect.key] = effect

    def copied(self) -> Effects[K]:
        """Return the same effects for another, each going its own way from now on."""
        other = Effects(self._kinds)
        other._on = {key: copy(effect) for key, effect in self._on.items()}
        return other

    # ----- each step -----

    def step(self, host: Host) -> list[Worn]:
        """Have every effect act on ``host``, then count it down; return what they took."""
        acting = sorted(self._on.values(), key=lambda effect: effect.turn)
        worn = [each for effect in acting for each in effect.act(host)]
        self.tick()
        return worn

    def tick(self, *only: Hashable) -> None:
        """Count every effect (or ``only`` these) down a step, ending those that run out."""
        for key in only or tuple(self._on):
            effect = self._on.get(key)
            if effect is None or effect.endless:
                continue
            effect.left -= 1
            if effect.left <= 0:
                self.end(key)

    # ----- asking after them -----

    def on(self, key: Hashable) -> bool:
        """Return whether ``key``'s effect is on now."""
        return key in self._on

    def get(self, key: Hashable) -> Effect | None:
        """Return ``key``'s effect, if it's on."""
        return self._on.get(key)

    def use(self, key: Hashable) -> bool:
        """Spend one of ``key``'s charges, if it's on; return whether it was on.

        An effect with no charges is only checked; one with charges ends with the last.
        """
        effect = self._on.get(key)
        if effect is None:
            return False
        if effect.charges > 0:
            effect.charges -= 1
            if effect.charges == 0:
                self.end(key)
        return True

    def charges_left(self, key: Hashable) -> int:
        """Return the charges ``key``'s effect has left (0 if it's off or has none)."""
        effect = self._on.get(key)
        return 0 if effect is None else effect.charges

    def seconds_left(self, key: Hashable) -> int:
        """Return the whole seconds ``key``'s effect has left, rounded up (0 if it's off)."""
        effect = self._on.get(key)
        return 0 if effect is None else -(-effect.left // STEPS_A_SECOND)

    def shown(self, order: Iterable[K]) -> list[tuple[K, int]]:
        """Return each effect on, in ``order``, with the whole seconds it has left."""
        return [(key, self.seconds_left(key)) for key in order if key in self._on]

    def end(self, key: Hashable) -> Effect | None:
        """End ``key``'s effect now; return it, if it was on."""
        return self._on.pop(key, None)
