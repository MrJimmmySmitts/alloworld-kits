"""What towers do, ready made: each an action, done with a tower's own numbers (no toolkit).

* A tower that shoots does arcadekit's own :class:`~arcadekit.actions.Shoot`, with
  :class:`~defensekit.stats.ShotStats`.
* A :class:`Pulse` is round the tower: everyone in its reach, seen or not.
* A :class:`Bolt` strikes the foe it aims at, and leaps on from foe to foe.
* A :class:`Lay` leaves traps on the road in its reach.
* A :class:`Sweep` isn't a tower's but the player's: everyone on the road at once, for a
  :class:`~arcadekit.powers.Power`.

Each shows a flash that looks as its ``key`` says. A game's own is an :class:`Attack` too.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass
from typing import Any, ClassVar

from arcadekit.actions import Action
from arcadekit.core import steps
from defensekit.battle import Battle
from defensekit.stats import BoltStats, Stats, TrapStats
from defensekit.targeting import chain
from defensekit.traps import Trap
from defensekit.working import Working


@dataclass(frozen=True, kw_only=True)
class Attack(Action[Working[Any], str], ABC):
    """Something a tower does each time it's ready."""

    needs: ClassVar[type[Stats]] = Stats  # the numbers a tower must have to do it


class Pulse(Attack):
    """Strike everyone near, then slow and stun those left."""

    def ready(self, by: Working[Any]) -> bool:
        """Return whether anyone's near."""
        return bool(by.near)

    def land(self, by: Working[Any]) -> None:
        """Strike them, then affect whoever's near after."""
        by.strike(by.near)
        by.affect(by.near)
        by.flash(self.key, by.position, size=by.stats.reach)


class Bolt(Attack):
    """Strike the foe it aims at, and leap on to the nearest to it, and so on."""

    needs = BoltStats

    def ready(self, by: Working[Any]) -> bool:
        """Return whether there's a foe to aim at."""
        return by.aimed

    def land(self, by: Working[BoltStats]) -> None:
        """Strike each it leaps to, in turn."""
        target, stats = by.target, by.stats
        if target is None:
            return
        by.tower.facing = by.way
        struck = chain(by.battle.horde, target, stats.leaps, stats.leap)
        points = (by.position, *(foe.position for foe in struck))
        for foe in struck:
            by.affect([foe])  # (first: what a beaten foe becomes is stunned as it was)
            by.strike([foe])
        by.flash(self.key, *points)


class Lay(Attack):
    """Leave traps on the road in reach, anywhere on it."""

    needs = TrapStats

    def ready(self, by: Working[Any]) -> bool:
        """Return whether there's road in reach, and anyone to come along it."""
        return bool(by.road) and not by.battle.horde.clear

    def land(self, by: Working[TrapStats]) -> None:
        """Leave them, its oldest giving way past its most."""
        battle, stats = by.battle, by.stats
        for _ in range(stats.traps):
            distance = battle.random.choice(by.road)
            trap = Trap(
                distance, battle.track.at(distance), stats.foes, stats.damage, stats.slow,
                steps(stats.slow_for), steps(stats.stun_for), steps(stats.lasts), stats.harm,
                by.tower,
            )  # fmt: skip
            battle.lay(trap, stats.most)
            by.tower.facing = by.towards(trap.position)


@dataclass(frozen=True, kw_only=True)
class Sweep(Action[Battle[Any], str]):
    """Strike everyone on the road, wherever they are, then stun those left."""

    damage: int = 1
    harm: str = ""
    stun_for: float = 0.0  # seconds
    size: float = 30.0  # how far its flash spreads from the road's end, and for how long
    seconds: float = 0.8

    def land(self, by: Battle[Any]) -> None:
        """Do it, whoever's there."""
        for foe in list(by.horde.foes):
            by.strike(foe, self.damage, harm=self.harm)
        for foe in by.horde.foes:  # (after: those a layer came off are new)
            foe.stun(steps(self.stun_for))
        by.flashes.add(self.key, by.track.end, size=self.size, seconds=self.seconds)
