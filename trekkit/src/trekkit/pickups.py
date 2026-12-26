"""What's picked up by walking over it: a :class:`Pickup`, described (no toolkit).

Some only feed: a few cells, a few points. Others do something for a while as well, timed by
arcadekit's effects, each under its own pickup::

    BREAD = Pickup("a", "Bread", worth=1, grows=1, shared=True)
    TONIC = Pickup("p", "Tonic", worth=1, seconds=8, hits=2, braces=True)
    SHIELD = Pickup("o", "Shield", worth=1, seconds=12, blocks=3)

Picking one up again starts its time, and its blocks, afresh.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from math import prod

from arcadekit.core import steps
from arcadekit.effects import Effects


@dataclass(frozen=True)
class Pickup:
    """A kind of pickup, and what it does."""

    mark: str  # what stands for it on a map: one character
    name: str
    worth: int = 0  # points
    grows: int = 0  # cells it adds
    shared: bool = False  # whether a party that makes more of its food does of this
    seconds: float = 0  # how long the rest of it lasts (0: it only feeds)
    hits: int = 1  # how many times harder the party hits
    braces: bool = False  # whether bumping into things costs nothing
    blocks: int = 0  # bites and bumps that cost nothing, till they're used up
    calms: bool = False  # whether the creatures that can be calmed keep off

    @property
    def steps(self) -> int:
        """Return how many steps it lasts."""
        return steps(self.seconds)


Had = Effects[Pickup]
"""What a party has had that's still doing something."""


def have(had: Had, pickup: Pickup) -> None:
    """Start what ``pickup`` does for a while, if anything."""
    had.start(pickup, pickup.steps, pickup.blocks)


def _on(had: Had) -> Iterable[Pickup]:
    return [pickup for pickup in had.left if isinstance(pickup, Pickup)]


def hits(had: Had) -> int:
    """Return how many times harder the party hits just now."""
    return prod(pickup.hits for pickup in _on(had))


def braced(had: Had) -> bool:
    """Return whether bumping costs nothing just now."""
    return any(pickup.braces for pickup in _on(had))


def calm(had: Had) -> bool:
    """Return whether the creatures that can be calmed are."""
    return any(pickup.calms for pickup in _on(had))


def blocked(had: Had) -> bool:
    """Use up a block, if there's one to use; return whether there was."""
    return any(pickup.blocks and had.use(pickup) for pickup in _on(had))
