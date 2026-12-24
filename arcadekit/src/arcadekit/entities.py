"""What's there in a game, and who's within reach (no toolkit).

An :class:`Entity` is anything with a place and a size: a fighter, a shot, a pickup, a chest.
Each says how it's measured, so one question does for them all, whatever they are:

* :func:`in_reach` is which of them are within reach of a spot, and :meth:`Entity.in_reach`
  whether one is.
* :func:`nearest` is the one closest to it.
* :meth:`Entity.way_from` is the way to one from there, to shove it or to go after it.

One that's hurt and moved about by a :class:`~arcadekit.combat.Fighter` of its own is a
:class:`~arcadekit.combatants.Combatant`.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TypeVar

from arcadekit.element import Element
from arcadekit.vector import Vec


class Entity(Element):
    """Something that's there: it has a place, and a size (none, unless it says)."""

    # A dataclass that inherits this makes ``position`` one of its own fields; anything else,
    # a property that can be set.
    position: Vec
    radius: float = 0.0

    def in_reach(self, spot: Vec, reach: float) -> bool:
        """Return whether any of it is within ``reach`` of ``spot``."""
        return (self.position - spot).length <= reach + self.radius

    def way_from(self, spot: Vec, otherwise: Vec) -> Vec:
        """Return the way to it from ``spot`` (length 1), or ``otherwise`` if it's right there."""
        between = self.position - spot
        return between.normalised() if between.length > 0 else otherwise


E = TypeVar("E", bound=Entity)


def in_reach(entities: Iterable[E], spot: Vec, reach: float) -> list[E]:
    """Return those of ``entities`` within ``reach`` of ``spot``, in the order they came."""
    return [entity for entity in entities if entity.in_reach(spot, reach)]


def nearest(entities: Iterable[E], spot: Vec) -> E | None:
    """Return the one whose middle is nearest ``spot``: the first, of two as near."""
    return min(entities, key=lambda entity: (entity.position - spot).length, default=None)
