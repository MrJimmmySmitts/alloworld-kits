"""The plunger a pinball is launched by (no toolkit).

A :class:`Plunger` is described once, and a game keeps how far it's pulled, 0 to 1:
:meth:`Plunger.drawn` pulls it a step further, and :meth:`Plunger.launch` is how fast it sends the
ball. The further it's pulled, the harder; a weak launch rolls back down to be tried again.
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.collide import Ball, Wall
from arcadekit.core import STEP
from arcadekit.vector import Vec

PLUNGER = "plunger"
"""The tag of its face."""
NEAR = 0.05
"""How far above it a ball still counts as resting on it, in units."""


@dataclass(frozen=True)
class Plunger:
    """The foot of the lane, from ``left`` to ``right``, its face at ``top``; speeds a second."""

    left: float
    right: float
    top: float
    slowest: float = 20.0  # what the least pull launches at
    fastest: float = 70.0  # and the whole of it
    seconds: float = 1.0  # to pull it all the way
    depth: float = 1.5  # how far down that takes it, and the ball on it
    bounce: float = 0.3
    settled: float = 3.0  # a ball slower than this on it has come to rest

    @property
    def face(self) -> Wall:
        """Return what a ball rolling back down lands on."""
        return Wall(Vec(self.left, self.top), Vec(self.right, self.top), PLUNGER, self.bounce)

    def resting(self, radius: float, pull: float = 0.0) -> Vec:
        """Return where a ball of ``radius`` waits on it, pulled back ``pull`` of the way."""
        middle = (self.left + self.right) / 2
        return Vec(middle, self.top - radius) + Vec(0, pull * self.depth)

    def drawn(self, pull: float) -> float:
        """Return ``pull`` a step further on."""
        return min(1.0, pull + STEP / self.seconds)

    def launch(self, pull: float) -> Vec:
        """Return the velocity (a step) it sends a ball up at, let go at ``pull``."""
        return Vec(0, -(self.slowest + pull * (self.fastest - self.slowest)) * STEP)

    def holds(self, ball: Ball) -> bool:
        """Return whether ``ball`` has come to rest on it, to be launched again."""
        at = ball.position
        over = self.left < at.x < self.right
        down = at.y >= self.resting(ball.radius).y - NEAR
        return over and down and ball.velocity.length < self.settled * STEP
