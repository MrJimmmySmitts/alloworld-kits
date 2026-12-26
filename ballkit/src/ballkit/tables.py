"""A pinball table, described (no toolkit): what's on it and where, in the game's own units.

A :class:`Table` is its walls and its parts: a :class:`~ballkit.plunger.Plunger`, pairs of
flippers (:class:`Pair`), bumpers (:class:`Bumper`), slingshots (:class:`Sling`), targets
(:class:`Bank`) and one-way gates (:class:`Gate`). :func:`curve` bends a wall round a corner, and
:meth:`Sling.mirrored` makes the one on the other side. A
:class:`~ballkit.pinball.PinballGame` plays on it, and says what each part is worth. It never
changes, so any number of games may share one.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property

from arcadekit.collide import Ball, Box, Post, Solid, Wall
from arcadekit.flipper import Flipper
from arcadekit.vector import Vec
from ballkit.flight import Flight
from ballkit.nudging import Nudge
from ballkit.plunger import Plunger

UP = Vec(0, -1)
FLIGHT = Flight(gravity=50.0, fastest=120.0)
"""How a ball goes on a table, unless it says: a little livelier than on a real one."""
NUDGE = Nudge()


def curve(
    centre: Vec, radius: float, start: float, end: float, *, count: int = 8, bounce: float = 1.0
) -> list[Wall]:
    """Return ``count`` walls round a circle, from ``start`` to ``end``.

    Those are in degrees, clockwise from the right: 180 to 270 is a table's top left corner.
    """
    angles = (math.radians(start + (end - start) * i / count) for i in range(count + 1))
    points = [centre + Vec(math.cos(angle), math.sin(angle)) * radius for angle in angles]
    return [Wall(a, b, bounce=bounce) for a, b in itertools.pairwise(points)]


@dataclass(frozen=True)
class Bumper:
    """A round post that sends the ball off at ``kick`` units a second at least."""

    centre: Vec
    radius: float
    kick: float = 30.0


@dataclass(frozen=True)
class Sling:
    """A slingshot: a triangle whose face, ``top`` to ``inner``, kicks the ball across.

    Only a real hit fires it: one the ball leaves faster than ``fires``, not a ball rolling down.
    """

    top: Vec
    bottom: Vec
    inner: Vec
    kick: float = 26.0  # units a second, at least
    fires: float = 3.0
    bounce: float = 1.0

    def mirrored(self, middle: float) -> Sling:
        """Return the same on the other side of ``middle``."""
        top, bottom, inner = (
            Vec(2 * middle - point.x, point.y) for point in (self.top, self.bottom, self.inner)
        )
        return Sling(top, bottom, inner, self.kick, self.fires, self.bounce)

    def walls(self, tag: str) -> tuple[Wall, ...]:
        """Return its three sides, the face tagged ``tag``."""
        return (
            Wall(self.top, self.inner, tag, self.bounce),
            Wall(self.top, self.bottom, bounce=self.bounce),
            Wall(self.bottom, self.inner, bounce=self.bounce),
        )


@dataclass(frozen=True)
class Bank:
    """Targets lit one by one, until they all are."""

    targets: tuple[Box, ...]

    @classmethod
    def column(
        cls,
        left: float,
        tops: Sequence[float],
        width: float,
        height: float,
        *,
        bounce: float = 1.0,
    ) -> Bank:
        """Return a bank of targets one above another, their tops at ``tops``."""
        return cls(tuple(Box(left, y, left + width, y + height, bounce=bounce) for y in tops))


@dataclass(frozen=True)
class Gate:
    """A wall from ``a`` to ``b`` that lets the ball through going ``way``, and not back."""

    a: Vec
    b: Vec
    way: Vec = UP  # up the table, unless it says
    bounce: float = 1.0

    @property
    def wall(self) -> Wall:
        """Return it shut."""
        return Wall(self.a, self.b, "gate", self.bounce)

    def shut(self, ball: Ball) -> bool:
        """Return whether it stops ``ball``: one that's through it, and coming back."""
        along = self.b - self.a
        through = along.cross(ball.position - self.a) * along.cross(self.way) > 0
        return through and ball.velocity.dot(self.way) < 0


@dataclass(frozen=True)
class Pair:
    """A left and a right flipper, their pivots ``spread`` either side of ``middle``."""

    middle: Vec
    spread: float
    length: float
    radius: float = 0.35
    rest: float = math.radians(30)  # how far they hang, below level
    up: float = math.radians(-28)  # and swing to
    swing: float = 25.0  # radians a second
    fall: float = 12.0

    def pivot(self, side: int) -> Vec:
        """Return where the left (``side`` 1: it reaches right) or right (-1) one turns."""
        return Vec(self.middle.x - side * self.spread, self.middle.y)

    def flippers(self) -> tuple[Flipper, Flipper]:
        """Return a new left and right flipper, at rest."""
        return self._flipper(1), self._flipper(-1)

    def _flipper(self, side: int) -> Flipper:
        return Flipper(
            self.pivot(side),
            self.length,
            self.radius,
            side,
            rest=self.rest,
            up=self.up,
            swing=self.swing,
            fall=self.fall,
        )


@dataclass(frozen=True)
class Table:
    """A table ``width`` by ``height``: its walls, and what's on it."""

    width: float
    height: float
    walls: tuple[Solid, ...]
    plunger: Plunger
    pairs: tuple[Pair, ...]
    bumpers: tuple[Bumper, ...] = ()
    slings: tuple[Sling, ...] = ()
    banks: tuple[Bank, ...] = ()
    gates: tuple[Gate, ...] = ()
    ball: float = 0.5  # its radius
    flight: Flight = FLIGHT
    nudge: Nudge = NUDGE

    @cached_property
    def solids(self) -> tuple[Solid, ...]:
        """Return all that's always solid, each part tagged (not the gates)."""
        return (
            *self.walls,
            self.plunger.face,
            *(
                wall
                for sling, i in self.sling_tags.items()
                for wall in self.slings[i].walls(sling)
            ),
            *(
                Post(self.bumpers[i].centre, self.bumpers[i].radius, tag)
                for tag, i in self.bumper_tags.items()
            ),
            *(
                Box(box.left, box.top, box.right, box.bottom, tag, box.bounce)
                for tag, (bank, i) in self.target_tags.items()
                for box in (self.banks[bank].targets[i],)
            ),
        )

    @cached_property
    def bumper_tags(self) -> Mapping[str, int]:
        """Return which bumper each tag is."""
        return {f"bumper {i}": i for i in range(len(self.bumpers))}

    @cached_property
    def sling_tags(self) -> Mapping[str, int]:
        """Return which slingshot each tag is the face of."""
        return {f"sling {i}": i for i in range(len(self.slings))}

    @cached_property
    def target_tags(self) -> Mapping[str, tuple[int, int]]:
        """Return which bank, and which of its targets, each tag is."""
        return {
            f"target {bank}.{i}": (bank, i)
            for bank, found in enumerate(self.banks)
            for i in range(len(found.targets))
        }
