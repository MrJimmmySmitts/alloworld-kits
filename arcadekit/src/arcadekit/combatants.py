"""An entity with a fighter for its body: :class:`Combatant` (no toolkit).

A game's hero and its enemies each have more to them than a :class:`~arcadekit.combat.Fighter`
(a mind, attacks, what they drop), so they have one instead of being one. A combatant is
where its fighter is, and as big.
"""

from __future__ import annotations

from arcadekit.combat import Fighter
from arcadekit.entities import Entity
from arcadekit.vector import Vec


class Combatant(Entity):
    """Something that fights with a :class:`~arcadekit.combat.Fighter` of its own."""

    fighter: Fighter

    @property
    def position(self) -> Vec:
        """Return where its fighter is."""
        return self.fighter.position

    @position.setter
    def position(self, spot: Vec) -> None:
        self.fighter.position = spot

    @property
    def radius(self) -> float:
        """Return how big its fighter is."""
        return self.fighter.radius

    @radius.setter
    def radius(self, radius: float) -> None:
        self.fighter.radius = radius
