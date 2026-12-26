"""What's seen for a moment and touches nothing: a bolt, a ring, a splat (no toolkit).

A game adds a :class:`Flash` where something happened and ticks them once a step; each lasts its
steps and goes. Its ``look`` says which it is, for the game's drawing of it, with the points it's
drawn through, its size, and how far through it is (:attr:`Flash.age`, 0 to 1), to grow or fade by.
Words that rise are :mod:`arcadekit.pops`. Counted in steps, so a replay shows the same.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from arcadekit.core import steps
from arcadekit.vector import Vec

FLASH_SECONDS = 0.25
"""How long a flash lasts, unless it's given its own."""


@dataclass
class Flash:
    """One flash, with the steps it has left of ``lasts``."""

    look: str
    points: tuple[Vec, ...]  # the one it's round, or all it goes through
    size: float
    lasts: int
    steps_left: int

    @property
    def age(self) -> float:
        """Return how far through its time it is: 0 new, towards 1 at its end."""
        return (self.lasts - self.steps_left) / self.lasts


@dataclass
class Flashes:
    """The flashes showing now."""

    showing: list[Flash] = field(default_factory=list)

    def add(
        self, look: str, *points: Vec, size: float = 0.0, seconds: float = FLASH_SECONDS
    ) -> Flash:
        """Show a ``look`` through ``points`` for ``seconds``; return the flash."""
        lasts = max(steps(seconds), 1)
        flash = Flash(look, points, size, lasts, lasts)
        self.showing.append(flash)
        return flash

    def tick(self) -> None:
        """Count every flash down a step, dropping those that are over."""
        for flash in self.showing:
            flash.steps_left -= 1
        self.showing = [flash for flash in self.showing if flash.steps_left > 0]

    def clear(self) -> None:
        """Drop them all."""
        self.showing.clear()

    def __iter__(self) -> Iterator[Flash]:
        """Go through the flashes showing, oldest first."""
        return iter(self.showing)

    def __len__(self) -> int:
        """Return how many are showing."""
        return len(self.showing)
