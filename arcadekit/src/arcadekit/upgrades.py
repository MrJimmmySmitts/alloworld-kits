"""Level-ups in a run, and the upgrades offered at each: pick one of three, as roguelites do.

A run's experience climbs a level curve (:class:`~arcadekit.growth.Levels`); each
level it reaches is a level-up to choose for (:class:`Climb`). For each, the game
offers a few upgrades from its pool (:meth:`Upgrades.offer`): drawn by their
rarity's weight from those that can still be taken (not yet taken their most
times, and with any they need taken first), none twice in one offer, from the
game's seeded random, so a run replays exactly. A :class:`Choice` is the offer on
screen: the one picked out, moved left and right, and taken. What an upgrade does
is the game's: it's a key, a name and words. No toolkit.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum

from arcadekit.growth import Levels, Progress

OFFERED = 3
"""How many upgrades an offer has, unless the game says."""


class Rarity(Enum):
    """How often an upgrade comes up: its weight against the others'."""

    COMMON = "common"
    RARE = "rare"
    EPIC = "epic"

    @property
    def weight(self) -> int:
        """Return how much more often it comes up than another, by weight."""
        return WEIGHTS[self]


WEIGHTS: Mapping[Rarity, int] = {Rarity.COMMON: 60, Rarity.RARE: 30, Rarity.EPIC: 10}


@dataclass(frozen=True)
class Upgrade:
    """An upgrade: its key, its name and what it does in words, how rare, how often taken."""

    key: str
    name: str
    text: str = ""
    rarity: Rarity = Rarity.COMMON
    most: int = 1
    """How many times it can be taken (each time it stacks)."""
    needs: tuple[str, ...] = ()
    """The upgrades to take first."""


@dataclass
class Upgrades:
    """A game's pool of upgrades, and how many times each has been taken this run."""

    pool: dict[str, Upgrade]
    taken: dict[str, int] = field(default_factory=dict)

    @classmethod
    def of(cls, upgrades: Iterable[Upgrade]) -> Upgrades:
        """Return a pool of ``upgrades``, none taken.

        Raises:
            ValueError: if two share a key, or one needs an upgrade not in the pool.
        """
        pool: dict[str, Upgrade] = {}
        for upgrade in upgrades:
            if upgrade.key in pool:
                raise ValueError(f"two upgrades keyed {upgrade.key!r}")
            pool[upgrade.key] = upgrade
        for upgrade in pool.values():
            missing = [need for need in upgrade.needs if need not in pool]
            if missing:
                raise ValueError(f"{upgrade.key!r} needs {missing}, not in the pool")
        return cls(pool)

    def count(self, key: str) -> int:
        """Return how many times ``key`` has been taken."""
        return self.taken.get(key, 0)

    def can_take(self, key: str) -> bool:
        """Return whether ``key`` can be taken (again): not at its most, its needs taken."""
        upgrade = self.pool[key]
        if self.count(key) >= upgrade.most:
            return False
        return all(self.count(need) for need in upgrade.needs)

    def offer(self, rng: random.Random, count: int = OFFERED) -> list[Upgrade]:
        """Return up to ``count`` different upgrades that can be taken, drawn by weight."""
        left = [upgrade for upgrade in self.pool.values() if self.can_take(upgrade.key)]
        offered: list[Upgrade] = []
        while left and len(offered) < count:
            pick = rng.choices(left, weights=[up.rarity.weight for up in left])[0]
            left.remove(pick)
            offered.append(pick)
        return offered

    def take(self, key: str) -> Upgrade:
        """Take ``key`` once more; return it.

        Raises:
            ValueError: if it can't be taken.
        """
        if not self.can_take(key):
            raise ValueError(f"{key!r} can't be taken now")
        self.taken[key] = self.count(key) + 1
        return self.pool[key]


@dataclass
class Climb:
    """A run's experience on a level curve, and the level-ups not yet chosen for."""

    levels: Levels
    xp: int = 0
    reached: int = 1
    """The level whose level-ups have all been counted."""

    @property
    def progress(self) -> Progress:
        """Return the run's experience and level (and how far into the next)."""
        return Progress(self.levels, self.xp)

    def gain(self, xp: int) -> int:
        """Add ``xp`` experience; return how many levels it reached (each a level-up)."""
        self.xp += max(xp, 0)
        level = self.progress.level
        new, self.reached = level - self.reached, max(level, self.reached)
        return max(new, 0)


@dataclass
class Choice:
    """An offer on screen: its options and the one picked out (moved, then taken)."""

    options: list[Upgrade]
    at: int = 0

    def move(self, by: int) -> None:
        """Pick out the option ``by`` along (round from the last to the first)."""
        if self.options:
            self.at = (self.at + by) % len(self.options)

    def point(self, index: int | None) -> None:
        """Pick out the option at ``index`` (``None`` or out of range: no change)."""
        if index is not None and 0 <= index < len(self.options):
            self.at = index

    @property
    def picked(self) -> Upgrade | None:
        """Return the option picked out (``None`` for an empty offer)."""
        return self.options[self.at] if self.options else None
