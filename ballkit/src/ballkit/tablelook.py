"""How a game of pinball looks until it has its own art: a :class:`TableLook` (no toolkit).

Plain shapes. What's lit is filled and what isn't is an outline, so it's told by more than its
colour. Words and spare balls are hudkit's pieces, under the ball, so it's never hidden. A game
draws its own by inheriting from it, and saying only what looks different::

    class Look(TableLook):
        def bumper(self, sketch, bumper, lit):
            super().bumper(sketch, bumper, lit)
            sketch.circle(bumper.centre, 0.2, fill=sketch.colours.text)
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from arcadekit.collide import Box as Block
from arcadekit.collide import Post, Solid, Wall
from arcadekit.flipper import Flipper
from arcadekit.vector import Vec
from ballkit.holes import Hole
from ballkit.pinball import PinballGame
from ballkit.tables import Bumper, Sling, Table
from hudkit.pieces import Page, Piece
from hudkit.place import Anchor, Box, Place
from hudkit.showing import Dots, Words
from sketchkit.palette import mix
from sketchkit.sketch import Sketch

LINE = 0.15
"""How wide a wall is drawn, in units; a slingshot's face is twice that."""
WORDS = 1.1
"""How tall words are, in units."""
UNLIT = 0.7
"""How far an unlit bumper fades into the table."""


def centred(x: float, y: float, height: float = WORDS, width: float = 12.0) -> Place:
    """Return the place for words whose middle is at (``x``, ``y``) on the table."""
    return Place(Anchor.TOP_LEFT, width, height, x - width / 2, y - height / 2)


def usual(table: Table, note: float | None = None) -> tuple[Piece[PinballGame], ...]:
    """Return what's on ``table`` unless a game says: its news, and the spare balls.

    The news is ``note`` of the way down in units (the middle), over the flippers' middle: that
    the table's tilted, that one more nudge would, or the last thing the game said.
    """
    middle = table.pairs[0].middle.x if table.pairs else table.width / 2
    y = table.height / 2 if note is None else note
    size = 2 * table.ball
    return (
        Words("tilt", centred(middle, y, WORDS * 1.6),
              lambda game: "TILT" if game.tilted_over else "",
              lambda _game, colours: colours.red, bold=True),
        Words("careful", centred(middle, y),
              lambda game: "Careful!" if game.nudged.warned else "",
              lambda _game, colours: colours.amber, bold=True),
        Words("note", centred(middle, y),
              lambda game: "" if game.tilted_over or game.nudged.warned else game.shown,
              lambda _game, colours: colours.primary, bold=True),
        Dots("spare", Place(Anchor.BOTTOM_LEFT, 6 * size, size, size / 2, 0.9 * size),
             lambda game: game.spare, apart=1.4),
    )  # fmt: skip


class TableLook:
    """How a table and everything on it are drawn."""

    def __init__(self, pieces: Iterable[Piece[Any]] = ()) -> None:
        """Put ``pieces`` on the table (:func:`usual` has some)."""
        self.page: Page[Any] = Page(pieces)

    def draw(self, sketch: Sketch, game: PinballGame) -> None:
        """Draw the table, what's on it, its words, and what moves over them."""
        sketch.frame(0, 0, game.width, game.height)
        self.table(sketch, game)
        self.page.draw(sketch, Box(0, 0, game.width, game.height), game)
        self.moving(sketch, game)

    # ----- the table -----

    def table(self, sketch: Sketch, game: PinballGame) -> None:
        """Draw the walls and every part, as each is now."""
        table = game.table
        for solid in table.walls:
            self.wall(sketch, solid)
        for gate in table.gates:
            colour, width = sketch.colours.faint, sketch.pixels(LINE)
            sketch.line(gate.a, gate.b, colour=colour, width=width)
        for sling in table.slings:
            self.sling(sketch, sling)
        for index, bumper in enumerate(table.bumpers):
            self.bumper(sketch, bumper, game.bumper_lit(index))
        for bank, lights in zip(table.banks, game.lights, strict=True):
            for index, target in enumerate(bank.targets):
                self.target(sketch, target, index in lights.lit)
        for hole in game.holes():
            self.hole(sketch, hole)
        for solid in game.extras():
            self.own(sketch, solid)

    def wall(self, sketch: Sketch, solid: Solid) -> None:
        """Draw one of the table's walls."""
        self._outline(sketch, solid, sketch.colours.muted)

    def own(self, sketch: Sketch, solid: Solid) -> None:
        """Draw something of the game's own that's solid just now, such as a door."""
        self._outline(sketch, solid, sketch.colours.amber)

    def sling(self, sketch: Sketch, sling: Sling) -> None:
        """Draw a slingshot, the face that kicks twice as thick."""
        colours, line = sketch.colours, sketch.pixels(LINE)
        sketch.line(sling.top, sling.inner, colour=self.kick_colour(sketch), width=2 * line)
        sketch.line(sling.top, sling.bottom, colour=colours.muted, width=line)
        sketch.line(sling.bottom, sling.inner, colour=colours.muted, width=line)

    def kick_colour(self, sketch: Sketch) -> str:
        """Return the colour of a slingshot's face."""
        return sketch.colours.amber

    def bumper(self, sketch: Sketch, bumper: Bumper, lit: bool) -> None:
        """Draw a bumper, ``lit`` for a moment after it's hit."""
        colour = sketch.colours.primary
        fill = colour if lit else mix(colour, sketch.colours.surface, UNLIT)
        sketch.circle(bumper.centre, bumper.radius, fill=fill, line=colour)

    def target(self, sketch: Sketch, target: Block, lit: bool) -> None:
        """Draw a target, filled once it's lit."""
        colour = sketch.colours.amber
        self._block(sketch, target, colour, fill=colour if lit else None)

    def hole(self, sketch: Sketch, hole: Hole) -> None:
        """Draw an open hole: dark in either theme."""
        colours = sketch.colours
        dark = min(colours.text, colours.shadow, key=_brightness)
        sketch.circle(hole.centre, hole.radius, fill=dark, line=colours.primary)

    # ----- what moves -----

    def moving(self, sketch: Sketch, game: PinballGame) -> None:
        """Draw the plunger, the flippers, and the ball unless it's down a hole."""
        self.plunger(sketch, game)
        for bar in game.flippers:
            self.flipper(sketch, bar, dead=game.tilted_over)
        if not game.over and game.caught is None:
            self.ball(sketch, game)

    def plunger(self, sketch: Sketch, game: PinballGame) -> None:
        """Draw the plunger, as far back as it's pulled."""
        colours, plunger = sketch.colours, game.table.plunger
        face = plunger.top + game.pull * plunger.depth
        width = plunger.right - plunger.left
        sketch.box(plunger.left, face, width, game.height - face,
                   fill=colours.track, line=colours.muted)  # fmt: skip

    def flipper(self, sketch: Sketch, bar: Flipper, dead: bool) -> None:
        """Draw a flipper, ``dead`` on a tilted table."""
        colour = sketch.colours.faint if dead else sketch.colours.primary
        sketch.line(bar.pivot, bar.tip, colour=colour, width=sketch.pixels(2 * bar.radius))

    def ball(self, sketch: Sketch, game: PinballGame) -> None:
        """Draw the ball."""
        sketch.circle(game.ball.position, game.ball.radius, fill=sketch.colours.text)

    # ----- shapes -----

    def _outline(self, sketch: Sketch, solid: Solid, colour: str) -> None:
        if isinstance(solid, Wall):
            sketch.line(solid.a, solid.b, colour=colour, width=sketch.pixels(LINE))
        elif isinstance(solid, Post):
            sketch.circle(solid.centre, solid.radius, fill=sketch.colours.raised, line=colour)
        else:
            self._block(sketch, solid, colour, fill=sketch.colours.raised)

    def _block(self, sketch: Sketch, box: Block, colour: str, fill: str | None) -> None:
        width, height = box.right - box.left, box.bottom - box.top
        sketch.box(box.left, box.top, width, height, fill=fill, line=colour)


def spikes(sling: Sling, count: int, length: float) -> list[tuple[Vec, Vec]]:
    """Return ``count`` spikes along ``sling``'s face, each from its root to its point."""
    along = sling.inner - sling.top
    out = along.perpendicular().normalised()
    if out.dot(sling.bottom - sling.top) > 0:  # away from the slingshot's own side
        out = -out
    roots = [sling.top + along * ((index + 0.5) / count) for index in range(count)]
    return [(root, root + out * length) for root in roots]


def _brightness(colour: str) -> int:
    """Return how bright ``colour`` (``#RRGGBB``) is: its red, green and blue added."""
    return sum(int(colour[i : i + 2], 16) for i in (1, 3, 5))
