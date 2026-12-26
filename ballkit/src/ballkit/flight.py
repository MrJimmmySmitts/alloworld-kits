"""How a ball goes, step by step (no toolkit).

A :class:`Flight` says what pulls the ball and how fast it may go. :meth:`Flight.fly` moves it one
step in pieces small enough that it can't pass through anything thin, bouncing off what's solid
and off any flippers, which turn in the same pieces.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from arcadekit.collide import Ball, Hit, Solid, pieces, push_out
from arcadekit.core import STEP
from arcadekit.flipper import Flipper
from arcadekit.vector import Vec


@dataclass(frozen=True)
class Flight:
    """What pulls a ball down, and its top speed."""

    gravity: float = 0.0  # units a second, each second
    fastest: float | None = None  # units a second (``None``: no limit)

    def fly(
        self, ball: Ball, solids: Callable[[], Sequence[Solid]], flippers: Sequence[Flipper] = ()
    ) -> list[Hit]:
        """Move ``ball`` one step, and return what it hit, in order (kept in ``ball.hits`` too).

        ``solids`` is asked again for each piece of the step, for a table where something is only
        solid at times (a gate a ball goes through one way). Flippers aren't in what it hit.
        """
        if self.gravity:
            ball.velocity += Vec(0, self.gravity * STEP * STEP)
        self._hold_back(ball)
        count = max(pieces(ball.velocity, ball.radius), *(f.pieces(STEP) for f in flippers), 1)
        ball.hits = []
        for _ in range(count):
            for flipper in flippers:
                flipper.turn(STEP / count)
            ball.position += ball.velocity * (1 / count)  # after a bounce, the new way
            ball.hits += push_out(ball, solids())
            for flipper in flippers:
                flipper.strike(ball, STEP)
        self._hold_back(ball)
        return ball.hits

    def _hold_back(self, ball: Ball) -> None:
        if self.fastest is not None:
            ball.velocity = ball.velocity.clamped(self.fastest * STEP)


def once_each(hits: Sequence[Hit]) -> list[Hit]:
    """Return the first of ``hits`` on each tag: a ball rattling off one thing struck it once."""
    first: dict[str, Hit] = {}
    for hit in hits:
        first.setdefault(hit.solid.tag, hit)
    return list(first.values())
