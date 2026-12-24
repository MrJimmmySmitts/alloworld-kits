"""What the fallen drop, and things on the floor picked up by walking over them (no toolkit).

* :class:`Drops` is what something drops as it falls: nothing, or at its ``chance``
  one thing, picked by weight. Different enemies can have different tables, and an
  elite one that always drops has a chance of 1. Rolled from the game's own seeded
  random, so a replay drops the same.
* A :class:`Pickup` lies on the floor, of a kind and an amount, until
  :func:`gather` finds it within reach of someone walking by. What it does once
  picked up is the game's.
* :class:`Slots` hold a few things picked up, up to a size that can grow (or shrink,
  letting go of the last). Once they're full, a game can ask what to let go of to
  take something new (:meth:`Slots.swap`), or leave it.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from arcadekit.entities import Entity
from arcadekit.vector import Vec

REACH = 0.55
"""How near a pickup's middle someone's must be to pick it up, in units."""


@dataclass(frozen=True)
class Drops:
    """At ``chance`` (0 to 1), one of ``weights``' keys, picked by its weight."""

    chance: float
    weights: Mapping[str, int] = field(default_factory=dict)

    def roll(self, rng: random.Random) -> str | None:
        """Return what drops (``None``: nothing), drawing on ``rng``."""
        kinds = sorted(kind for kind, weight in self.weights.items() if weight > 0)
        if not kinds or rng.random() >= self.chance:
            return None
        return rng.choices(kinds, weights=[self.weights[kind] for kind in kinds])[0]

    def surely(self) -> Drops:
        """Return the same table, dropping every time."""
        return Drops(1.0, self.weights)


@dataclass
class Pickup(Entity):
    """Something on the floor: where, of what ``kind``, and how much."""

    position: Vec
    kind: str
    amount: int = 1


@dataclass
class Slots:
    """Up to ``size`` things held, by kind, in the order they were taken."""

    size: int
    held: list[str] = field(default_factory=list)

    @property
    def full(self) -> bool:
        """Return whether there's no slot free."""
        return len(self.held) >= self.size

    def add(self, kind: str) -> bool:
        """Put ``kind`` in a free slot; return whether there was one."""
        if self.full:
            return False
        self.held.append(kind)
        return True

    def swap(self, index: int, kind: str) -> str:
        """Put ``kind`` in slot ``index`` in place of what's there; return what was let go.

        Raises:
            IndexError: if there's nothing in slot ``index``.
        """
        if not 0 <= index < len(self.held):
            raise IndexError(f"no slot {index} held")
        gone, self.held[index] = self.held[index], kind
        return gone

    def count(self, kind: str) -> int:
        """Return how many slots hold ``kind``."""
        return self.held.count(kind)

    def resize(self, size: int) -> list[str]:
        """Make it ``size`` slots (at least 0); return what no longer fits, last held last."""
        self.size = max(size, 0)
        gone = self.held[self.size :]
        del self.held[self.size :]
        return gone


def gather(
    position: Vec, pickups: Iterable[Pickup], reach: float = REACH
) -> tuple[list[Pickup], list[Pickup]]:
    """Return the pickups within ``reach`` of ``position`` (picked up), and the rest."""
    taken: list[Pickup] = []
    left: list[Pickup] = []
    for pickup in pickups:
        (taken if pickup.in_reach(position, reach) else left).append(pickup)
    return taken, left
