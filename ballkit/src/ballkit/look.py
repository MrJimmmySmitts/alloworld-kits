"""How a game of bricks looks until it has its own art: a :class:`BrickLook` (no toolkit).

Plain shapes, each kind of block told apart by more than its colour: it has its mark on it, and
one that takes more than a hit has a dot for each it has left. Under the ball, so it's never
hidden, go hudkit's pieces: the wall's number and the spare balls, or a game's own. A game draws
its own by inheriting from it, and saying only what looks different::

    class Look(BrickLook):
        def colour(self, kind, colours):
            return colours.green if kind is MOSS else super().colour(kind, colours)
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from arcadekit.flashes import Flash
from arcadekit.paths import Cell
from arcadekit.vector import Vec
from ballkit.blocks import Block, Kind
from ballkit.bricks import BrickGame
from hudkit.pieces import Page, Piece
from hudkit.place import Anchor, Box, Place
from hudkit.showing import Dots, Words
from sketchkit.palette import Palette, mix
from sketchkit.sketch import Sketch

Game = BrickGame[Any]

# In shares of a block's height, so they suit blocks of any size.
GAP = 0.08
ROUND = 0.12
LETTER = 0.65
PIP = 0.1
TRAIL = 1.6
"""How far a trail goes behind the ball, in units."""
TRAIL_WIDTH = 0.3


def usual() -> tuple[Piece[Game], ...]:
    """Return what's on the field unless a game says: the wall's number, and the spare balls."""
    corner = Place(Anchor.TOP_LEFT, 3, 0.8, 0.5, 0.8)
    return (
        Words("wall", corner, lambda game: f"Wall {game.number}"),
        Dots("spare", Place(Anchor.TOP_RIGHT, 5, 0.5, 0.75, 0.95), lambda game: game.spare,
             from_right=True),
    )  # fmt: skip


class BrickLook:
    """How the field and everything on it are drawn."""

    def __init__(
        self, kinds: Iterable[Kind] = (), pieces: Iterable[Piece[Any]] | None = None
    ) -> None:
        """Give ``kinds`` a colour each, and put ``pieces`` on the field (the usual ones)."""
        self.kinds = tuple(kinds)
        self.page: Page[Any] = Page(usual() if pieces is None else pieces)

    # ----- what's what -----

    def colour(self, kind: Kind, colours: Palette) -> str:
        """Return the colour of a ``kind`` of block, before any finish worn."""
        if not kind.breakable:
            return mix(colours.text, colours.surface, 0.25)
        hues = (colours.primary, colours.purple, colours.amber, colours.green, colours.red)
        return hues[self.kinds.index(kind) % len(hues)] if kind in self.kinds else hues[0]

    def mark(self, kind: Kind) -> str:
        """Return the letter on a ``kind`` of block (``""``: none)."""
        return kind.mark.upper()

    def ball_colours(self, game: Game, colours: Palette) -> tuple[str, str | None]:
        """Return the ball's fill, and its outline if it has one."""
        return game.worn.ball or colours.text, None

    # ----- all of it -----

    def draw(self, sketch: Sketch, game: Game) -> None:
        """Draw the field, its pieces, and what's in play over them (the ball is never hidden)."""
        self.ground(sketch, game)
        self.page.draw(sketch, Box(0, 0, game.width, game.height), game)
        for cell, block in game.wall.blocks.items():
            self.block(sketch, game, cell, block)
        for cell in game.foreseen():
            self.next_one(sketch, game, cell)
        self.paddle(sketch, game)
        if game.worn.trail and game.ball.velocity.length and not game.over:
            self.trail(sketch, game, game.worn.trail)
        for flash in game.flashes:
            self.flash(sketch, game, flash)
        if game.won or not game.over:
            self.ball(sketch, game)

    # ----- each thing -----

    def ground(self, sketch: Sketch, game: Game) -> None:
        """Draw the field, in the backdrop worn."""
        sketch.frame(0, 0, game.width, game.height)
        behind = game.worn.behind(sketch.colours)
        if behind:
            sketch.box(0, 0, game.width, game.height, fill=behind)

    def block(self, sketch: Sketch, game: Game, cell: Cell, block: Block[Any]) -> None:
        """Draw a block: its colour, its mark, and the hits left in it."""
        colours, place = sketch.colours, game.wall.grid.box(cell)
        width, tall = place.right - place.left, place.bottom - place.top
        gap, middle = GAP * tall, place.centre.y
        fill = game.worn.block(self.colour(block.kind, colours))
        sketch.box(place.left + gap, place.top + gap, width - 2 * gap, tall - 2 * gap,
                   fill=fill, radius=ROUND * tall)  # fmt: skip
        pips, mark = block.health if block.health > 1 else 0, self.mark(block.kind)
        if mark:  # (which makes room for them)
            x = place.left + 0.55 * tall if pips else place.centre.x
            points = sketch.points(LETTER * tall)
            sketch.text(x, middle, mark, colour=colours.bg, points=points, bold=True)
        for n in range(pips):
            x = place.right - (0.3 + n * 0.28) * tall
            sketch.circle(Vec(x, middle), PIP * tall, fill=colours.bg)

    def next_one(self, sketch: Sketch, game: Game, cell: Cell) -> None:
        """Outline a block that will be spread into next."""
        place = game.wall.grid.box(cell)
        width, tall = place.right - place.left, place.bottom - place.top
        line = sketch.colours.amber
        sketch.box(place.left, place.top, width, tall, line=line, radius=ROUND * tall)

    def paddle(self, sketch: Sketch, game: Game) -> None:
        """Draw the paddle."""
        paddle = game.paddle
        fill = game.worn.paddle or sketch.colours.primary
        left, radius = paddle.x - paddle.width / 2, paddle.height / 2
        sketch.box(left, paddle.top, paddle.width, paddle.height, fill=fill, radius=radius)

    def trail(self, sketch: Sketch, game: Game, colour: str) -> None:
        """Draw what the ball leaves behind it."""
        at = game.ball.position
        tail = at - game.ball.velocity.normalised() * TRAIL
        sketch.line(tail, at, colour=colour, width=sketch.pixels(TRAIL_WIDTH))

    def flash(self, sketch: Sketch, game: Game, flash: Flash) -> None:
        """Draw a block's breaking: a ring that spreads, if one's worn."""
        if game.worn.shatter:
            radius = 0.2 + flash.size * flash.age
            sketch.circle(flash.points[0], radius, line=game.worn.shatter)

    def ball(self, sketch: Sketch, game: Game) -> None:
        """Draw the ball."""
        fill, line = self.ball_colours(game, sketch.colours)
        sketch.circle(game.ball.position, game.ball.radius, fill=fill, line=line)
