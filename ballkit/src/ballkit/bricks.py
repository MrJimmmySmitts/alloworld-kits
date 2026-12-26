"""A whole game of breaking walls with a ball and a paddle (no toolkit).

A :class:`Court` describes the field: its size, where walls stand, the paddle, the ball's speeds.
A :class:`BrickGame` plays on it: the keys or the pointer move the paddle and serve, the ball
breaks what it hits, speeds up, and is lost past the paddle. When a wall's cleared the next goes
up, until there's none (won) or no ball left. A game says what each wall is, and may say more::

    class Bricks(BrickGame[Kind]):
        def __init__(self, seed):
            super().__init__(seed, COURT)
            self.next_wall()

        def build(self, number):
            if number > len(MAPS):
                return None
            return Wall(COURT.grid, read(MAPS[number - 1], KINDS, COURT.grid), self.random)

        def broke(self, cell, kind):
            super().broke(cell, kind)  # its points
            self.pace.quicken(kind.name)
"""

from __future__ import annotations

import math
from abc import abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic

from arcadekit.collide import Hit, Solid
from arcadekit.collide import Wall as Side
from arcadekit.core import Control, Phase
from arcadekit.flashes import Flashes
from arcadekit.paths import Cell
from arcadekit.vector import Vec
from ballkit.angles import at_speed, heading, steepened
from ballkit.blocks import K
from ballkit.grid import WallGrid
from ballkit.pace import Pace
from ballkit.paddle import Paddle
from ballkit.playing import BallGame
from ballkit.wall import Wall
from ballkit.worn import PLAIN

LEFT, TOP, RIGHT = "left", "top", "right"
"""The tags of the field's sides."""
BREAK = "break"
"""The look of the flash where a block broke."""
BREAK_SECONDS = 0.3
BREAK_SIZE = 0.9
BELOW = 10.0
"""How far the sides go on under the field, for a ball on its way out."""


@dataclass(frozen=True)
class Court:
    """A field to break walls on, in the game's own units; speeds are in units a second."""

    width: float
    height: float
    grid: WallGrid
    paddle_top: float
    paddle_width: float
    speeds: tuple[float, ...]  # the ball's, one more each time it speeds up
    at_hits: tuple[int, ...] = ()  # how many hits speed it up
    radius: float = 0.35  # the ball's
    paddle_height: float = 0.6
    key_speed: float = 36.0
    pointer_speed: float = 160.0
    widest: float = math.radians(60)  # off the paddle's very ends, from straight up
    flattest: float = math.radians(20)  # no ball runs nearer level than this
    spread: float = math.radians(30)  # a serve goes up, up to this far to either side

    @property
    def sides(self) -> tuple[Solid, ...]:
        """Return what the ball bounces off round the field: all but the bottom."""
        low = self.height + BELOW
        return (
            Side(Vec(0, low), Vec(0, 0), tag=LEFT),
            Side(Vec(0, 0), Vec(self.width, 0), tag=TOP),
            Side(Vec(self.width, 0), Vec(self.width, low), tag=RIGHT),
        )


class BrickGame(BallGame, Generic[K]):
    """Wall after wall, on a court. A game puts up the first, once it's ready to build it."""

    def __init__(
        self, seed: int, court: Court, *, balls: int = 3, paddle_width: float | None = None
    ) -> None:
        """Start with ``balls`` on ``court``, the paddle its own width unless it's given one."""
        super().__init__(seed, radius=court.radius, balls=balls)
        self.width, self.height = court.width, court.height
        self.court = court
        self.paddle = Paddle(
            court.width / 2,
            court.paddle_width if paddle_width is None else paddle_width,
            court.paddle_top,
            court.paddle_height,
            court.width,
            court.key_speed,
            court.pointer_speed,
        )
        self.pace = Pace(court.speeds, court.at_hits)
        self.damage = 1  # what the ball does to a block
        self.number = 0  # the wall's, the first being 1
        self.wall: Wall[K] = Wall(court.grid, {}, self.random)
        self.flashes = Flashes()
        self.worn = PLAIN  # what it's drawn in (the rules don't read it)
        self._sides = court.sides
        self.rest()

    # ----- what a game says -----

    @abstractmethod
    def build(self, number: int) -> Wall[K] | None:
        """Return the wall to put up ``number``-th (1 first), or ``None`` if there are no more."""

    def broke(self, cell: Cell, kind: K) -> None:
        """Do what breaking a ``kind`` of block does: its points, here."""
        del cell
        self.score += kind.points

    def cleared(self) -> None:
        """Do what clearing a wall does, before the next goes up."""

    def side_hit(self, side: str) -> None:
        """Hear of the ball bouncing off a side (:data:`LEFT`, :data:`TOP`, :data:`RIGHT`)."""

    def paddle_hit(self) -> None:
        """Hear of the ball going back up off the paddle."""

    def launched(self) -> None:
        """Hear of the ball being served."""

    def foreseen(self) -> list[Cell]:
        """Return the blocks to show as spread into next: all that will be, unless a game says."""
        return sorted(self.wall.going.values())

    # ----- input -----

    def pressed(self, control: Control) -> None:
        """Start on any key; serve on up or the main button; left and right take the paddle."""
        if control in (Control.LEFT, Control.RIGHT):
            self.paddle.target = None
        self.start()
        if control in (Control.UP, Control.ACTION):
            self.launch()

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """Start, and serve, with the paddle after the pointer."""
        del y, alt
        self.paddle.target = x
        self.start()
        self.launch()

    def aimed(self, x: float, y: float) -> None:
        """Have the paddle go after the pointer (before play starts, it's there at once)."""
        del y
        self.paddle.target = x
        if self.phase is Phase.READY:
            self.place(x)

    # ----- the rules -----

    def place(self, x: float) -> None:
        """Put the paddle's middle at ``x``, kept on the field, a waiting ball with it."""
        self.paddle.put(x)
        if self.serving:
            self.rest()

    def launch(self) -> None:
        """Serve a waiting ball, up and a little to one side."""
        if not self.serving or self.over:
            return
        angle = self.random.uniform(-self.court.spread, self.court.spread)
        self.serve(heading(angle, self.pace.speed))
        self.launched()

    def next_wall(self) -> None:
        """Put up the next wall, with a ball waiting; if there's none, the game's won."""
        wall = self.build(self.number + 1)
        if wall is None:
            self.won = True
            self.stop()
            return
        self.number += 1
        self.wall = wall
        self.rest()

    def resting(self) -> Vec:
        """Return the middle of the paddle, where a ball waits."""
        return self.paddle.resting(self.ball.radius)

    def solids(self) -> Sequence[Solid]:
        """Return the sides and the blocks near the ball."""
        return self._sides + self.wall.solids(self.ball)

    def before(self) -> None:
        """Move the paddle, and let what flashed fade."""
        self.flashes.tick()
        self.paddle.step(self.held(Control.RIGHT) - self.held(Control.LEFT))

    def in_play(self) -> None:
        """Have what spreads through the wall hear of the step."""
        self.wall.passed()

    def struck(self, hit: Hit) -> None:
        """Harm a block that was hit, and speed up by it."""
        if hit.solid.tag in (LEFT, TOP, RIGHT):
            self.side_hit(hit.solid.tag)
            return
        cell = self.wall.hit(hit)
        done = None if cell is None else self.wall.strike(cell, self.damage)
        if cell is None or done is None:
            return
        if done.broke:
            middle = self.wall.grid.box(cell).centre
            self.flashes.add(BREAK, middle, size=BREAK_SIZE, seconds=BREAK_SECONDS)
            self.broke(cell, done.kind)
        self.pace.hit()
        self.ball.velocity = at_speed(self.ball.velocity, self.pace.speed)

    def flown(self) -> None:
        """Send the ball back off the paddle, keep it from running flat, and finish the wall."""
        if self.paddle.send_back(self.ball, self.pace.speed, self.court.widest):
            self.paddle_hit()
        self.ball.velocity = steepened(self.ball.velocity, self.court.flattest)
        if self.wall.cleared and not self.out():
            self.cleared()
            self.next_wall()
