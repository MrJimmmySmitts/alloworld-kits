"""Nudging a pinball table, and tilting it (no toolkit).

A :class:`Nudge` says how hard a nudge jolts the ball and how many at once are too many.
:class:`Nudged` is how a table stands: each nudge adds one to its ``danger``, which cools with
time. There's a warning when one more would be too many; then it tilts, and stays so until the
game lets it off (:meth:`Nudged.settle`), when that ball's lost.
"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random

from arcadekit.collide import Ball
from arcadekit.core import STEP
from arcadekit.vector import Vec

CLOSE = 1e-9  # what adding up steps may be out by


@dataclass(frozen=True)
class Nudge:
    """What a nudge does, in units a second, and how many tilt the table."""

    up: float = 8.0
    sideways: float = 3.0  # at most, either way, by chance
    warns_at: float = 2.0
    tilts_at: float = 3.0
    cools: float = 2.0  # seconds until one nudge is forgotten


class Nudged:
    """How a table stands: the danger it's in, and whether it's tilted."""

    def __init__(self, nudge: Nudge) -> None:
        """Start level."""
        self.nudge = nudge
        self.danger = 0.0  # recent nudges, cooling
        self.tilted = False

    @property
    def warned(self) -> bool:
        """Return whether one more nudge soon would tilt it."""
        return not self.tilted and self.danger >= self.nudge.warns_at - CLOSE

    def jolt(self, ball: Ball, random: Random) -> None:
        """Jolt ``ball`` up and to a side, which may be the nudge that tilts it."""
        sideways = random.uniform(-self.nudge.sideways, self.nudge.sideways)
        ball.velocity += Vec(sideways, -self.nudge.up) * STEP
        self.danger += 1
        if self.danger >= self.nudge.tilts_at - CLOSE:
            self.tilted = True

    def cool(self) -> None:
        """Forget a step's worth of nudging."""
        self.danger = max(0.0, self.danger - STEP / self.nudge.cools)

    def settle(self) -> None:
        """Put it level again, all forgiven."""
        self.danger = 0.0
        self.tilted = False
