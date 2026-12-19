"""Words that rise from a spot for a moment: a crit, a damage number, "+5" (no toolkit).

A game adds a :class:`Pop` where something happened and ticks them once a step;
each lasts its steps and goes. How far through it is (:attr:`Pop.age`, 0 to 1) is
what the drawing needs: :func:`sketchkit.hud.pop` raises and shrinks it by that.
Counted in steps, so a replay shows the same pops.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from arcadekit.core import steps
from arcadekit.vector import Vec

POP_SECONDS = 0.7
"""How long a pop lasts, unless it's given its own."""


@dataclass
class Pop:
    """Words at ``position``, with the steps they have left of ``lasts``."""

    position: Vec
    words: str
    lasts: int
    steps_left: int
    colour: str | None = None  # the game's own colour for it (None: the drawing's default)

    @property
    def age(self) -> float:
        """Return how far through its time it is: 0 new, towards 1 at its end."""
        return 1 - self.steps_left / self.lasts if self.lasts > 0 else 1.0


@dataclass
class Pops:
    """The pops showing now."""

    showing: list[Pop] = field(default_factory=list)

    def add(
        self, position: Vec, words: str, seconds: float = POP_SECONDS, colour: str | None = None
    ) -> Pop:
        """Show ``words`` rising from ``position`` for ``seconds``; return the pop."""
        lasts = max(steps(seconds), 1)
        pop = Pop(position, words, lasts, lasts, colour)
        self.showing.append(pop)
        return pop

    def tick(self) -> None:
        """Count every pop down a step, dropping those that are over."""
        for pop in self.showing:
            pop.steps_left -= 1
        self.showing = [pop for pop in self.showing if pop.steps_left > 0]

    def clear(self) -> None:
        """Drop them all (a new room, say)."""
        self.showing.clear()

    def __iter__(self) -> Iterator[Pop]:
        """Go through the pops showing, oldest first."""
        return iter(self.showing)

    def __len__(self) -> int:
        """Return how many are showing."""
        return len(self.showing)
