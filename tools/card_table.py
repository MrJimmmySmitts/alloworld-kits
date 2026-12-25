"""A solitaire made of nothing but the engine's parts, to play with: ``task table``.

``task table -- yukon`` (or ``freecell``, ``klondike``), and ``--phone`` for the upright table.
Drag cards, tap one to send it home or to the first place that takes it, tap the stock to turn
it. Its deals can all be won (``tools/deals``, found by ``python -m cardkit.prove``). Each win
raises the player's level, which opens card backs; they're kept in this computer's temporary
folder, so that can be tried too (``--wins 6`` starts with six, ``--fresh`` with none).
``--picture FILE`` draws a moment of it instead.
"""

import argparse
import json
import os
import random
import tempfile
from pathlib import Path

from alloengine.alone import alone
from alloengine.cards import card_spec
from alloengine.progress import PerVariant, Pick, Progression, Unlock, Unlocks
from arcadekit.growth import Levels
from cardkit.advice import CELLS, USUAL, Advice
from cardkit.cards import KING
from cardkit.frame import UPRIGHT, WIDE
from cardkit.game import Setup, SolitaireGame
from cardkit.look import CardLook
from cardkit.placing import Builds, Closed, Holds, Lifts, LiftsRun, OneByOne, Starts
from cardkit.proven import Proven
from cardkit.runs import alternates
from cardkit.solitaire import TURN, Dealt, Kind, Solitaire, Stock, homes
from hudkit.choosing import Chooser
from sketchkit.palette import Palette, mix

COLUMN = (Builds(alternates), Starts(KING), LiftsRun(alternates))
KLONDIKE = Solitaire(
    (
        Kind("stock", rules=(Closed(), Lifts(0))),
        Kind("waste", rules=(Closed(), Lifts(1))),
        homes(),
        Kind("column", 7, COLUMN, turns_up=True),
    ),
    Dealt("column", up=(1,) * 7, down=range(7)),
    Stock(draw=1),
)
FREECELL = Solitaire(
    (
        Kind("cell", 4, rules=(Holds(1), Lifts(1))),
        homes(),
        Kind("column", 8, rules=(Builds(alternates), OneByOne(), LiftsRun(alternates))),
    ),
    Dealt("column", up=(7,) * 4 + (6,) * 4, across=True),
)
YUKON = Solitaire(
    (homes(), Kind("column", 7, turns_up=True, rules=(Builds(alternates), Starts(KING)))),
    Dealt("column", up=(1,) + (5,) * 6, down=range(7)),
)
"""Each by its name, for ``python -m cardkit.prove card_table:YUKON tools/deals/yukon.txt``."""
DEALS = Path(__file__).parent / "deals"
TOPS = "home " * 4


def listed(name):
    """Return what reads the deals listed for ``name``."""
    return lambda: Proven.read((DEALS / f"{name}.txt").read_text("utf-8"))


GAMES = {
    "klondike": Setup(KLONDIKE, ("stock waste . " + TOPS, "column " * 7), listed("klondike")),
    "freecell": Setup(FREECELL, ("cell " * 4 + TOPS, "column " * 8), listed("freecell"),
                      Advice((*USUAL, *CELLS))),
    "yukon": Setup(YUKON, (". . . " + TOPS, "column " * 7), listed("yukon"), widest=12),
}  # fmt: skip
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


class Game(SolitaireGame):
    """A deal of any of them, with a button for the card backs."""

    def __init__(self, seed, name, keeper=None, *, frame=WIDE):
        self.keeper = keeper
        look = Coloured()
        if keeper:
            look.key = BACKS.picked(keeper.picked(BACK), self.level()).key
        super().__init__(seed, GAMES[name or "klondike"], look, frame=frame)

    def level(self):
        return self.keeper.progress.level if self.keeper else 1

    def buttons(self):
        backs = Chooser(
            "backs", None, "Backs", BACKS, level=Game.level, picked=lambda game: game.look.key,
            pick=Game.turn_backs, live=lambda game: game.playable, **self.button_looks,
        )  # fmt: skip
        return [*super().buttons(), backs]

    def turn_backs(self, key):
        self.look.key = key
        self.keeper.pick(BACK, key)
        self.redraw()


def picture(path, name, *, upright):
    """Draw ``name`` a little way in, with a card in hand and a hint lit."""
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

    from sketchkit.fit import Fit
    from sketchkit.qt.sketch import QtSketch

    app = QGuiApplication([])
    game = Game(7, name, frame=UPRIGHT if upright else WIDE)
    game.start()
    chance = random.Random(3)
    for _ in range(14):
        moves = game.top.play.solitaire.moves(game.top.table)
        game.top.do(chance.choice(moves) if moves else TURN)
    for _ in range(60):
        game.step()
    game.ask()
    wide, high = (500, 750) if upright else (1240, 680)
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
    frame = UPRIGHT if chosen.phone else WIDE
    spec = card_spec(
        "cardtable", "Card Table",
        lambda seed, name, keeper: Game(seed, name, keeper, frame=frame), frame,
        controls="Drag cards, or tap one to send it",
        variants=tuple((name, name.capitalize()) for name in names),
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
