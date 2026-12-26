"""The bat that keeps a ball in play (no toolkit): a :class:`Paddle` along the bottom.

It's moved by keys at its own speed, or goes after the pointer as fast as it may, and stays on
the field. A falling ball that meets its top goes back up, at an angle by where it met: straight
up off the middle, further over towards the ends.
"""

from __future__ import annotations

from dataclasses import dataclass

from arcadekit.collide import Ball, Box, overlap
from arcadekit.core import STEP
from arcadekit.vector import Vec
from ballkit.angles import heading, off_bat


@dataclass
class Paddle:
    """A paddle on a field ``across`` wide: its middle, its size and how fast it goes."""

    x: float
    width: float
    top: float
    height: float
    across: float
    key_speed: float  # units a second, moved by keys
    pointer_speed: float  # ... and the fastest it goes after the pointer
    target: float | None = None  # where the pointer wants it (``None``: the keys have it)

    @property
    def box(self) -> Box:
        """Return the box it fills."""
        half = self.width / 2
        return Box(self.x - half, self.top, self.x + half, self.top + self.height, "paddle")

    def put(self, x: float) -> None:
        """Put its middle at ``x``, or as near as keeps it all on the field."""
        half = self.width / 2
        self.x = min(max(x, half), self.across - half)

    def resize(self, width: float) -> None:
        """Make it ``width`` across, still on the field."""
        self.width = width
        self.put(self.x)

    def step(self, way: int) -> None:
        """Move for a step: after the pointer, if it has it, or by the keys: ``way`` is -1 to 1."""
        if self.target is None:
            self.put(self.x + way * self.key_speed * STEP)
            return
        most = self.pointer_speed * STEP
        self.put(self.x + max(-most, min(most, self.target - self.x)))

    def resting(self, radius: float) -> Vec:
        """Return where a ball of ``radius`` sits on the middle of it."""
        return Vec(self.x, self.top - radius)

    def send_back(self, ball: Ball, speed: float, widest: float) -> bool:
        """Send ``ball`` back up at ``speed``, if it's falling onto the top; return whether it was.

        ``widest`` is the angle it goes off the very ends at. One already past the top half of the
        paddle is too late.
        """
        if ball.velocity.y <= 0 or ball.position.y > self.top + self.height / 2:
            return False
        if overlap(ball.position, ball.radius, self.box) is None:
            return False
        reach = self.width / 2 + ball.radius
        angle = off_bat(ball.position.x, self.x, reach, widest)
        ball.position = Vec(ball.position.x, self.top - ball.radius)
        ball.velocity = heading(angle, speed)
        return True
