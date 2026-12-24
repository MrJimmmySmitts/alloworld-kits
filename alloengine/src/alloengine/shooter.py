"""An entity that fights, and can do any action that shoots: :class:`Shooter` (no toolkit).

It's the plainest doer an :class:`~arcadekit.actions.Action` can be asked of: a fighter, a
launcher of its own, and the way it aims. A player's and an enemy's are the same, so either can do
the other's actions. A game's own inherits from it for more (what makes it stronger, say:
:meth:`Shooter.power`).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from arcadekit.actions import Action, Load
from arcadekit.collide import Ball
from arcadekit.combat import Fighter
from arcadekit.combatants import Combatant
from arcadekit.projectiles import Launcher, Shot, Weapon
from arcadekit.vector import Vec


class Shooter(Combatant):
    """A fighter with a launcher, who does actions."""

    def __init__(
        self, spot: Vec, radius: float, health: int, *, team: str, launcher: Launcher, way: Vec
    ) -> None:
        """Stand at ``spot`` on ``team``'s side, aiming ``way``."""
        self.fighter = Fighter(Ball(spot, Vec(), radius), health, team)
        self.own = launcher
        self.weapon = Weapon(launcher)
        self._way = way
        self._loosed: list[Shot] = []

    @property
    def way(self) -> Vec:
        """Return the way it aims (length 1)."""
        return self._way

    @way.setter
    def way(self, way: Vec) -> None:
        self._way = way.normalised()

    @property
    def aimed(self) -> bool:
        """Return whether it's aiming anywhere."""
        return self.way.length > 0

    def power(self, tags: tuple[Any, ...]) -> float:
        """Return how many times its own numbers something tagged ``tags`` does: once."""
        del tags
        return 1.0

    def armed(self, load: Load, tags: tuple[Any, ...]) -> Launcher:
        """Return its own launcher, loaded with ``load``."""
        return load.on(self.own, self.power(tags))

    def loose(self, action: Action[Any, Any]) -> None:
        """Shoot, as ``action`` loads its launcher."""
        self.weapon.launcher = action.launcher(self)
        self._loosed += self.weapon.fire(self.position, self.way, team=self.fighter.team)

    def tick(self) -> None:
        """Count its wait and its effects down a step."""
        self.weapon.tick()
        self.fighter.effects.step(self.fighter)

    def does(self, action: Action[Any, Any]) -> Sequence[Shot]:
        """Do ``action`` if it can be done now, its wait over; return the shots it loosed."""
        if not self.weapon.ready or not action.ready(self):
            return ()
        action.land(self)
        loosed, self._loosed = self._loosed, []
        return loosed
