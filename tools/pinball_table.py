"""Pinball with nothing but the engine's parts, to play with: ``task table:pinball``.

``--picture FILE --at MOMENT`` draws a moment of it instead (``start``, ``play``, ``open``,
``hole``, ``tilt`` or ``over``), ``--light`` in the light theme. It isn't a game to keep: plain
shapes, a goal each round that opens the hole at the top, and combos, to try every part: the
plunger, the gate, the flippers, bumpers, slingshots, targets, nudging, tilting and a ball saved.
"""

import argparse
import os
import random
import tempfile
from pathlib import Path

from card_table import DARK, LIGHT

from alloengine.alone import alone
from alloengine.pinball import pinball_spec
from arcadekit.collide import Post, Wall
from arcadekit.combos import Chain, Different, InOrder, Same
from arcadekit.core import Control
from arcadekit.deeds import Deed
from arcadekit.goals import Amount, Ask, Count, Each, drawn
from arcadekit.vector import Vec
from ballkit.holes import Hole
from ballkit.lights import Lit
from ballkit.pinball import PinballGame
from ballkit.plunger import Plunger
from ballkit.tablelook import TableLook, centred, usual
from ballkit.tables import Bank, Bumper, Gate, Pair, Sling, Table, curve
from hudkit.showing import Words

SOFT = 0.6  # how bouncy the walls are
LANE = 18.5  # the plunger lane's inner wall
MIDDLE = LANE / 2
PAIR = Pair(Vec(MIDDLE, 30.5), spread=4.2, length=3.2)
SLING = Sling(Vec(2, 21.5), Vec(2, 25), Vec(4, 26.6), bounce=SOFT)
TABLE = Table(
    width=20,
    height=36,
    walls=(
        Wall(Vec(0, 26), Vec(0, 5), bounce=SOFT),
        *curve(Vec(5, 5), 5, 180, 270, bounce=SOFT),
        Wall(Vec(5, 0), Vec(15, 0), bounce=SOFT),
        *curve(Vec(15, 5), 5, 270, 360, bounce=SOFT),
        Wall(Vec(20, 5), Vec(20, 36), bounce=SOFT),
        Wall(Vec(LANE, 9), Vec(LANE, 36), bounce=SOFT),
        Wall(Vec(0, 26), PAIR.pivot(1), bounce=SOFT),
        Wall(Vec(LANE, 26), PAIR.pivot(-1), bounce=SOFT),
    ),
    plunger=Plunger(LANE, 20, 34.5),
    pairs=(PAIR,),
    bumpers=(Bumper(Vec(MIDDLE, 9), 1.2), Bumper(Vec(5.4, 11.5), 1.0), Bumper(Vec(13.1, 11.5), 1.0),
             Bumper(Vec(MIDDLE, 14), 1.0)),
    slings=(SLING, SLING.mirrored(MIDDLE)),
    banks=(Bank.column(0, (13, 15, 17), 0.6, 1.4, bounce=SOFT),
           Bank.column(LANE - 0.6, (13, 15, 17), 0.6, 1.4, bounce=SOFT)),
    gates=(Gate(Vec(LANE, 9), Vec(20, 7.8), bounce=SOFT),),
)  # fmt: skip
HOLE = Hole(Vec(MIDDLE, 4.5), 1.0)
LID = Post(HOLE.centre, HOLE.radius, "lid")
NOTE = 17.8  # how far down the news shows


def often(need):
    """Return how many times, said only past the first."""
    return f", {need} times" if need > 1 else ""


ASKS = (
    Ask(lambda need, _random: Count(need, f"Hit {need} bumpers", "bumper"),
        Amount(6, more=2, most=20)),
    Ask(lambda need, _random: Count(need, f"Light a whole bank{often(need)}", "bank"),
        Amount(1, more=1, every=2, most=4)),
    Ask(lambda need, _random: Each(need, f"Hit every bumper{often(need)}", "bumper", range(4)),
        Amount(1, more=1, every=3), first=2),
)  # fmt: skip
COMBOS = (
    Different("All round", 3000, "bumper", 4),
    Same("Triple", 1500, "bumper", 3),
    InOrder("Sling shot", 1000, ("sling", "bumper"), within=1),
    InOrder("Take aim", 1000, ("target", "bumper")),
)


class Pinball(PinballGame):
    """Rounds, each with a goal that opens the hole to the next."""

    def __init__(self, seed):
        super().__init__(seed, TABLE)
        self.chain = Chain(COMBOS, passing=("sling",))
        self.next_goal()

    def next_goal(self):
        self.goal = drawn(ASKS, seed=self.seed, stage=self.times)
        self.told = False

    def did(self, deed, points):
        self.gain(points)
        if self.tilted_over:
            return
        self.goal.did(deed)
        combo = self.chain.did(deed, self.ticks)
        if combo:
            self.gain(combo.worth)
            self.say(f"{combo.name}!")
        if self.goal.done and not self.told:
            self.told = True
            self.also("The hole is open")

    def bumped(self, index):
        self.did(Deed("bumper", index), 100)

    def slung(self, index):
        self.did(Deed("sling", index), 10)

    def target_hit(self, bank, index, lit):
        self.did(Deed("target", (bank, index)), 50 if lit is Lit.AGAIN else 500)
        if lit is Lit.ALL:
            self.did(Deed("bank", bank), 2000)

    def extras(self):
        return () if self.goal.done else (LID,)

    def holes(self):
        return (HOLE,) if self.goal.done else ()

    def fell(self, hole):
        self.gain(1000)
        self.times += 1
        self.next_goal()
        self.say("Down it goes!")

    def launched(self):
        self.save_for(5)

    def given_back(self):
        self.say("Saved!")


def asked(game):
    """Return what the round asks, and how far it's got."""
    goal = game.goal
    return "Drop into the hole" if goal.done else f"{goal.text}: {goal.got} of {goal.need}"


LOOK = TableLook((
    *usual(TABLE, NOTE),
    Words("round", centred(MIDDLE, 19.4, 1.0), lambda game: f"Round {game.times}", bold=True),
    Words("goal", centred(MIDDLE, 20.7, 0.85), asked, lambda _game, colours: colours.muted),
    Words("saver", centred(MIDDLE, 33.6, 0.8), lambda game: "Ball saved" if game.saving else "",
          lambda _game, colours: colours.green),
))  # fmt: skip


def make(seed, _variant, _keeper):
    """Return a new game."""
    return Pinball(seed)


def flip(game, hand):
    """Flip as the ball comes near, as a player would, launching whenever one waits."""
    if game.serving:
        if not game.held(Control.ACTION):
            game.press(Control.ACTION)
        elif game.pull > 0.6 + 0.4 * hand.random():
            game.release(Control.ACTION)
        return
    at = game.ball.position
    for control, near in ((Control.LEFT, at.x < MIDDLE), (Control.RIGHT, at.x >= MIDDLE)):
        if near and 28.5 < at.y < 32 and at.x < LANE and hand.random() < 0.6:
            game.press(control)
        else:
            game.release(control)


def reached(moment):
    """Return a game that's got to ``moment``."""
    game, hand = Pinball(3), random.Random(3)
    there = {
        "start": lambda: True,
        "play": lambda: game.shown.endswith("!") and game.lights[0].lit,
        "open": lambda: game.goal.done and game.shown,
        "hole": lambda: game.caught,
        "tilt": lambda: game.tilted_over,
        "over": lambda: game.over,
    }[moment]
    game.start()
    for _ in range(200_000):
        if there():
            break
        if moment == "hole" and game.goal.done and not game.serving:
            game.ball.position, game.ball.velocity = HOLE.centre + Vec(0, 0.9), Vec()
        elif moment == "tilt" and not game.serving and game.score > 500:
            game.nudge()
        elif game.ticks % 6 == 0:
            flip(game, hand)
        game.step()
    return game


def picture(path, moment, colours):
    """Draw ``moment`` of a game."""
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

    from sketchkit.fit import Fit
    from sketchkit.qt.sketch import QtSketch

    app = QGuiApplication([])
    game = reached(moment)
    wide, high = 560, 990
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
    moments = ("start", "play", "open", "hole", "tilt", "over")
    parser.add_argument("--at", choices=moments, default="play")
    parser.add_argument("--light", action="store_true")
    chosen = parser.parse_args()
    if chosen.picture:
        picture(chosen.picture, chosen.at, LIGHT if chosen.light else DARK)
        return 0
    from alloengine.qt import run

    spec = pinball_spec("pinballtable", "Pinball Table", make, LOOK, banner_at=NOTE)
    os.environ["PINBALLTABLE_HOME"] = str(Path(tempfile.gettempdir()) / "alloengine-pinball-table")
    return run(alone(spec, LIGHT, DARK, size=(700, 1000)), [])


if __name__ == "__main__":
    raise SystemExit(main())
