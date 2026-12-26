"""Something seen on its way to where it already is: a :class:`Glide` (no toolkit).

A move is made at once, so nobody waits for one; only what's drawn takes a moment to catch up.
A glide is an :class:`~arcadekit.effects.Effect` on the thing that moved: it remembers where the
thing set off from, and :meth:`Glide.at` says where it's seen now, quick at first and settling::

    seen = Effects()
    seen.replace(Glide(steps(0.14), card, was))      # it has moved from ``was``
    ...
    seen.tick()                                      # once a step
    glide = seen.get(gliding(card))
    spot = here if glide is None else glide.at(here)
"""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass, field

from arcadekit.effects import Effect
from arcadekit.vector import Vec


def eased(gone: float) -> float:
    """Return how far along something is, ``gone`` of its time through: quick, then settling."""
    return 1 - (1 - min(max(gone, 0.0), 1.0)) ** 3


def gliding(thing: Hashable) -> Hashable:
    """Return the key of ``thing``'s glide."""
    return Glide, thing


@dataclass
class Glide(Effect):
    """``thing``'s way from ``start`` to where it is, taking the steps it's given."""

    thing: Hashable
    start: Vec
    long: int = field(init=False)  # steps, in all

    def __post_init__(self) -> None:
        """Take as long as it has left."""
        self.long = self.left

    @property
    def key(self) -> Hashable:
        """Return its thing's: each has one glide at most."""
        return gliding(self.thing)

    def at(self, end: Vec) -> Vec:
        """Return where it's seen now, on its way to ``end``."""
        return self.start + (end - self.start) * eased((self.long - self.left) / self.long)
