"""A solitaire made of nothing but the engine's parts, to play with: ``task table``.

``task table -- yukon`` (or ``freecell``, ``klondike``), and ``--phone`` for the upright table.
Drag cards, tap one to send it home or to the first place that takes it, tap the stock to turn
it. Its deals can all be won (``tools/deals``, found by ``python -m cardkit.prove``). Each win
raises the player's level, which opens card backs; they're kept in this computer's temporary
folder, so that can be tried too (``--wins 6`` starts with six, ``--fresh`` with none). ``--picture FILE`` draws a moment of it instead.
"""

import argparse
import json
import os
import random
import tempfile
from pathlib import Path

from alloengine.alone import GameSpec, alone
from alloengine.play import ArcadeGame, Vec
from alloengine.progress import PerVariant, Pick, Progression, Unlock, Unlocks
from arcadekit.growth import Levels
from cardkit.advice import CELLS, USUAL, Advice
from cardkit.cards import ACE, KING, Suit
from cardkit.guided import Guided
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
from cardkit.proven import Proven
from cardkit.runs import alternates, next_in_suit
from cardkit.solitaire import TURN, Dealt, Kind, Round, Solitaire, Stock
from hudkit.buttons import Button
from hudkit.pieces import Page, Piece
from hudkit.place import Box, Place
from sketchkit.palette import Palette, mix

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
KLONDIKE, FREECELL, YUKON = (GAMES[name][0] for name in ("klondike", "freecell", "yukon"))
"""Each by its name, for ``python -m cardkit.prove card_table:YUKON tools/deals/yukon.txt``."""
DEALS = Path(__file__).parent / "deals"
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


BACKS = Unlocks(
    "card back", (Unlock("green", "Green"), Unlock("amber", "Amber", 2), Unlock("violet", "Violet", 3), Unlock("red", "Red", 4)),
)  # fmt: skip
BACK = Pick("back", BACKS)
WON = PerVariant("won", lambda _game: 1)
PROGRESSION = Progression(
    counts=lambda game: game.won, xp=WON, levels=Levels(step=1, top=4), picks=(BACK,),
    player=lambda keeper: keeper, who="Dealer", unit="wins", top="every card back open",
)  # fmt: skip


class Coloured(CardLook):
    """Plain cards, their backs in the colour picked."""

    key = "green"

    def back(self, sketch, box, *, covered):
        super().back(sketch, box, covered=covered)
        if not covered:
            colours, rim = sketch.colours, box.width * 0.09
            named = {"amber": colours.amber, "violet": colours.purple, "red": colours.red}
            colour = named.get(self.key, colours.primary)
            sketch.box(box.x + rim, box.y + rim, box.width - 2 * rim, box.height - 2 * rim,
                       fill=mix(colour, colours.raised, 0.35), radius=box.width * self.round)  # fmt: skip


class Back(Button):
    """The next card back, of those open."""

    def says(self, game):
        return BACKS.picked(game.look.key, 9).name

    def under(self, game):
        return "card back"

    def tapped(self, game):
        game.turn_backs()


class Help(Button):
    """A hint, until the rest is only tidying up: then it does it."""

    def says(self, game):
        top = game.top
        return "Finish" if top.ending else "No moves" if top.stuck or top.no_hint else "Hint"

    def strong(self, game):
        return bool(game.top.ending)

    def tapped(self, game):
        game.top.finish() or game.top.ask()


class Game(ArcadeGame):
    """A deal of any of them."""

    def __init__(self, seed, name, *, upright, keeper=None):
        super().__init__(seed)
        kind, rows = GAMES[name or "klondike"]
        self.keeper = keeper
        self.look = Coloured()
        if keeper:
            self.look.key = BACKS.picked(keeper.picked(BACK), keeper.progress.level).key
        if upright:
            self.width, self.height = 100.0, 150.0
            piles, bar = Box(2, 2, 96, 129), Box(2, 137, 96, 11).across(4, 1.5)
        else:
            self.width, self.height = 176.0, 96.0
            piles, bar = Box(0, 2, 148, 92), Box(150, 22, 24, 41.5).down(4, 2.5)
        size = 3.3 if upright else 2.9
        layout = seated(
            rows, piles, gap=Vec(1, 4) if upright else Vec(2.6, 3.5), widest=15.6, lies=LIES
        )
        deals = Proven.read((DEALS / f"{name or 'klondike'}.txt").read_text("utf-8"))
        advice = Advice((*USUAL, *CELLS)) if name == "freecell" else Advice()
        self.top = Guided(Round(kind, kind.deal(deals.pick(seed))), layout, advice)
        whole = Box(0, 0, self.width, self.height)
        self.page = Page([
            Piece("cloth", Place.fixed(whole), lambda sketch, box, _: sketch.box(*box.sides, fill=sketch.colours.surface)),
            Cards(),
            Button("undo", Place.fixed(bar[0]), "Undo", lambda game: game.top.undo(), live=Game.moved, size=size),
            Help("help", Place.fixed(bar[1]), size=size),
            Button("restart", Place.fixed(bar[2]), "Restart", lambda game: game.top.restart(), live=Game.moved, size=size),
            Back("back", Place.fixed(bar[3]), live=Game.has_backs, size=size),
        ])  # fmt: skip
        self.whole = whole

    def level(self):
        return self.keeper.progress.level if self.keeper else 1

    def has_backs(self):
        return len(BACKS.open(self.level())) > 1

    def turn_backs(self):
        self.look.key = BACKS.after(self.look.key, self.level()).key
        self.keeper.pick(BACK, self.look.key)
        self.top.changes += 1

    def moved(self):
        return self.top.play.moved and not self.top.finishing

    def update(self):
        self.top.step()
        play = self.top.play
        self.score = play.solitaire.home(play.now)
        if play.solitaire.won(play.now) and not self.top.gliding:
            self.won = True
            self.end()

    def pointed(self, x, y, *, alt):
        self.start()
        at = Vec(x, y)
        if not self.page.press(at, self.whole, self):
            self.top.tap(at, home=alt)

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
    game.top.ask()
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
    parser.add_argument("--wins", type=int, default=0, help="start with this many won")
    parser.add_argument("--fresh", action="store_true", help="start with none")
    parser.add_argument("--picture", metavar="FILE")
    chosen = parser.parse_args()
    if chosen.picture:
        picture(chosen.picture, chosen.game, upright=chosen.phone)
        return 0
    from alloengine.qt import run

    names = [chosen.game, *(name for name in GAMES if name != chosen.game)]
    spec = GameSpec(
        "cardtable", "Card Table", lambda seed, name, keeper: Game(seed, name, upright=chosen.phone, keeper=keeper), draw,
        ready="Drag a card, or tap one to send it", over_banner=False, drags=True, counter="HOME",
        controls="Drag cards, or tap one to send it", banner_at=140.0 if chosen.phone else 86.0,
        variants=tuple((name, name.capitalize()) for name in names),
        look=lambda game: (game.top.changes, game.phase, game.ticks if game.top.gliding else 0),
    )  # fmt: skip
    home = Path(tempfile.gettempdir()) / "alloengine-card-table"
    os.environ["CARDTABLE_HOME"] = str(home)
    save = home / "save.json"
    if chosen.fresh or chosen.wins:
        home.mkdir(exist_ok=True)
        save.write_text(json.dumps({"version": 1, "won": {chosen.game: chosen.wins}}), "utf-8")
    size = (620, 900) if chosen.phone else (1240, 800)
    return run(alone(spec, LIGHT, DARK, size=size, progression=PROGRESSION), [])


if __name__ == "__main__":
    raise SystemExit(main())
