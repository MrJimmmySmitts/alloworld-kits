"""A hole that catches the ball, keeps it a moment, and throws it back out (no toolkit).

:meth:`Hole.catches` is whether a ball has rolled over it, and :meth:`Hole.throw` sends it off
again. A :class:`~ballkit.pinball.PinballGame` does both by itself for the holes it says are open.
"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random

from arcadekit.collide import Ball
from arcadekit.core import STEP
from arcadekit.vector import Vec

DOWN = Vec(0, 1)
CLEAR = 0.1
"""How far past its edge a ball comes out, in units."""


@dataclass(frozen=True)
class Hole:
    """A hole of ``radius`` at ``centre``; speeds are in units a second."""

    centre: Vec
    radius: float
    seconds: float = 1.0  # how long it keeps the ball
    way: Vec = DOWN  # the way it throws it (length 1): down the table, unless it says
    speed: float = 14.0
    sideways: float = 4.0  # at most, either way, by chance

    def catches(self, ball: Ball) -> bool:
        """Return whether the middle of ``ball`` is over it."""
        return (ball.position - self.centre).length < self.radius

    def throw(self, ball: Ball, random: Random) -> None:
        """Send ``ball`` off from just outside it."""
        across = Vec(self.way.y, -self.way.x)
        sideways = random.uniform(-self.sideways, self.sideways)
        ball.position = self.centre + self.way * (self.radius + ball.radius + CLEAR)
        ball.velocity = (self.way * self.speed + across * sideways) * STEP
