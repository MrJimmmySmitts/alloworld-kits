"""Breaking walls with nothing but the engine's parts, to play with: ``task table:bricks``.

``--picture FILE --at MOMENT`` draws a moment of it instead (``start``, ``play``, ``hot`` or
``over``), ``--dressed`` in the colours worn, ``--light`` in the light theme. It isn't a game to
keep: plain shapes, three drawn walls and then made-up ones, to try each kind of block, a crack
running on, moss creeping, the ball heating up and being cooled.
"""

import argparse
import math
import os
import tempfile
from pathlib import Path

from card_table import DARK, LIGHT

from alloengine.alone import alone
from alloengine.bricks import brick_spec
from arcadekit.buildup import Buildup
from arcadekit.core import Control
from arcadeshell.spec import DEFAULT_KEYS, TouchButton
from ballkit.blocks import Kind, Kinds
from ballkit.bricks import BrickGame, Court
from ballkit.grid import WallGrid
from ballkit.look import BrickLook, usual
from ballkit.making import Gap, Recipe, Run, made
from ballkit.maps import WallMap, read
from ballkit.spreading import Creeps, RunsOn
from ballkit.wall import Wall
from ballkit.worn import PLAIN, Worn
from hudkit.place import Anchor, Place
from hudkit.showing import Bar, Words
from sketchkit.palette import mix

BRICK = Kind("b", "Brick", 1, 10)
TOUGH = Kind("t", "Tough", 3, 40)
CRACK = Kind("c", "Crack", 1, 15)
MOSS = Kind("m", "Moss", 1, 20)
BONUS = Kind("g", "Bonus", 1, 100, optional=True)
STONE = Kind("s", "Stone", None)
KINDS = Kinds((BRICK, TOUGH, CRACK, MOSS, BONUS, STONE))
GRID = WallGrid(14, 10, 2.0, 1.0, top=5.0)
COURT = Court(28, 36, GRID, paddle_top=33.0, paddle_width=5.0,
              speeds=(16.0, 19.0, 22.0, 25.0), at_hits=(6, 16, 32))  # fmt: skip
WALLS = (
    WallMap("Tough and cracks", ("bbbbbbbbbbbbbb", "bbtbbcbbcbbtbb", "bbtbbbggbbbtbb",
                                 "bbbbcbbbbcbbbb")),
    WallMap("Moss and stone", ("bbbbmbbbbmbbbb", "bbbbbbbbbbbbbb", "sss  bttb  sss",
                               "bbbbbbbbbbbbbb", "gb          bg")),
    WallMap("All of it", ("tttttttttttttt", "bcbbbmbbmbbbcb", "bbssb gg bssbb",
                          "bbbbcbbbbcbbbb", "tbbbbbttbbbbbt")),
)  # fmt: skip
RECIPE = Recipe(6, BRICK, ((TOUGH, 0.15), (CRACK, 0.1), (MOSS, 0.03), (BONUS, 0.05)),
                Run(STONE, 0.3, 2, 4), Gap(0.3, 3))  # fmt: skip
DRESSED = Worn("#FFF3C4", "#C084FC", "#F0A0C0", "#304090", "#7DD3FC", "#FDE68A")
HOTTEST = 3


class Table(BrickGame):
    """The walls, and a ball that hits harder the hotter it is."""

    def __init__(self, seed, worn=PLAIN):
        super().__init__(seed, COURT, balls=5)
        self.worn = worn
        self.heat = Buildup(1.5, HOTTEST, vents=3)
        self.next_wall()

    def build(self, number):
        drawn = number <= len(WALLS)
        wall = WALLS[number - 1] if drawn else WallMap("Made up", made(RECIPE, 14, self.random))
        self.name = wall.name
        self.heat = Buildup(1.5, HOTTEST, vents=3)
        return Wall(GRID, read(wall, KINDS, GRID), self.random, (RunsOn(CRACK), Creeps(MOSS, 8)))

    def pressed(self, control):
        if control is Control.DOWN:
            self.heat.vent()
        else:
            super().pressed(control)

    def in_play(self):
        self.heat.step()
        self.damage = 1 + self.heat.level
        super().in_play()

    def launched(self):
        self.heat.clear()

    def paddle_hit(self):
        self.heat.clear()


def warmth(game, colours):
    """Return the colour of the ball's heat."""
    ladder = (colours.muted, colours.amber, colours.red, mix(colours.amber, "#FFFFFF", 0.6))
    return ladder[game.heat.level]


class Look(BrickLook):
    """The engine's look, with a ball that shows its heat."""

    def ball_colours(self, game, colours):
        if not game.heat.level:
            return super().ball_colours(game, colours)
        return warmth(game, colours), colours.red if game.heat.level == HOTTEST else None


LOOK = Look(KINDS, (
    *usual(),
    Words("name", Place(Anchor.TOP, 12, 0.8, 0, 0.8), lambda game: game.name, bold=True),
    Bar("heat", Place(Anchor.TOP_LEFT, 9, 0.7, 0.8, 2.55), lambda game: game.heat.share, warmth),
    Words("hits", Place(Anchor.TOP, 8, 0.8, 0.5, 2.5),
          lambda game: f"Hits for {1 + game.heat.level}", bold=True),
    Words("cools", Place(Anchor.TOP_RIGHT, 6, 0.8, 0.5, 2.5),
          lambda game: f"Cool ×{game.heat.vents}", lambda _game, colours: colours.muted),
))  # fmt: skip


def make(seed, variant, _keeper):
    """Return a new game, dressed if its mode says so."""
    return Table(seed, DRESSED if variant.endswith("dressed") else PLAIN)


def reached(moment, worn):
    """Return a game that's got to ``moment``."""
    game = Table(3, worn)
    if moment == "start":
        return game
    game.start()
    for n in range(200_000):
        game.launch()
        if moment != "over":
            game.paddle.target = game.ball.position.x + 2.2 * math.sin(n / 700)
        game.step()
        hot = game.heat.level >= (2 if moment == "hot" else 0)
        if game.over or (moment != "over" and game.score > 500 and list(game.flashes) and hot):
            break
    return game


def picture(path, moment, worn, colours):
    """Draw ``moment`` of a game."""
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

    from sketchkit.fit import Fit
    from sketchkit.qt.sketch import QtSketch

    app = QGuiApplication([])
    game = reached(moment, worn)
    wide, high = 720, 920
    image = QImage(wide, high, QImage.Format.Format_ARGB32)
    image.fill(QColor(colours.bg))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    LOOK.draw(QtSketch(painter, Fit.of(game.width, game.height, wide, high, 8), colours), game)
    painter.end()
    image.save(path)
    del app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--picture", metavar="FILE")
    parser.add_argument("--at", choices=("start", "play", "hot", "over"), default="play")
    parser.add_argument("--dressed", action="store_true")
    parser.add_argument("--light", action="store_true")
    chosen = parser.parse_args()
    if chosen.picture:
        worn = DRESSED if chosen.dressed else PLAIN
        picture(chosen.picture, chosen.at, worn, LIGHT if chosen.light else DARK)
        return 0
    from alloengine.qt import run

    spec = brick_spec(
        "bricktable",
        "Brick Table",
        make,
        LOOK,
        modes=(("", "Plain"), ("dressed", "Dressed")),
        keys=DEFAULT_KEYS,
        buttons=(TouchButton("Cool", Control.DOWN),),
        controls="Arrow keys, A and D, or the mouse move the paddle"
        "  ·  Enter, ↑ or a click serves  ·  ↓ or S cools the ball",
    )
    os.environ["BRICKTABLE_HOME"] = str(Path(tempfile.gettempdir()) / "alloengine-brick-table")
    return run(alone(spec, LIGHT, DARK, size=(760, 1000)), [])


if __name__ == "__main__":
    raise SystemExit(main())
