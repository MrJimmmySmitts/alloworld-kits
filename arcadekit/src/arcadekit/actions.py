"""What can be done in a game, by whoever does it (no toolkit).

An :class:`Action` is one thing whole: its key, its name, its tags, and what doing it does. It
never changes, and never knows who's doing it, only what it asks of them: so a player, an enemy
and a tower can all do the same one, each as hard as they are strong (:class:`Strength`).

* To do one, ask whether there's any point now (:meth:`Action.ready`), then
  :meth:`~Action.land` it. When it may be done again is its doer's to say.
* What it makes of its doer's own launcher is its :class:`Load`: a heavy shot is the same shot,
  loaded to hit harder and fly slower.
* A :class:`Shoot` is the plainest: it looses its doer's shots, loaded its way.

A game's own actions say what they need of a doer: its type is the first of the two an action is
of. Shooting needs a :class:`Doer`, who aims; in a game with nothing to aim at, it's whoever can do
what the action asks (a puzzle, say, with a charm used on it). One that asks less can be done by
anyone who'd do for one that asks more. The second is its tags' (:mod:`arcadekit.tags`).
"""

from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass, replace
from typing import Any, Generic, Protocol, TypeVar

from arcadekit.element import Element
from arcadekit.projectiles import Launcher
from arcadekit.vector import Vec


@dataclass(frozen=True)
class Load:
    """What an action makes of its doer's own launcher: times its damage, wait, cost and so on."""

    damage: float = 1.0
    wait: float = 1.0
    cost: float = 1.0
    radius: float = 1.0
    speed: float = 1.0
    push: float = 1.0
    far: float = 0.0  # units they go (0: as far as they do)
    hold: float = 1.0  # times how long they stun, and guard, what they hit
    seeks: bool = False  # they curve to whoever they're for

    def on(self, launcher: Launcher, power: float = 1.0, *, seeker: str = "") -> Launcher:
        """Return ``launcher`` loaded so, at ``power`` (``seeker``: its kind that curves)."""
        return replace(
            launcher,
            wait=launcher.wait * self.wait,
            damage=max(round(launcher.damage * power * self.damage), 1),
            cost=round(launcher.cost * self.cost), radius=launcher.radius * self.radius,
            speed=launcher.speed * self.speed, push=launcher.push * self.push,
            range=self.far or launcher.range, guard=launcher.guard * self.hold,
            stun=launcher.stun * self.hold, kind=seeker if self.seeks else launcher.kind,
        )  # fmt: skip


T = TypeVar("T")
T_contra = TypeVar("T_contra", contravariant=True)


class Strength(Protocol[T_contra]):
    """How strong whoever does it is: all an action needs to say what it would do."""

    def power(self, tags: tuple[T_contra, ...]) -> float:
        """Return how many times its own numbers something tagged ``tags`` does."""

    def armed(self, load: Load, tags: tuple[T_contra, ...]) -> Launcher:
        """Return their launcher, loaded with ``load``, for something tagged ``tags``."""


class Doer(Strength[T_contra], Protocol[T_contra]):
    """Whoever's doing it, in a game where they aim: the least one who shoots can be asked."""

    @property
    def position(self) -> Vec:
        """Return where they are."""

    @property
    def way(self) -> Vec:
        """Return the way they aim (length 1)."""

    @property
    def aimed(self) -> bool:
        """Return whether they've anything to aim at."""

    def loose(self, action: Action[Any, Any]) -> None:
        """Shoot, as ``action`` loads their launcher, the way they aim."""


By_contra = TypeVar("By_contra", contravariant=True)
Aims_contra = TypeVar("Aims_contra", bound=Doer[Any], contravariant=True)


@dataclass(frozen=True, kw_only=True)
class Action(Element, Generic[By_contra, T]):
    """Something that can be done, whoever does it."""

    key: str
    name: str
    tags: tuple[T, ...] = ()
    load: Load = Load()  # what it makes of its doer's launcher

    def launcher(self, by: Strength[T]) -> Launcher:
        """Return the launcher of whoever it's ``by``, loaded with it."""
        return by.armed(self.load, self.tags)

    def ready(self, by: By_contra) -> bool:
        """Return whether there's any point doing it now (always, unless it says)."""
        del by
        return True

    @abstractmethod
    def land(self, by: By_contra) -> None:
        """Do it."""


@dataclass(frozen=True, kw_only=True)
class Shoot(Action[Aims_contra, T]):
    """Shots, the way their doer aims."""

    def ready(self, by: Aims_contra) -> bool:
        """Return whether there's anything to shoot at."""
        return by.aimed

    def land(self, by: Aims_contra) -> None:
        """Loose them."""
        by.loose(self)
