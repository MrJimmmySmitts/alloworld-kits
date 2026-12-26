"""A tabletop that knows how to play: :class:`Guided` (no toolkit).

It's a :class:`~cardkit.tabletop.Tabletop` with :class:`~cardkit.advice.Advice`: a tapped card goes
where it's best, a hint can be asked for, it knows when the game's stuck, and once the rest is only
tidying up, :meth:`Guided.finish` does it.
"""

from __future__ import annotations

from collections.abc import Callable

from arcadekit.core import steps
from arcadekit.vector import Vec
from cardkit.advice import Advice, ending, stuck
from cardkit.laid import Glow, Light
from cardkit.layout import Layout
from cardkit.solitaire import TURN, Move, Round, TurnStock
from cardkit.table import Spot
from cardkit.tabletop import HINT, Tabletop

FINISH_EVERY = steps(0.05)  # between cards going home by themselves


class Guided(Tabletop):
    """A round, laid out, with advice on it."""

    def __init__(self, play: Round, layout: Layout, advice: Advice | None = None) -> None:
        """Lay ``play`` out, with ``advice`` (the usual, unless it's given)."""
        super().__init__(play, layout)
        self.advice = advice or Advice()
        self.ending = ending(play.solitaire, play.now)
        self.stuck = stuck(play.solitaire, play.now)
        self.finishing = False
        self._steps = 0

    def _made(self, make: Callable[[], bool]) -> bool:
        if not super()._made(make):
            return False
        if not self.finishing:
            self.ending = ending(self.play.solitaire, self.table)
            self.stuck = stuck(self.play.solitaire, self.table)
        return True

    # ----- the player -----

    def tap(self, at: Vec, *, home: bool = False) -> bool:
        """Turn the stock, or send the card ``at`` a point, and those on it, where they go best.

        ``home``: only home. Cards with nowhere to go are lit in red. Return whether anything
        moved.
        """
        found = None if self.finishing else self.under(at)
        if found is None:
            return False
        stock = self.play.solitaire.stock
        if stock is not None and found.spot == stock.source:
            return self.do(TURN)
        if not found.size or self.just_sent(found.spot):
            return False
        return self._send(found.spot, found.size, home=home)

    def _send(self, spot: Spot, size: int, *, home: bool) -> bool:
        game = self.play.solitaire
        if game.by_name[spot.kind].home:
            return False
        move = self.advice.best_place(game, self.table, spot, size)
        if move is None or (home and not game.by_name[move.to.kind].home):
            self.refuse(spot, size)
            return False
        self.do(move)
        self.sent(spot)
        return True

    def turn(self) -> bool:
        """Turn the stock; return whether there was anything to turn."""
        return not self.finishing and self.do(TURN)

    def undo(self) -> bool:
        """Take the last move back, unless it's finishing; return whether there was one."""
        return not self.finishing and super().undo()

    def restart(self) -> bool:
        """Put the cards back as they were dealt, unless it's finishing."""
        return not self.finishing and super().restart()

    def pick_up(self, at: Vec) -> bool:
        """Pick up the cards ``at`` a point, if they lift and it isn't finishing."""
        return not self.finishing and super().pick_up(at)

    # ----- help -----

    def ask(self) -> Move | TurnStock | None:
        """Light a move worth making, and return it (``None``: there's none, or it's finishing)."""
        if self.finishing:
            return None
        found = self.advice.hint(self.play.solitaire, self.table)
        if found is None:
            self.light(Glow(HINT, Light.HINT))
        else:
            self.hint(found)
        return found

    @property
    def no_hint(self) -> bool:
        """Return whether a hint's just been asked for, and there was none."""
        glow = self.effects.get(Light.HINT)
        return isinstance(glow, Glow) and not glow.cards and not glow.spots

    def finish(self) -> bool:
        """Take every card home, one after another, if that's all that's left to do."""
        if not self.ending or self.finishing:
            return False
        self.finishing = True
        self.let_go()
        self.dim(Light.HINT)
        self.changes += 1
        return True

    def step(self) -> None:
        """Let the glides land and the lights fade, and take the next card home."""
        super().step()
        self._steps += 1
        if self.finishing and self.ending and self._steps % FINISH_EVERY == 0:
            self.do(self.ending.pop(0))
