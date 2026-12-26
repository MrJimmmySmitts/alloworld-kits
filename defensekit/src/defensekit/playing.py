"""A tower defence on the screen, played: a :class:`DefenceGame` (no toolkit).

It's a :class:`~defensekit.defence.Defence` with a screen: a frame (:mod:`defensekit.frame`), the
panel (:mod:`defensekit.panel`) and how it all looks (:mod:`defensekit.look`)::

    FRAME = wide(24, 16, Shows(kinds=len(KINDS)))
    game = DefenceGame(seed, SETUP, FRAME, FRAME.laid(ROAD, width=1.2, keep=2), look=MyLook())

With a kind picked from the panel, a click on the field places a tower there: the mouse shows
where first. On a phone the first tap shows where and how far it reaches, and a second on the same
spot places it, so a thumb never drops one by mistake. With none picked, a click on a tower opens
its card, and anywhere else closes it. Selling asks twice. The second button lets go of it all.

:data:`KEYS`: Enter sends a wave (or turns Auto on or off), Left and Right go through the kinds,
Up and Down buy the picked tower's next tier on its first and second path, T turns its aim, F is
fast, R is the player's power, and X lets go.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from arcadekit.core import Control, steps
from arcadekit.vector import Vec
from defensekit.battle import Field
from defensekit.defence import Defence, Setup
from defensekit.frame import Frame
from defensekit.look import DefenceLook
from defensekit.news import News
from defensekit.panel import Labels, pieces
from defensekit.stats import Stats
from defensekit.towers import Kind, Tower
from hudkit.pieces import Page, Piece
from hudkit.place import Box
from sketchkit.hud import shade, wrap
from sketchkit.sketch import XY, Sketch

SAME_SPOT = 0.9
"""How near a second tap must be to the first, in units, to place a tower there."""
FINGER = 0.2
"""How far outside a tower a click may land and still pick it."""
SELL_WAIT = 3.0
"""Seconds to say yes to a sale before it forgets it asked."""

KEYS: Mapping[str, Control] = {
    "Return": Control.ACTION,  # (once it's over, a new game)
    "Enter": Control.ACTION,
    "X": Control.ALT,
    "Left": Control.LEFT,
    "A": Control.LEFT,
    "Right": Control.RIGHT,
    "D": Control.RIGHT,
    "Up": Control.UP,
    "W": Control.UP,
    "Down": Control.DOWN,
    "S": Control.DOWN,
    "T": Control.DASH,
    "F": Control.BOOST,
    "R": Control.USE,
}

S = TypeVar("S", bound=Stats)
PLAIN = Labels()


class DefenceGame(Defence[S]):
    """One game of a tower defence, with its screen."""

    def __init__(
        self, seed: int, setup: Setup, frame: Frame, field: Field, *,
        look: DefenceLook | None = None, labels: Labels = PLAIN,
    ) -> None:  # fmt: skip
        """Start with an empty field, laid out in ``frame``."""
        super().__init__(seed, setup, field)
        self.frame = frame
        self.width, self.height = frame.screen.width, frame.screen.height
        self.look = look or DefenceLook()
        self.labels = labels
        self.placing: Kind[S] | None = None  # the kind picked, to place
        self.ghost: Vec | None = None  # where it would go: the mouse, or a first tap
        self.picked: Tower[S] | None = None  # the tower picked, for its card
        self.selling = 0  # steps left to say yes to selling it
        self.page: Page[Any] = Page(self.pieces())

    # ----- on the screen -----

    def pieces(self) -> list[Piece[Any]]:
        """Return all that's on the screen, from the field up, for a game to add to."""
        return [*pieces(self), Verdict("verdict", None)]

    def draw(self, sketch: Sketch) -> None:
        """Draw it all."""
        sketch.frame(0, 0, self.width, self.height)
        self.page.draw(sketch, self.frame.screen.box, self)

    def _tick(self) -> None:
        self.selling = max(self.selling - 1, 0)
        super()._tick()

    # ----- placing one -----

    def let_go_of_it(self) -> None:
        """Let go of the kind being placed, and close the card."""
        self.placing = self.ghost = self.picked = None
        self.selling = 0

    def pick_kind(self, kind: Kind[S]) -> None:
        """Pick ``kind``, to place (picked again: let go of it)."""
        if not self.setup.open(kind):
            self.tell(News.LOCKED, kind)
            return
        again = self.placing is kind
        self.let_go_of_it()
        if not again:
            self.placing = kind

    def next_kind(self, by: int) -> None:
        """Pick the kind ``by`` along from the one picked, of those that can be placed."""
        kinds = [kind for kind in self.setup.kinds if self.setup.open(kind)]
        if kinds:
            here = kinds.index(self.placing) if self.placing in kinds else (-1 if by > 0 else 0)
            self.pick_kind(kinds[(here + by) % len(kinds)])

    def place_at(self, spot: Vec) -> Tower[S] | None:
        """Place the kind picked at ``spot``, if it can go there and is paid for; return it."""
        tower = None if self.placing is None else self.place(self.placing, spot)
        if tower is not None:
            self.placing = self.ghost = None
        return tower

    def on_field(self, spot: Vec) -> None:
        """React to a click or a tap on the field."""
        if self.placing is None:
            self.picked = self.battle.tower_at(spot, FINGER)
            self.selling = 0
        elif not self.frame.upright:
            self.place_at(spot)
        elif self.ghost is not None and (spot - self.ghost).length <= SAME_SPOT:
            self.place_at(self.ghost)
        else:
            self.ghost = spot
            why = self.battle.blocked(self.placing, spot)
            self.tell(*((News.AGAIN, self.placing) if why is None else (News.BLOCKED, why)))

    # ----- the one picked -----

    def buy(self, path: int) -> None:
        """Buy the picked tower's next tier on ``path``."""
        if self.picked is not None and path < len(self.picked.levels):
            self.upgrade(self.picked, path)

    def turn_aim(self) -> None:
        """Turn the picked tower's aim to the next."""
        if self.picked is not None:
            self.picked.turn()

    def sell_picked(self) -> None:
        """Sell the picked tower: the first time asks, the second (soon after) sells."""
        if self.picked is None:
            return
        if self.selling:
            self.sell(self.picked)
            self.let_go_of_it()
        else:
            self.selling = steps(SELL_WAIT)
            self.tell(News.SURE, self.picked.worth)

    # ----- what the player does -----

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """React to a click or a tap; ``alt`` lets go of what's picked."""
        if alt:
            self.let_go_of_it()
        else:
            self.page.press(XY(x, y), self.frame.screen.box, self)

    def aimed(self, x: float, y: float) -> None:
        """Show where the kind picked would go, under the mouse (never on a phone)."""
        if self.placing is not None and not self.frame.upright:
            self.ghost = Vec(x, y) if self.frame.field.holds(XY(x, y)) else None

    def pressed(self, control: Control) -> None:
        """React to a key (:data:`KEYS`)."""
        if control is Control.ACTION:
            self.send_or_auto()
        elif control is Control.ALT:
            self.let_go_of_it()
        elif control is Control.BOOST:
            self.fast = not self.fast
        elif control is Control.USE:
            self.use_power()
        elif control is Control.DASH:
            self.turn_aim()
        elif control in (Control.LEFT, Control.RIGHT):
            self.next_kind(1 if control is Control.RIGHT else -1)
        elif control in (Control.UP, Control.DOWN):
            self.buy(int(control is Control.DOWN))


class Verdict(Piece[DefenceGame[Any]]):
    """How it ended, over the field."""

    def shown(self, game: DefenceGame[Any]) -> bool:
        """Return whether it's over."""
        return game.over

    def takes(self, game: DefenceGame[Any]) -> bool:
        """Return that a press goes through it."""
        del game
        return False

    def draw(self, sketch: Sketch, box: Box, game: DefenceGame[Any]) -> None:
        """Shade the field, and write the last thing said, the waves held and the score on it."""
        del box
        colours, field = sketch.colours, game.frame.field
        shade(sketch, *field.sides)
        x, y = field.centre
        size = 0.9 if game.frame.upright else 0.8
        lines = wrap(game.note, int(field.width * 0.8 / (size * 0.55)))
        top = y - size * (1.4 * len(lines))
        for n, line in enumerate(lines):
            sketch.text(x, top + n * size * 1.4, line, points=sketch.points(size), bold=True,
                        colour=colours.text)  # fmt: skip
        said = f"Held {game.waves_held} of {game.setup.last} waves  ·  {game.score:,} points"
        points = sketch.points(size * 0.7)
        sketch.text(x, y + size * 0.6, said, points=points, colour=colours.muted)
