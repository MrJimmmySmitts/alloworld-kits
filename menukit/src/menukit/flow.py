"""A game's screens, one over another: the :class:`Flow` a back end shows (no toolkit)."""

from __future__ import annotations

from menukit.screen import Back, Move, Push, Quit, Screen, Stage, Swap
from sketchkit.sketch import Point, Sketch


class Flow:
    """Screens in a stack from ``first``: the top one is shown, and answers the player.

    Once a screen quits, :attr:`status` holds the status to close with, and the flow
    answers nothing more.
    """

    def __init__(self, first: Screen, stage: Stage | None = None) -> None:
        """Start on ``first``, on ``stage`` (a 1600 by 900 one if not given)."""
        self.stage = stage or Stage()
        self.stack: list[Screen] = [first]
        self.status: int | None = None

    @property
    def screen(self) -> Screen:
        """Return the screen on top."""
        return self.stack[-1]

    @property
    def finished(self) -> bool:
        """Return whether a screen has quit."""
        return self.status is not None

    def apply(self, move: Move | None) -> None:
        """Make ``move`` (``None``: stay as it is)."""
        if move is None or self.finished:
            return
        if isinstance(move, Push):
            self.stack.append(move.screen)
        elif isinstance(move, Swap):
            self.stack[-1] = move.screen
        elif isinstance(move, Back):
            if len(self.stack) == 1:
                self.status = 0
            else:
                self.stack.pop()
        elif isinstance(move, Quit):
            self.status = move.status

    def draw(self, sketch: Sketch) -> None:
        """Draw the screen on top."""
        self.screen.draw(sketch, self.stage)

    def tick(self, seconds: float) -> None:
        """Tell the screen on top that ``seconds`` have gone by."""
        if not self.finished:
            self.apply(self.screen.tick(seconds))

    def key(self, name: str) -> None:
        """Hand the key called ``name`` to the screen on top."""
        if not self.finished:
            self.apply(self.screen.key(name))

    def point(self, at: Point) -> None:
        """Tell the screen on top where the pointer is."""
        if not self.finished:
            self.screen.point(at, self.stage)

    def press(self, at: Point) -> None:
        """Hand a click or tap at ``at`` to the screen on top."""
        if not self.finished:
            self.apply(self.screen.press(at, self.stage))
