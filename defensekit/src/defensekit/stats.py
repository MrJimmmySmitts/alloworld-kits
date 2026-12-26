"""A tower's numbers, and what a tier does to them (no toolkit).

:class:`Stats` are every tower's: how far it reaches, how long it waits, and what it does to a foe
it hits (hurt it, slow it, stun it). One that shoots has :class:`ShotStats`, one that casts a bolt
:class:`BoltStats`, one that leaves traps :class:`TrapStats`, one that earns :class:`EarnStats`; a
game adds its own the same way.

A tier changes them with :func:`sets`, :func:`adds` and :func:`times`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from arcadekit.projectiles import Launcher
from defensekit.tiers import Change


@dataclass(frozen=True)
class Stats:
    """What a tower does, as bought so far: the numbers they all have. Times are seconds."""

    reach: float  # units
    wait: float = 1.0  # between one go and the next
    damage: int = 1
    harm: str = ""  # its kind of harm, which some ranks shrug off
    slow: float = 1.0  # the share of its speed it leaves a foe (1: all of it)
    slow_for: float = 0.0
    stun_for: float = 0.0
    keen: bool = False  # it sees the hidden
    pays: int = 1  # times over, for what's beaten within its reach, whoever beats it


@dataclass(frozen=True)
class ShotStats(Stats):
    """One that shoots."""

    shots: int = 1  # at once
    spread: float = 0.0  # degrees, across them all
    pierce: int = 1  # foes one goes through
    speed: float = 14.0  # units a second
    size: float = 0.5  # how near a foe one must pass
    beyond: float = 1.5  # units it flies past the tower's reach
    muzzle: float = 0.5  # how far from the tower's middle it starts
    burst: float = 0.0  # across the burst where it lands (0: none)
    burst_damage: int = 0

    def launcher(self) -> Launcher:
        """Return how it shoots."""
        return Launcher(
            self.speed, self.damage, wait=self.wait, range=self.reach + self.beyond,
            radius=self.size, pierce=self.pierce - 1, count=self.shots, spread=self.spread,
        )  # fmt: skip


@dataclass(frozen=True)
class BoltStats(Stats):
    """One that casts a bolt."""

    leaps: int = 0  # to other foes, after the first
    leap: float = 2.0  # units, at most, each


@dataclass(frozen=True)
class TrapStats(Stats):
    """One that leaves traps on the road."""

    foes: int = 1  # each trap catches
    traps: int = 1  # left at once
    most: int = 8  # of its own on the road (0: any)
    lasts: float = 20.0  # seconds each lies there (0: till the battle's calm)


@dataclass(frozen=True)
class EarnStats(Stats):
    """One that brings something in after each wave held."""

    gold: int = 0
    interest: float = 0.0  # a share of the coin kept
    mends: int = 0  # lives


@dataclass(frozen=True)
class AidStats(Stats):
    """One that strengthens the towers in its reach (:mod:`defensekit.aiding`)."""

    quickens: float = 1.0  # the share of their wait it leaves them (0.8: a fifth less)
    lengthens: float = 0.0  # units more reach
    sharpens: int = 0  # more damage, to those that do any
    reveals: bool = False  # they see the hidden


def sets(**numbers: Any) -> Change:
    """Return the change that makes each of ``numbers`` what's given."""
    return lambda stats: replace(stats, **numbers)


def adds(**numbers: float) -> Change:
    """Return the change that puts each of ``numbers`` up by what's given."""
    return lambda stats: replace(stats, **{k: getattr(stats, k) + n for k, n in numbers.items()})


def times(**numbers: float) -> Change:
    """Return the change that multiplies each of ``numbers`` by what's given."""
    return lambda stats: replace(stats, **{k: getattr(stats, k) * n for k, n in numbers.items()})
