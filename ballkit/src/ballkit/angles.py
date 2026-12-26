"""The angles a ball is sent at (no toolkit): radians from straight up, clockwise.

A ball's velocity is in units a step (:class:`~arcadekit.collide.Ball`'s), and a speed in units
a second, as a game would say it.
"""

from __future__ import annotations

import math

from arcadekit.core import STEP
from arcadekit.vector import Vec


def heading(angle: float, speed: float) -> Vec:
    """Return the velocity of a ball going at ``angle``, ``speed`` units a second."""
    return Vec(math.sin(angle), -math.cos(angle)) * (speed * STEP)


def at_speed(velocity: Vec, speed: float) -> Vec:
    """Return ``velocity`` the same way, at ``speed`` units a second (a still ball stays so)."""
    return velocity.normalised() * (speed * STEP)


def off_bat(met: float, middle: float, reach: float, widest: float) -> float:
    """Return the angle a ball goes off a bat at, by where it ``met`` it.

    Straight up off the bat's ``middle``, and further to that side the further out, to
    ``widest`` at ``reach`` from it and beyond.
    """
    return max(-1.0, min(1.0, (met - middle) / reach)) * widest


def steepened(velocity: Vec, flattest: float) -> Vec:
    """Return ``velocity`` turned to rise or fall at least ``flattest`` from level, no slower.

    A ball running flatter would bounce from side to side for ever. One dead level is sent up.
    """
    speed = velocity.length
    least = speed * math.sin(flattest)
    if not speed or abs(velocity.y) >= least:
        return velocity
    down = 1.0 if velocity.y > 0 else -1.0
    across = math.copysign(math.sqrt(speed**2 - least**2), velocity.x)
    return Vec(across, down * least)


def sent_off(velocity: Vec, normal: Vec, speed: float) -> Vec:
    """Return ``velocity`` going along ``normal`` at ``speed`` units a second at least.

    What a bumper does to a ball: one already leaving faster isn't changed, nor is how fast it
    goes across.
    """
    out = velocity.dot(normal)
    least = speed * STEP
    return velocity + normal * (least - out) if out < least else velocity
