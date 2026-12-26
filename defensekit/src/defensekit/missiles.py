"""A shot that lands on foes in layers: a :class:`Missile` (no toolkit).

It flies as every shot of arcadekit's does (:meth:`arcadekit.projectiles.Shot.fly`), off the field
or to the end of its range, and lands on each foe it passes, once each, until it has gone through
as many as it pierces. What's left of a foe it beat is another foe, which it can land on next. One
that bursts strikes everyone near as well, each time it lands.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from arcadekit.projectiles import Shot
from arcadekit.vector import Vec
from defensekit.stats import ShotStats

if TYPE_CHECKING:
    from defensekit.battle import Battle
    from defensekit.foes import Foe
    from defensekit.working import Working

BURST = "burst"
"""The look of a burst's flash."""


@dataclass(eq=False)
class Missile:
    """One shot of a tower's in the air."""

    shot: Shot
    by: Working[Any]  # the tower as it was when it shot: a tier bought since changes nothing
    burst: float = 0.0  # across (0: none)
    loaded: float = 1.0  # times its burst's damage

    @property
    def position(self) -> Vec:
        """Return where it is."""
        return self.shot.position

    def fly(self, battle: Battle[Any]) -> bool:
        """Go on a step, landing on whoever it passes; return whether it's spent."""
        shot = self.shot
        left, top, right, bottom = battle.field.area
        if not shot.fly(lambda at: not (left <= at.x <= right and top <= at.y <= bottom)):
            return True
        for foe in list(battle.horde.foes):
            if foe.number not in shot.struck and foe.in_reach(shot.position, shot.radius):
                self._land(battle, foe)
                if shot.spent:
                    return True
        return False

    def _land(self, battle: Battle[Any], foe: Foe) -> None:
        shot, by, stats = self.shot, self.by, self.by.stats
        shot.struck.add(foe.number)
        by.affect([foe])
        by.strike([foe], shot.damage)
        if self.burst and isinstance(stats, ShotStats):
            near = battle.horde.within(shot.position, self.burst / 2)
            by.strike(near, round(stats.burst_damage * self.loaded))
            by.flash(BURST, shot.position, size=self.burst)
