"""A whole game of pinball, on a table described (no toolkit).

A :class:`PinballGame` plays on a :class:`~ballkit.tables.Table`. Left and right flip, holding the
main button pulls the plunger and letting go launches, and up nudges the table, until it tilts:
then the flippers die and nothing scores till that ball's lost. Bumpers and slingshots kick,
targets light, and gates and holes work by themselves. A game says what each is worth, and may
say more, each a method that does nothing here::

    class Pinball(PinballGame):
        def __init__(self, seed):
            super().__init__(seed, TABLE)

        def bumped(self, index):
            self.gain(100)

        def target_hit(self, bank, index, lit):
            self.gain(5000 if lit is Lit.ALL else 500)
"""

from __future__ import annotations

from collections.abc import Sequence

from arcadekit.collide import Hit, Solid
from arcadekit.core import STEP, Control, steps
from arcadekit.flipper import Flipper
from arcadekit.notices import Notice
from arcadekit.vector import Vec
from ballkit.angles import sent_off
from ballkit.holes import Hole
from ballkit.lights import Lights, Lit
from ballkit.nudging import Nudged
from ballkit.playing import BallGame
from ballkit.tables import Table

BUMPER_LIT = 0.12
"""Seconds a bumper stays lit after a hit."""


class PinballGame(BallGame):
    """One game on ``table``."""

    once_a_step = True

    def __init__(self, seed: int, table: Table, *, balls: int = 3) -> None:
        """Start with the first of ``balls`` on the plunger."""
        super().__init__(seed, radius=table.ball, balls=balls)
        self.width, self.height = table.width, table.height
        self.nudged = Nudged(table.nudge)
        self.flippers: tuple[Flipper, ...] = ()
        self._bumped: dict[int, int] = {}  # each bumper, and the tick it was last hit
        self._lay(table)
        self.notice = Notice()  # what it last said
        self.pull = 0.0  # how far the plunger is drawn back, 0 to 1
        self.times = 1  # what every score is multiplied by
        self.caught: Hole | None = None  # the hole the ball is in
        self._out_at = 0  # the tick it's thrown out
        self._saved_until = 0  # the tick a lost ball is given back until
        self.rest()

    def _lay(self, table: Table, before: Table | None = None) -> None:
        self.table = table
        self.flight = table.flight
        self.nudged.nudge = table.nudge
        self.lights = tuple(Lights(len(bank.targets)) for bank in table.banks)
        if before is None or before.pairs != table.pairs:
            self.flippers = tuple(bar for pair in table.pairs for bar in pair.flippers())
        if before is None or before.bumpers != table.bumpers:
            self._bumped.clear()

    # ----- what a game says -----

    def bumped(self, index: int) -> None:
        """Hear of the ball kicked off bumper ``index``."""

    def slung(self, index: int) -> None:
        """Hear of slingshot ``index`` firing."""

    def target_hit(self, bank: int, index: int, lit: Lit) -> None:
        """Hear of a target of ``bank`` hit, and what came of it."""

    def touched(self, hit: Hit) -> None:
        """Hear of anything else hit: a wall, or one of :meth:`extras`."""

    def extras(self) -> Sequence[Solid]:
        """Return what else is solid just now: a door that's shut, say."""
        return ()

    def holes(self) -> Sequence[Hole]:
        """Return the holes open just now."""
        return ()

    def fell(self, hole: Hole) -> None:
        """Hear of the ball caught by ``hole``."""

    def launched(self) -> None:
        """Hear of a ball launched."""

    def drained(self) -> None:
        """Hear of a ball lost for good, before the next waits."""

    def given_back(self) -> None:
        """Hear of a lost ball given back."""

    # ----- what a game does -----

    def gain(self, points: int) -> None:
        """Score ``points``, times :attr:`times` (nothing on a tilted table)."""
        if not self.tilted_over:
            self.score += points * self.times

    def say(self, words: str) -> None:
        """Show ``words`` on the table for a moment."""
        self.notice.say(words, self.ticks)

    def also(self, words: str) -> None:
        """Show ``words`` too, after anything said at this very moment."""
        self.notice.also(words, self.ticks)

    def go_to(self, table: Table, out: Hole) -> None:
        """Play on at ``table``, as big as this one, the ball kept in its hole ``out`` first.

        Its targets start unlit. Everything else carries on: flippers and bumpers both tables have
        are as they were, a key still held holds its flipper up, and a tilted game stays tilted.

        Raises:
            ValueError: if ``table`` or its ball is another size.
        """
        if (table.width, table.height, table.ball) != (self.width, self.height, self.ball.radius):
            raise ValueError("a game's tables are all one size, and so is its ball")
        self._lay(table, self.table)
        for control in (Control.LEFT, Control.RIGHT):
            self._flip(control, held=self.held(control) and not self.tilted_over)
        self._keep(out)

    def save_for(self, seconds: float) -> None:
        """Give the ball back if it's lost within ``seconds``, once (0: no more)."""
        self._saved_until = self.ticks + steps(seconds)

    # ----- what the screen reads -----

    @property
    def tilted_over(self) -> bool:
        """Return whether the table's tilted: no flippers, and nothing scores."""
        return self.nudged.tilted

    @property
    def shown(self) -> str:
        """Return what the game said a moment ago (``""``: nothing to show now)."""
        return self.notice.showing(self.ticks)

    @property
    def saving(self) -> bool:
        """Return whether a ball lost now would be given back (unless the table's tilted)."""
        return self.ticks < self._saved_until

    def bumper_lit(self, index: int) -> bool:
        """Return whether bumper ``index`` was hit a moment ago."""
        hit = self._bumped.get(index)
        return hit is not None and (self.ticks - hit) * STEP < BUMPER_LIT

    # ----- the controls -----

    def pressed(self, control: Control) -> None:
        """Flip, or nudge; the plunger is pulled for as long as it's held."""
        self.start()
        if control is Control.UP:
            self.nudge()
        elif not self.tilted_over:
            self._flip(control, held=True)

    def released(self, control: Control) -> None:
        """Let the flippers fall, or let the plunger go."""
        if control is Control.ACTION:
            self.launch()
        else:
            self._flip(control, held=False)

    def launch(self) -> None:
        """Let the plunger go, if a ball waits on it and it's been pulled at all."""
        if not self.serving or self.pull <= 0:
            return
        velocity = self.table.plunger.launch(self.pull)
        self.pull = 0.0
        self.ball.position = self.resting()
        if self.serve(velocity):
            self.launched()

    def nudge(self) -> None:
        """Jolt the ball in play, which may tilt the table."""
        if self.serving or self.tilted_over or self.over:
            return
        self.nudged.jolt(self.ball, self.random)
        if self.tilted_over:
            for bar in self.flippers:
                bar.held = False

    def _flip(self, control: Control, *, held: bool) -> None:
        side = {Control.LEFT: 1, Control.RIGHT: -1}.get(control)
        for bar in self.flippers:
            if bar.side == side:
                bar.held = held

    # ----- a step of the ball -----

    def resting(self) -> Vec:
        """Return where the ball waits on the plunger, however far it's pulled."""
        return self.table.plunger.resting(self.ball.radius, self.pull)

    def solids(self) -> Sequence[Solid]:
        """Return the table, the game's own, and any gate shut to the ball."""
        shut = (gate.wall for gate in self.table.gates if gate.shut(self.ball))
        return (*self.table.solids, *self.extras(), *shut)

    def before(self) -> None:
        """Forget the nudges, bit by bit."""
        self.nudged.cool()

    def waiting(self) -> None:
        """Pull the plunger back while it's held."""
        if self.held(Control.ACTION):
            self.pull = self.table.plunger.drawn(self.pull)

    def held_still(self) -> bool:
        """Keep the ball in the hole that caught it, then throw it out."""
        if self.caught is None:
            return False
        if self.ticks < self._out_at:
            return True
        self.caught.throw(self.ball, self.random)
        self.caught = None
        return False

    def struck(self, hit: Hit) -> None:
        """Do what the part struck does, and tell the game."""
        tag, table = hit.solid.tag, self.table
        if tag in table.bumper_tags:
            index = table.bumper_tags[tag]
            self._kick(hit, table.bumpers[index].kick)
            self._bumped[index] = self.ticks
            self.bumped(index)
        elif tag in table.sling_tags:
            index = table.sling_tags[tag]
            sling = table.slings[index]
            if self.ball.velocity.dot(hit.normal) > sling.fires * STEP:
                self._kick(hit, sling.kick)
                self.slung(index)
        elif tag in table.target_tags:
            bank, index = table.target_tags[tag]
            self.target_hit(bank, index, self.lights[bank].hit(index))
        else:
            self.touched(hit)

    def _kick(self, hit: Hit, speed: float) -> None:
        if not self.tilted_over:
            self.ball.velocity = sent_off(self.ball.velocity, hit.normal, speed)

    def flown(self) -> None:
        """Drop the ball into an open hole it's over."""
        for hole in self.holes():
            if hole.catches(self.ball):
                self._keep(hole)
                self.fell(hole)
                return

    def _keep(self, hole: Hole) -> None:
        self.ball.position, self.ball.velocity = hole.centre, Vec()
        self.caught = hole
        self._out_at = self.ticks + steps(hole.seconds)

    def settled(self) -> bool:
        """Return whether the ball has rolled back to the plunger."""
        return self.table.plunger.holds(self.ball)

    def saved(self) -> bool:
        """Give the ball back while it's saved, unless the table's tilted."""
        if self.saving and not self.tilted_over:
            self._saved_until = 0
            self.given_back()
            return True
        self.drained()
        return False

    def lost_ball(self) -> None:
        """Lose the ball, and put the table level again."""
        super().lost_ball()
        self.nudged.settle()
