"""A solitaire made of nothing but the engine's parts, to play with: ``task table``.

``task table -- yukon`` (or ``freecell``, ``klondike``), and ``--phone`` for the upright table.
Drag cards, tap one to send it home or to the first place that takes it, tap the stock to turn
it. It keeps nothing, and picks no winnable deal. ``--picture FILE`` draws a moment of it instead.
"""

import argparse
import os
import random
import tempfile

from alloengine.alone import GameSpec, alone
from alloengine.play import ArcadeGame, Vec
from cardkit.cards import ACE, KING, Suit
from cardkit.layout import Fanned, Side, seated
from cardkit.look import CardLook
from cardkit.pieces import Cards
from cardkit.placing import (
    Builds,
    Closed,
    Holds,
    Lifts,
    LiftsRun,
    OneByOne,
    OwnSuit,
    Starts,
    Takes,
)
from cardkit.runs import alternates, next_in_suit
from cardkit.solitaire import TURN, Dealt, Kind, Round, Solitaire, Stock
from cardkit.tabletop import Tabletop
from hudkit.buttons import Button
from hudkit.pieces import Page, Piece
from hudkit.place import Box, Place
from sketchkit.palette import Palette

HOMES = Kind(
    "home",
    4,
    home=True,
    rules=(Takes(1), OwnSuit(tuple(Suit)), Builds(next_in_suit), Starts(ACE), Lifts(1)),
)
TOPS = "home " * 4
GAMES = {
    "klondike": (
        Solitaire(
            (
                Kind("stock", rules=(Closed(), Lifts(0))),
                Kind("waste", rules=(Closed(), Lifts(1))),
                HOMES,
                Kind(
                    "column",
                    7,
                    turns_up=True,
                    rules=(Builds(alternates), Starts(KING), LiftsRun(alternates)),
                ),
            ),
            Dealt("column", up=(1,) * 7, down=range(7)),
            Stock(draw=1),
        ),
        ("stock waste . " + TOPS, "column " * 7),
    ),
    "freecell": (
        Solitaire(
            (
                Kind("cell", 4, rules=(Holds(1), Lifts(1))),
                HOMES,
                Kind("column", 8, rules=(Builds(alternates), OneByOne(), LiftsRun(alternates))),
            ),
            Dealt("column", up=(7,) * 4 + (6,) * 4, across=True),
        ),
        ("cell " * 4 + TOPS, "column " * 8),
    ),
    "yukon": (
        Solitaire(
            (HOMES, Kind("column", 7, turns_up=True, rules=(Builds(alternates), Starts(KING)))),
            Dealt("column", up=(1,) + (5,) * 6, down=range(7)),
        ),
        (". . . " + TOPS, "column " * 7),
    ),
}
LIES = {"waste": Side(0.42, shown=3), "column": Fanned(up=0.3, down=0.14)}
LIGHT = Palette(
    "light",
    "#EEF1F7",
    "#FFFFFF",
    "#FFFFFF",
    "#F5F7FB",
    "#E9EDF4",
    "#DDE2EB",
    "#DADFEA",
    "#0D1117",
    "#5B6474",
    "#9AA2B1",
    "#F1F4FE",
    "#1D6F5C",
    "#155446",
    "#FFFFFF",
    "#DDF3EC",
    "#047857",
    "#B45309",
    "#6D28D9",
    "#DC2626",
)
DARK = Palette(
    "dark",
    "#0D1117",
    "#161B22",
    "#222A35",
    "#0F141B",
    "#0F141B",
    "#2A313B",
    "#07090C",
    "#E6EDF3",
    "#8B949E",
    "#4F5866",
    "#1D2533",
    "#4FC3A1",
    "#7AD9BD",
    "#06201A",
    "#12372D",
    "#10B981",
    "#F59E0B",
    "#8B5CF6",
    "#EF4444",
)


class Game(ArcadeGame):
    """A deal of any of them."""

    def __init__(self, seed, name, *, upright):
        super().__init__(seed)
        kind, rows = GAMES[name or "klondike"]
        self.look = CardLook()
        if upright:
            self.width, self.height = 100.0, 150.0
            piles, bar = Box(2, 2, 96, 129), Box(2, 137, 96, 11).across(3, 1.5)
        else:
            self.width, self.height = 176.0, 96.0
            piles, bar = Box(0, 2, 148, 92), Box(150, 26, 24, 30.5).down(3, 2.5)
        size = 3.3 if upright else 2.9
        layout = seated(
            rows, piles, gap=Vec(1, 4) if upright else Vec(2.6, 3.5), widest=15.6, lies=LIES
        )
        self.top = Tabletop(Round(kind, kind.deal(seed % 100_000)), layout)
        moved = lambda game: game.top.play.moved  # noqa: E731
        whole = Box(0, 0, self.width, self.height)
        self.page = Page([
            Piece("cloth", Place.fixed(whole), lambda sketch, box, _: sketch.box(*box.sides, fill=sketch.colours.surface)),
            Cards(),
            Button("undo", Place.fixed(bar[0]), "Undo", lambda game: game.top.undo(), live=moved, size=size),
            Button("hint", Place.fixed(bar[1]), "Hint", Game.hint, live=Game.useful, size=size),
            Button("restart", Place.fixed(bar[2]), "Restart", lambda game: game.top.restart(), live=moved, size=size),
        ])  # fmt: skip
        self.whole = whole

    def useful(self):
        """Return the first move there is (this has no advice yet), or the stock."""
        play = self.top.play
        moves = play.solitaire.moves(play.now)
        homeward = [move for move in moves if move.to.kind == "home"]
        return (homeward or moves or [TURN if TURN.ready(play) else None])[0]

    def hint(self):
        self.top.hint(self.useful())

    def update(self):
        self.top.step()
        play = self.top.play
        self.score = play.solitaire.home(play.now)
        if play.solitaire.won(play.now) and not self.top.gliding:
            self.won = True
            self.end()

    def pointed(self, x, y, *, alt):
        self.start()
        at, top = Vec(x, y), self.top
        if self.page.press(at, self.whole, self):
            return
        found = top.under(at)
        if found is None:
            return
        if found.spot.kind == "stock":
            top.do(TURN)
        elif found.size and found.spot.kind != "home" and not top.just_sent(found.spot):
            moves = [
                m
                for m in top.play.solitaire.moves(top.table)
                if m.source == found.spot and m.size == found.size
            ]
            moves.sort(key=lambda move: move.to.kind != "home")
            if moves:
                top.do(moves[0])
                top.sent(found.spot)
            else:
                top.refuse(found.spot, found.size)

    def grabbed(self, x, y):
        self.start()
        self.top.pick_up(Vec(x, y))

    def aimed(self, x, y):
        self.top.carry(Vec(x, y))

    def dropped(self, x, y):
        self.top.put_down(Vec(x, y))

    def lost(self):
        self.top.let_go()


def draw(sketch, game):
    game.page.draw(sketch, game.whole, game)


def picture(path, name, *, upright):
    """Draw ``name`` a little way in, with a card in hand and a hint lit."""
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

    from sketchkit.fit import Fit
    from sketchkit.qt.sketch import QtSketch

    app = QGuiApplication([])
    game = Game(7, name, upright=upright)
    game.start()
    chance = random.Random(3)
    for _ in range(14):
        moves = game.top.play.solitaire.moves(game.top.table)
        game.top.do(chance.choice(moves) if moves else TURN)
    for _ in range(60):
        game.step()
    game.hint()
    wide, high = (500, 750) if upright else (1240, 680)
    image = QImage(wide, high, QImage.Format.Format_ARGB32)
    image.fill(QColor(DARK.bg))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw(QtSketch(painter, Fit.of(game.width, game.height, wide, high, 8), DARK), game)
    painter.end()
    image.save(path)
    del app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", nargs="?", choices=sorted(GAMES), default="yukon")
    parser.add_argument("--phone", action="store_true", help="the upright table")
    parser.add_argument("--picture", metavar="FILE")
    chosen = parser.parse_args()
    if chosen.picture:
        picture(chosen.picture, chosen.game, upright=chosen.phone)
        return 0
    from alloengine.qt import run

    names = [chosen.game, *(name for name in GAMES if name != chosen.game)]
    spec = GameSpec(
        "cardtable", "Card Table", lambda seed, name, _player: Game(seed, name, upright=chosen.phone), draw,
        ready="Drag a card, or tap one to send it", over_banner=False, drags=True, counter="HOME",
        controls="Drag cards, or tap one to send it", banner_at=140.0 if chosen.phone else 86.0,
        variants=tuple((name, name.capitalize()) for name in names),
        look=lambda game: (game.top.changes, game.phase, game.ticks if game.top.gliding else 0),
    )  # fmt: skip
    os.environ["CARDTABLE_HOME"] = tempfile.mkdtemp(prefix="cardtable-")
    return run(alone(spec, LIGHT, DARK, size=(620, 900) if chosen.phone else (1240, 800)), [])


if __name__ == "__main__":
    raise SystemExit(main())
