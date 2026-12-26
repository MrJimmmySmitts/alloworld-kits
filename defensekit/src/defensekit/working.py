"""A tower at work: what an action asks of whoever does it, answered by a tower (no toolkit).

A battle makes a :class:`Working` for each go a tower has, and the tower's action does it through
that: who it aims at, who's near, the road in its reach, and striking, slowing, shooting and
showing. It's an arcadekit :class:`~arcadekit.actions.Doer`, so a tower can do any action that asks
no more of one: its :class:`~arcadekit.actions.Shoot`, the same as a hero's.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from functools import cached_property
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from arcadekit.actions import Action, Load
from arcadekit.core import steps
from arcadekit.projectiles import Launcher
from arcadekit.vector import Vec
from defensekit.foes import Foe
from defensekit.missiles import Missile
from defensekit.stats import ShotStats, Stats
from defensekit.targeting import pick
from defensekit.towers import Tower

if TYPE_CHECKING:
    from defensekit.battle import Battle

S = TypeVar("S", bound=Stats)


class Working(Generic[S]):
    """A tower in battle as its action sees it, for one go."""

    def __init__(self, battle: Battle[S], tower: Tower[S]) -> None:
        """Be ``tower`` in ``battle``."""
        self.battle, self.tower, self.stats = battle, tower, tower.stats

    @property
    def position(self) -> Vec:
        """Return where it stands."""
        return self.tower.position

    @cached_property
    def target(self) -> Foe | None:
        """Return the foe its aim picks, of those in its reach that it sees."""
        tower, keen = self.tower, self.stats.keen
        return pick(self.battle.horde, tower.position, self.stats.reach, tower.aim,
                    lambda foe: keen or not foe.rank.hidden)  # fmt: skip

    @property
    def near(self) -> list[Foe]:
        """Return every foe in its reach, seen or not."""
        return self.battle.horde.within(self.position, self.stats.reach)

    @property
    def road(self) -> tuple[float, ...]:
        """Return the spots of road in its reach, each how far along it is."""
        return self.tower.road(self.battle.track)

    @property
    def aimed(self) -> bool:
        """Return whether there's a foe to aim at."""
        return self.target is not None

    @property
    def way(self) -> Vec:
        """Return the way to its target (the way it faces, with none)."""
        return self.tower.facing if self.target is None else self.towards(self.target.position)

    def towards(self, spot: Vec) -> Vec:
        """Return the way to ``spot``, at length 1 (the way it faces, if it's right there)."""
        way = (spot - self.position).normalised()
        return self.tower.facing if way == Vec() else way

    def strike(self, foes: Iterable[Foe], damage: int | None = None) -> int:
        """Strike each of ``foes`` (for its own damage, unless given); return layers beaten."""
        hurts, harm = self.stats.damage if damage is None else damage, self.stats.harm
        return sum(self.battle.strike(foe, hurts, by=self.tower, harm=harm) for foe in foes)

    def affect(self, foes: Iterable[Foe]) -> None:
        """Slow and stun each of ``foes`` as its numbers say."""
        stats = self.stats
        for foe in foes:
            foe.slow_down(stats.slow, steps(stats.slow_for))  # (for no time: not at all)
            foe.stun(steps(stats.stun_for))

    def flash(self, look: str, *points: Vec, size: float = 0.0) -> None:
        """Show a ``look`` for a moment."""
        self.battle.flashes.add(look, *points, size=size)

    # ----- shooting -----

    def power(self, tags: tuple[Any, ...]) -> float:
        """Return 1: its tiers change its numbers, and nothing raises only what's tagged."""
        del tags
        return 1.0

    def armed(self, load: Load, tags: tuple[Any, ...]) -> Launcher:
        """Return how it shoots, loaded with ``load``.

        Raises:
            TypeError: if its numbers aren't those of one that shoots.
        """
        if not isinstance(self.stats, ShotStats):
            raise TypeError(f"{self.tower.kind.key!r} needs ShotStats to shoot")
        return load.on(self.stats.launcher(), self.power(tags))

    def loose(self, action: Action[Any, Any]) -> None:
        """Shoot, as ``action`` loads its shots, to meet its target where it'll be by then."""
        launcher, stats = action.launcher(self), self.stats
        self.tower.facing = self.leading(launcher.speed)
        for shot in launcher.shots(self.position, self.tower.facing, ""):
            shot.steps_left = math.ceil(launcher.range / shot.speed)  # (never short of its range)
            burst = 0.0
            if isinstance(stats, ShotStats):
                shot.position += shot.way * stats.muzzle
                burst = stats.burst
            self.battle.flying.append(Missile(shot, self, burst, action.load.damage))

    def leading(self, speed: float) -> Vec:
        """Return the way to where its target will be when something at ``speed`` gets there."""
        target = self.target
        if target is None:
            return self.tower.facing
        flight = (target.position - self.position).length / speed
        walked = target.rank.speed * target.pace * flight
        return self.towards(self.battle.track.at(target.distance + walked))
