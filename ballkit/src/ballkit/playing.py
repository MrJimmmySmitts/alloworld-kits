"""A game of a ball kept in play (no toolkit).

A :class:`BallGame` is arcadekit's game with a ball in it. The ball waits to be served, flies,
strikes things, and is lost past the bottom; when the last is lost, the game's over. A game says
where the ball waits, what's solid, and what a strike does, and may say more, each a method that
does nothing here::

    class Squash(BallGame):
        width, height = 20.0, 30.0
        flight = Flight(gravity=20)

        def resting(self):
            return Vec(self.bat, 28)

        def solids(self):
            return WALLS

        def struck(self, hit):
            self.score += 1

        def pressed(self, control):
            self.start()
            self.serve(heading(0.3, 20))
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import ClassVar

from arcadekit.collide import Ball, Hit, Solid
from arcadekit.core import STEP, ArcadeGame
from arcadekit.flipper import Flipper
from arcadekit.vector import Vec
from ballkit.flight import Flight, once_each


class BallGame(ArcadeGame, ABC):
    """A ball in play, and the balls left.

    A step goes: :meth:`before`; then, for a waiting ball, :meth:`waiting`; for one in play,
    :meth:`in_play`, its flight, :meth:`struck` for each thing it hit, :meth:`flown`, and it's
    lost (:meth:`lost_ball`) or not.
    """

    flight: ClassVar[Flight] = Flight()
    once_a_step: ClassVar[bool] = False
    """Whether things of one tag are struck once a step at most, however the ball rattles."""

    def __init__(self, seed: int, *, radius: float, balls: int = 3) -> None:
        """Start with ``balls`` of ``radius``, the first of them waiting to be served."""
        super().__init__(seed)
        self.balls = balls  # left, counting the one in play
        self.serving = True  # the ball waits to be served
        self.ball = Ball(Vec(), Vec(), radius)
        self.flippers: tuple[Flipper, ...] = ()

    # ----- what a game says -----

    @abstractmethod
    def resting(self) -> Vec:
        """Return where a ball waits to be served, just now."""

    @abstractmethod
    def solids(self) -> Sequence[Solid]:
        """Return what the ball may bounce off, where it is now (asked as it flies)."""

    @abstractmethod
    def struck(self, hit: Hit) -> None:
        """Do what striking ``hit.solid`` does."""

    def before(self) -> None:
        """Do what's done every step, whether or not a ball's in play: move a bat, say."""

    def waiting(self) -> None:
        """Do what's done each step a ball waits: draw a plunger back, say."""

    def held_still(self) -> bool:
        """Return whether the ball in play is kept from flying this step (the game has it)."""
        return False

    def in_play(self) -> None:
        """Do what's done each step a ball's in play, before it flies."""

    def flown(self) -> None:
        """Do what's done once it has flown and struck: send it back off a bat, say."""

    def settled(self) -> bool:
        """Return whether the ball has come back to be served again (rolled down to a plunger)."""
        return False

    def saved(self) -> bool:
        """Hear of a ball lost; return whether it's given back instead of counted."""
        return False

    # ----- what the screen reads -----

    @property
    def spare(self) -> int:
        """Return the balls left besides the one in play or waiting."""
        return max(self.balls - 1, 0)

    # ----- the ball -----

    def serve(self, velocity: Vec) -> bool:
        """Send a waiting ball off at ``velocity`` (units a step); return whether there was one."""
        if not self.serving or self.over:
            return False
        self.serving = False
        self.ball.velocity = velocity
        return True

    def rest(self) -> None:
        """Have the ball wait to be served, still, where one waits."""
        self.serving = True
        self.ball.position = self.resting()
        self.ball.velocity = Vec()

    def out(self) -> bool:
        """Return whether the ball is lost: all of it past the bottom, unless a game says."""
        return self.ball.position.y - self.ball.radius > self.height

    def lost_ball(self) -> None:
        """Lose the ball: the next waits, or the game's over (a ball given back waits too)."""
        if not self.saved():
            self.balls -= 1
            if self.balls <= 0:
                self.stop()
                return
        self.rest()

    def stop(self) -> None:
        """End the game, with the ball still where it is."""
        self.ball.velocity = Vec()
        self.end()

    # ----- a step -----

    def update(self) -> None:
        """Play a step."""
        self.before()
        if self.serving:
            self._turn_flippers()
            self.waiting()
            if self.serving:  # (it may just have been served)
                self.rest()
            return
        if self.held_still():
            self._turn_flippers()
            return
        self.in_play()
        if self.over:
            return
        hits = self.flight.fly(self.ball, self.solids, self.flippers)
        for hit in once_each(hits) if self.once_a_step else tuple(hits):
            self.struck(hit)
            if self.over:
                return
        self.flown()
        if self.over or self.serving:  # (it may have ended there, or the ball been put to wait)
            return
        if self.out():
            self.lost_ball()
        elif self.settled():
            self.serving = True
            self.ball.velocity = Vec()

    def _turn_flippers(self) -> None:
        for flipper in self.flippers:
            flipper.turn(STEP)
