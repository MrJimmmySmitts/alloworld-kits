"""What's left on the road for foes to walk into: a :class:`Trap` (no toolkit).

It lies where it was laid (:meth:`~defensekit.battle.Battle.lay`), and does the same to each foe
that comes to it, once each: brambles that prick and slow, a puddle of oil, a row of spikes. It's
spent after so many foes, or when its time's up; one with no end of time (``life`` 0) lasts till
the battle is calm again.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from arcadekit.entities import Entity
from arcadekit.vector import Vec

if TYPE_CHECKING:
    from defensekit.battle import Battle
    from defensekit.towers import Tower

NEAR = 0.4
"""How near along the road, in units, a foe must be to walk into one."""


@dataclass(eq=False)
class Trap(Entity):
    """One trap, ``distance`` along the road."""

    distance: float
    position: Vec
    foes: int  # how many more it catches
    damage: int = 1
    slow: float = 1.0  # the share of its speed it leaves a foe
    slow_for: int = 0  # steps
    stun_for: int = 0  # steps
    life: int = 0  # steps left (0 when it's laid: no end)
    harm: str = ""  # its kind of harm, which some ranks shrug off
    by: Tower[Any] | None = None  # whose it is
    near: float = NEAR
    caught: set[int] = field(default_factory=set)  # the foes it has had already, by number

    def step(self, battle: Battle[Any]) -> bool:
        """Lie there a step, catching whoever comes; return whether it's spent."""
        if self.life:
            self.life -= 1
            if not self.life:
                return True
        for foe in list(battle.horde.foes):
            if foe.number in self.caught or abs(foe.distance - self.distance) > self.near:
                continue
            self.caught.add(foe.number)
            foe.slow_down(self.slow, self.slow_for)  # (first: what a beaten one becomes is too)
            foe.stun(self.stun_for)
            battle.strike(foe, self.damage, by=self.by, harm=self.harm)
            self.foes -= 1
            if self.foes <= 0:
                return True
        return False
