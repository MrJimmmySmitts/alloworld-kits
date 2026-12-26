"""A tower defence made of nothing but the engine's parts, to play with: ``task table:defence``.

``--phone`` for the upright one, ``--picture FILE --at MOMENT`` draws a moment of it instead
(``start``, ``placing``, ``card``, ``fight`` or ``over``). It isn't a game to keep: plain shapes,
five towers and ten waves, to try placing, upgrading, selling and sending on.
"""

import argparse
import os
import tempfile
from pathlib import Path

from card_table import DARK, LIGHT

from alloengine.alone import alone
from alloengine.defence import defence_spec
from arcadekit.actions import Shoot
from arcadekit.vector import Vec
from defensekit.attacks import Bolt, Lay, Pulse, Sweep
from defensekit.defence import Setup
from defensekit.foes import Ladder, Rank
from defensekit.frame import Shows, upright, wide
from defensekit.playing import DefenceGame
from defensekit.stats import BoltStats, EarnStats, ShotStats, Stats, TrapStats, adds, sets, times
from defensekit.tiers import Paths, Tier
from defensekit.towers import Kind
from defensekit.track import Track
from defensekit.waves import Group, Wave

LADDER = Ladder(
    [
        Rank("runt", 1.8),
        Rank("grunt", 2.2, becomes=("runt",)),
        Rank("runner", 3.8, becomes=("grunt",)),
        Rank("sneak", 2.4, becomes=("grunt",), hidden=True),
        Rank("shell", 1.6, toughness=3, becomes=("grunt", "grunt"), shrugs=frozenset({"arrow"})),
        Rank("brute", 1.1, toughness=60, becomes=("shell", "shell", "shell")),
    ]
)
ARCHER = Kind(
    "archer", "Archer", 200, ShotStats(reach=3.8, wait=0.7, harm="arrow"),
    words="Shoots at one foe. Arrows bounce off a shell.",
    does=Shoot(key="arrow", name="Arrow"),
    paths=Paths(((Tier("Quick", 160, "", (times(wait=0.7),)),
                  Tier("Two bows", 340, "", (sets(shots=2, spread=10),)),
                  Tier("Volley", 900, "", (sets(shots=4, spread=8), adds(pierce=1)))),
                 (Tier("Keen eyes", 180, "", (sets(keen=True), adds(reach=0.6))),
                  Tier("Piercing", 300, "", (adds(pierce=2),)),
                  Tier("Heavy bolts", 800, "", (sets(harm=""), adds(damage=3)))))),
)  # fmt: skip
CHILLER = Kind(
    "chiller", "Chiller", 280, Stats(reach=2.4, wait=1.3, damage=0, slow=0.55, slow_for=1.5),
    words="Slows every foe near it, all at once.",
    does=Pulse(key="chill", name="Chill"), aims=False,
    paths=Paths(((Tier("Wider", 180, "", (adds(reach=0.6),)),
                  Tier("Deeper", 320, "", (sets(slow=0.4),)),
                  Tier("Freeze", 850, "", (sets(stun_for=0.5),))),
                 (Tier("Bite", 260, "", (adds(damage=1),)),
                  Tier("Often", 340, "", (times(wait=0.7),)),
                  Tier("Hail", 900, "", (adds(damage=2),))))),
)  # fmt: skip
SPIKES = Kind(
    "spikes", "Spikes", 240, TrapStats(reach=2.4, wait=2.6, foes=4, most=8, lasts=30.0),
    words="Leaves spikes on the road in reach. Each hurts a few foes.",
    does=Lay(key="spikes", name="Spikes"), aims=False,
    paths=Paths(((Tier("Sharper", 200, "", (adds(foes=3),)),
                  Tier("Barbed", 380, "", (adds(damage=1),)),
                  Tier("Mines", 900, "", (adds(damage=3),))),
                 (Tier("Busy", 180, "", (times(wait=0.75),)),
                  Tier("Pile up", 260, "", (adds(most=6),)),
                  Tier("Factory", 800, "", (times(wait=0.5),))))),
)  # fmt: skip
ZAPPER = Kind(
    "zapper", "Zapper", 400, BoltStats(reach=3.2, wait=1.2, keen=True, leaps=3, leap=1.8),
    words="A bolt that leaps from foe to foe, and finds the hidden ones.",
    does=Bolt(key="bolt", name="Bolt"),
    paths=Paths(((Tier("Longer", 260, "", (adds(leaps=2),)),
                  Tier("Forked", 480, "", (adds(leaps=3, leap=0.5),)),
                  Tier("Storm", 1100, "", (adds(damage=2),))),
                 (Tier("Charged", 240, "", (times(wait=0.75),)),
                  Tier("Stunning", 420, "", (sets(stun_for=0.25),)),
                  Tier("Surge", 1000, "", (times(wait=0.5),))))),
)  # fmt: skip
MINT = Kind(
    "mint", "Mint", 500, EarnStats(reach=1.0, gold=60), level=5,
    words="Brings in coin after every wave you hold.", aims=False,
    paths=Paths(((Tier("Busier", 300, "", (adds(gold=40),)),
                  Tier("Bank", 600, "", (sets(interest=0.05),))),
                 (Tier("Infirmary", 350, "", (adds(mends=2),)),))),
)  # fmt: skip
KINDS = (ARCHER, CHILLER, SPIKES, ZAPPER, MINT)
WAVES = (
    Wave.of(Group("runt", 12, 0.8)),
    Wave.of(Group("runt", 14, 0.5), Group("grunt", 6, 1.0, 3.0)),
    Wave.of(Group("grunt", 18, 0.6)),
    Wave.of(Group("runner", 10, 0.7), Group("grunt", 10, 0.6, 4.0)),
    Wave.of(Group("sneak", 8, 0.9), Group("runt", 24, 0.3)),
    Wave.of(Group("shell", 6, 1.4), Group("runner", 12, 0.5, 5.0)),
    Wave.of(Group("grunt", 40, 0.25), Group("sneak", 10, 0.8, 3.0)),
    Wave.of(Group("shell", 14, 0.8), Group("runner", 20, 0.4, 4.0)),
    Wave.of(Group("sneak", 20, 0.5), Group("shell", 12, 0.9, 2.0)),
    Wave.of(Group("brute", 2, 6.0), Group("runner", 30, 0.4, 3.0)),
)
ROADS = {
    "loop": ("The Loop", [(0, 2), (22, 2), (22, 14), (2, 14), (2, 6), (17, 6), (17, 10), (8, 10)]),
    "short": ("The Short Way", [(0, 8), (7, 8), (7, 2.5), (15, 2.5), (15, 13), (21, 13)]),
}
SETUP = Setup(
    LADDER, WAVES, KINDS, level=4, coin=750, lives=50,
    power=Sweep(key="shout", name="Shout", damage=1, stun_for=1.5), recharge=30.0,
)  # fmt: skip
SHOWS = Shows(kinds=len(KINDS))
FRAMES = {False: wide(24, 16, SHOWS), True: upright(24, 16, SHOWS)}


def make(seed, road, phone=False):
    """Return a new game on ``road``, upright for a phone."""
    frame = FRAMES[phone]
    track = Track.of(ROADS.get(road, ROADS["loop"])[1])
    return DefenceGame(seed, SETUP, frame, frame.laid(track, width=1.2, keep=2.0))


def reached(moment, phone):
    """Return a game that's got to ``moment``."""
    game = make(1, "loop", phone)
    game.start()

    def spot(x, y):
        return Vec(y + 0.5, x + 0.5) if phone else Vec(x + 0.5, y + 0.5)

    if moment == "start":
        return game
    game.coin = 5000
    for kind, x, y in ((ARCHER, 12, 4), (CHILLER, 19.5, 8), (SPIKES, 8, 4), (ZAPPER, 14, 8)):
        tower = game.place(kind, spot(x, y))
        game.upgrade(tower, 0)
    game.coin = 640
    if moment in ("card", "fight"):
        game.wave = 5
        game.send()
        for _ in range(1500):
            game.step()
    if moment == "card":
        game.picked = game.battle.towers[0]
        game.sell_picked()
    if moment == "placing":
        game.pick_kind(ARCHER)
        game.ghost = spot(5, 11.8)
    if moment == "over":
        for tower in list(game.battle.towers):
            game.sell(tower)
        game.wave = 7
        game.send()
        while not game.over:
            game.step()
    return game


def picture(path, moment, phone):
    """Draw ``moment`` of a game."""
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

    from sketchkit.fit import Fit
    from sketchkit.qt.sketch import QtSketch

    app = QGuiApplication([])
    game = reached(moment, phone)
    wide, high = (480, 920) if phone else (1240, 680)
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
    parser.add_argument("--phone", action="store_true", help="the upright one")
    parser.add_argument("--picture", metavar="FILE")
    parser.add_argument(
        "--at", choices=("start", "placing", "card", "fight", "over"), default="card"
    )
    chosen = parser.parse_args()
    if chosen.picture:
        picture(chosen.picture, chosen.at, chosen.phone)
        return 0
    from alloengine.qt import run

    spec = defence_spec(
        "defencetable",
        "Defence Table",
        lambda seed, road, _keeper: make(seed, road, chosen.phone),
        FRAMES[chosen.phone],
        variants=tuple((key, name) for key, (name, _) in ROADS.items()),
    )
    os.environ["DEFENCETABLE_HOME"] = str(Path(tempfile.gettempdir()) / "alloengine-defence-table")
    size = (560, 1000) if chosen.phone else (1240, 800)
    return run(alone(spec, LIGHT, DARK, size=size), [])


if __name__ == "__main__":
    raise SystemExit(main())
