"""A trek with nothing but the engine's parts, to play with: ``task table:trek``.

``--picture FILE --at MOMENT`` draws a moment of it instead (``start``, ``out``, ``bump``,
``vault``, ``over`` or ``classic``), ``--light`` in the light theme, ``--dressed`` in colours of
its own. It isn't a game to keep: a small land of plain shapes to try every part in, with a vault
as near as the first ring so a key, a gate and a chest are soon found.
"""

import argparse
import os
import random
import tempfile
from pathlib import Path

from card_table import DARK, LIGHT

from alloengine.alone import alone
from alloengine.trek import trek_spec
from arcadekit.goals import Amount
from trekkit.land import Land, Landmark
from trekkit.look import SnakeLook, TrekLook, usual
from trekkit.maps import Legend, padded
from trekkit.pickups import Pickup, have
from trekkit.recipes import NONE, Cast, Clumps, Recipe, Scatter
from trekkit.signs import As, berries, creature, lump
from trekkit.snake import Classic, SnakeGame
from trekkit.things import Kind, Leaves, Thing
from trekkit.walks import Chase, Forage, Patrol, Plod, Wander
from trekkit.ways import Way
from trekkit.wilds import WildGame, Wilds
from trekkit.worn import PLAIN, Worn

BREAD = Pickup("a", "Bread", worth=1, grows=1, shared=True)
BERRIES = Pickup("u", "Berries", grows=1)
TONIC = Pickup("p", "Tonic", worth=1, seconds=8, hits=2, braces=True)
SHIELD = Pickup("o", "Shield", worth=1, seconds=12, blocks=3)
CHARM = Pickup("z", "Charm", worth=1, seconds=10, calms=True)
FEAST = Pickup("f", "Feast", worth=5, grows=4)
PICKUPS = (BREAD, BERRIES, TONIC, SHIELD, CHARM, FEAST)

ROCK = Kind("#", "Rock")
CRATE = Kind("c", "Crate", 2, worth=1, leaves=Leaves(BREAD, 0.5))
THORNS = Kind(".", "Thorns", 1, worth=2)
WEB = Kind("~", "Web", solid=False, slows=4)
KEY = Kind("k", "Key", solid=False, keys=1)
GATE = Kind("D", "Gate", locked=True)
CHEST = Kind("C", "Chest", locked=True, worth=20, leaves=Leaves(FEAST))
RAT = Kind("r", "Rat", 1, worth=1, walk=Wander, every=40)
BEETLE = Kind("b", "Beetle", 3, worth=3, walk=Plod, every=30)
MAGPIE = Kind("m", "Magpie", 1, worth=1, walk=Forage, every=24)
IMP = Kind("i", "Imp", 2, worth=2, walk=Chase, every=34)
GUARD = Kind("g", "Guard", 6, worth=8, walk=Patrol, every=42)

SIZE = 16
START = padded(
    SIZE, "", "   c     a", "", "      a    .", "", "  r", "       S   a", "", "   .    c",
    "", "  a      p",
)  # fmt: skip
VAULT = padded(
    SIZE, "", "  k", "", "    #######", "    #g    #", "    # C   D  a", "    #     #",
    "    #######", "", "  ~~       k", "  ~o", "      z",
)  # fmt: skip
LAND = Land(
    SIZE,
    Legend((ROCK, CRATE, THORNS, WEB, KEY, GATE, CHEST, RAT, BEETLE, MAGPIE, IMP, GUARD), PICKUPS),
    START,
    Recipe(
        Clumps(ROCK, Amount(1, 1, most=4), extra=1),
        (
            Scatter(CRATE, extra=2),
            Scatter(THORNS, NONE, extra=2),
            Scatter(WEB, NONE, extra=1),
            Scatter(BREAD, Amount(3, -1, every=2), extra=1),
            Scatter(BERRIES, NONE, extra=2),
            *(Scatter(rare, chance=0.25) for rare in (TONIC, SHIELD, CHARM)),
            Cast(
                ((RAT, 1), (MAGPIE, 1), (BEETLE, 1), (IMP, 2), (GUARD, 3)),
                Amount(1, 1, every=3), extra=1, most=4,
            ),
        ),
    ),
    (Landmark("The vault", 1, VAULT),),
    chance=0.2,
)  # fmt: skip
DRESSED = Worn("#E879A6", "#F5C451", "#7DD3A8", "#3B4A8C", "#F5C451", "#FFFFFF")

LOOK = TrekLook(
    {
        THORNS: As(lump, "green"),
        BERRIES: As(berries, "purple"),
        RAT: As(creature, "faint", "R"),
        BEETLE: As(creature, "red", "B"),
        MAGPIE: As(creature, "purple", "M"),
        IMP: As(creature, "green", "I"),
        GUARD: As(creature, "text", "G"),
    },
    usual(PICKUPS, lambda _game: "Turn away from what you bump into, or keep going to bash it"),
    top=1,
    bottom=1,
)
SNAKE = SnakeLook()


class Trek(WildGame):
    """A party of six, out into the land."""

    width, height = 24.0, 18.0
    wilds = Wilds(LAND)


def make(seed, variant, _keeper):
    """Return a new game, dressed if its mode says so."""
    game = SnakeGame(seed, Classic()) if variant.endswith("classic") else Trek(seed)
    game.worn = DRESSED if variant.endswith("dressed") else PLAIN
    return game


def draw(sketch, game):
    """Draw either."""
    (SNAKE if isinstance(game, SnakeGame) else LOOK).draw(sketch, game)


def reached(moment):
    """Return a game that's got to ``moment``, led by a hand that keeps going right and down."""
    if moment == "vault":
        place = next((x, 1) for x in range(1, 99) if LAND.landmark(3, (x, 1)))
        game = Trek(3)
        game.start()
        game.line.cells = type(game.line.cells)(
            (place[0] * SIZE + 1 - n, SIZE + 8) for n in range(6)
        )
        game.move()
        return game
    game, hand = make(3, "classic" if moment == "classic" else "", None), random.Random(5)
    if moment == "start":
        return game
    if moment == "bump":
        have(game.had, SHIELD)
        game.ground.put(Thing(CRATE, Way.RIGHT.beyond(game.line.head)))
        game.start()
        game.move()
        return game
    game.start()
    for tick in range(100_000):
        there = {
            "out": tick > 2500 and game.line.length > 7 and not isinstance(game, SnakeGame),
            "over": False,
            "classic": game.score > 5,
        }[moment]
        if there or game.over:
            break
        if tick % 9 == 0:
            lead(game, hand)
        game.step()
    return game


def lead(game, hand):
    """Turn to a way that's free, for food if it's a step nearer."""
    line, trek = game.line, isinstance(game, Trek)
    foods = game.ground.pickups(line.head) if trek else (game.food,)

    def worth(way):
        cell = way.beyond(line.head)
        thing = game.ground.thing_at(cell) if trek else None
        out = not trek and not (0 <= cell[0] < 24 and 0 <= cell[1] < 16)
        shut = cell in line.cells or out or (thing is not None and thing.kind.solid)
        near = min((abs(cell[0] - x) + abs(cell[1] - y) for x, y in foods), default=0)
        return -near - 100 * shut + hand.random()

    line.turn(max(Way, key=worth))


def picture(path, moment, worn, colours):
    """Draw ``moment`` of a game."""
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

    from sketchkit.fit import Fit
    from sketchkit.qt.sketch import QtSketch

    app = QGuiApplication([])
    game = reached(moment)
    game.worn = worn
    wide, high = 1200, 900
    image = QImage(wide, high, QImage.Format.Format_ARGB32)
    image.fill(QColor(colours.bg))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw(QtSketch(painter, Fit.of(game.width, game.height, wide, high, 8), colours), game)
    painter.end()
    image.save(path)
    del app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--picture", metavar="FILE")
    moments = ("start", "out", "bump", "vault", "over", "classic")
    parser.add_argument("--at", choices=moments, default="out")
    parser.add_argument("--dressed", action="store_true")
    parser.add_argument("--light", action="store_true")
    chosen = parser.parse_args()
    if chosen.picture:
        worn = DRESSED if chosen.dressed else PLAIN
        picture(chosen.picture, chosen.at, worn, LIGHT if chosen.light else DARK)
        return 0
    from alloengine.qt import run

    spec = trek_spec(
        "trektable",
        "Trek Table",
        make,
        draw,
        modes=(("", "Trek"), ("dressed", "Dressed"), ("classic", "Classic")),
        controls="Arrow keys or WASD lead the party  ·  bump something: turn away, or keep"
        " going to bash it  ·  keys open gates and chests",
    )
    os.environ["TREKTABLE_HOME"] = str(Path(tempfile.gettempdir()) / "alloengine-trek-table")
    return run(alone(spec, LIGHT, DARK, size=(1100, 900)), [])


if __name__ == "__main__":
    raise SystemExit(main())
