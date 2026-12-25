"""500 made of nothing but the engine's parts, to play with: ``task table:500``.

You're at the foot, North's your partner, and machines play everyone else. ``--phone`` for the
upright table, ``--picture FILE --at STAGE`` draws a moment of it instead (``bidding``,
``kitty``, ``playing``, ``open`` or ``scored``). The rules are those the tests play
(``cardkit/tests/five_hundred.py``).
"""

import argparse
import os
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "cardkit/tests"))

from card_table import DARK, LIGHT, Coloured
from five_hundred import LADDER, PAIRS, SCORING, SECRETS, auction

from alloengine.alone import alone
from alloengine.cards import trick_spec
from cardkit.bidding import Auction, Exchange
from cardkit.ring import RING_UPRIGHT, RING_WIDE
from cardkit.sight import Sight
from cardkit.trickgame import TrickGame, TrickRules
from cardkit.tricks import Tricks

RULES = TrickRules(auction, PAIRS, SECRETS, LADDER, SCORING)
MOMENTS = {
    "bidding": lambda game: isinstance(game.stage, Auction) and game.my_turn,
    "kitty": lambda game: game.putting > 0,
    "playing": lambda game: isinstance(game.stage, Tricks) and game.my_turn
    and len(game.stage.tricks) > 2 and len(game.stage.trick.plays) > 1,
    "open": lambda game: isinstance(game.stage, Tricks) and bool(game.stage.laid_open) and game.my_turn,
    "scored": lambda game: game.result is not None,
}  # fmt: skip


def make(seed, ring):
    """Return a match on a table shaped by ``ring``."""
    return TrickGame(seed, RULES, Coloured(), ring=ring)


def act(game, rolls):
    """Do what a machine would in the player's place."""
    choice = game.machine.choose(Sight.of(game.stage, game.me, SECRETS), rolls)
    game._do(choice)


def reached(moment, ring, seed=1):
    """Return a game that's got to ``moment``."""
    rolls = random.Random(seed)
    while True:
        game = make(seed, ring)
        game.start()
        for _ in range(60_000):
            if MOMENTS[moment](game):
                for _ in range(80):
                    game.top.step()
                if moment == "kitty" and isinstance(game.stage, Exchange):
                    for card in game.top.hand[-3:-1]:
                        game.tap(card)
                    for _ in range(80):
                        game.top.step()
                return game
            if game.my_turn:
                act(game, rolls)
            game.next_hand()
            if game.over:
                break
            game.step()
        seed += 1


def picture(path, moment, ring, seed):
    """Draw ``moment`` of a match."""
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

    from sketchkit.fit import Fit
    from sketchkit.qt.sketch import QtSketch

    app = QGuiApplication([])
    game = reached(moment, ring, seed)
    wide, high = (520, 780) if ring is RING_UPRIGHT else (1240, 680)
    image = QImage(wide, high, QImage.Format.Format_ARGB32)
    image.fill(QColor(DARK.bg))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    game.draw(QtSketch(painter, Fit.of(game.width, game.height, wide, high, 8), DARK))
    painter.end()
    image.save(path)
    del app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phone", action="store_true", help="the upright table")
    parser.add_argument("--picture", metavar="FILE")
    parser.add_argument("--at", choices=MOMENTS, default="playing")
    parser.add_argument("--seed", type=int, default=1)
    chosen = parser.parse_args()
    ring = RING_UPRIGHT if chosen.phone else RING_WIDE
    if chosen.picture:
        picture(chosen.picture, chosen.at, ring, chosen.seed)
        return 0
    from alloengine.qt import run

    spec = trick_spec("tricktable", "500 Table", lambda seed, _name, _keeper: make(seed, ring))
    os.environ["TRICKTABLE_HOME"] = str(Path(tempfile.gettempdir()) / "alloengine-trick-table")
    size = (620, 960) if chosen.phone else (1240, 800)
    return run(alone(spec, LIGHT, DARK, size=size), [])


if __name__ == "__main__":
    raise SystemExit(main())
