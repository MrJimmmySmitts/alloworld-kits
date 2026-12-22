"""A phone game's clock: the frame loop, and redrawing only what changed.

:class:`GameClock` is the part of the game screen that, while it's up, moves
the game on by the time between frames (about 60 a second, fewer if the phone
can't keep up) on the page's event loop, and redraws it: the play area's
canvases and the figures over it, each only if it changed, so a still frame
sends the phone nothing.

While the clock runs, everything the app made before the game started is
frozen out of Python's garbage collector (:func:`gc.freeze`): a full collection
looks only at what the game makes, so it takes a fraction of a frame instead of
several frames.
"""

from __future__ import annotations

import asyncio
import contextlib
import gc
import time
from typing import TYPE_CHECKING

from arcadeshell.flet.parts.state import GameState
from recordkit.words import clock_text

if TYPE_CHECKING:
    import flet as ft

FRAME = 1 / 60  # seconds between frames, at best


class GameClock(GameState):
    """A game screen's clock and redrawing (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the screen's other parts

        def _finished(self) -> None:
            """Note the finished game (``records``)."""

        def _keep_prizes(self) -> None:
            """Hand the app the prizes earned (``records``)."""

        def record_text(self) -> str:
            """The record to beat (``records``)."""
            raise NotImplementedError

    def start(self) -> None:
        """Set the game's clock going (the screen is up)."""
        if not self._running:
            self._running = True
            gc.collect()  # (so nothing is frozen that could have gone)
            gc.freeze()
            self.host.page.run_task(self._run)

    def stop(self) -> None:
        """Pause and stop the clock (the screen is going, or the app went to the background)."""
        self.play.set_paused(True)
        if self._running:
            gc.unfreeze()  # (the game's done with: what it made can go)
        self._running = False

    async def _run(self) -> None:
        last = due = time.perf_counter()
        while self._running:
            # Each frame is due a frame after the last was due, not after it came: a wake-up
            # that comes late (a phone's timer, a tap handled first) is made up by a shorter
            # sleep, so the loop keeps 60 a second instead of losing that time every frame.
            due += FRAME
            now = time.perf_counter()
            if due < now - FRAME:  # well behind (a slow frame, a pause): start again from now
                due = now
            await asyncio.sleep(max(due - now, 0.0))
            now = time.perf_counter()
            self.frame(now - last)
            last = now

    def frame(self, seconds: float) -> None:
        """Move the game on by ``seconds`` and redraw it; note it once it's over."""
        self.play.tick(seconds)
        self._keep_prizes()
        if self.play.just_over:
            self._finished()
        self.redraw()

    def redraw(self) -> None:
        """Draw the game and its figures as they are now, sending the phone only what changed."""
        self.board.colours = self.host.colours
        changed = self.board.draw(self.play) + self._set_figures()
        for control in changed:
            with contextlib.suppress(RuntimeError):  # not on the page yet (it draws once it is)
                control.update()

    def _set_figures(self) -> list[ft.Control]:
        """Show the score, the record, the time, the frame rate and Pause; return what changed."""
        play, game = self.play, self.play.game
        changed: list[ft.Control] = []
        figures = (
            (self.score, f"{self.spec.shown(game):,}"),
            (self.record, self.record_text()),
            (self.time, clock_text(self.spec.time_of(game))),
            (self.fps, f"{play.fps:.0f} fps" if play.fps else ""),
            (self.status, self.spec.status(game) if self.spec.status is not None else ""),
        )
        for text, value in figures:
            if text.value != value:
                text.value = value
                changed.append(text)
        pause = "Resume" if play.paused else "Pause"
        if self.pause_button.content != pause:
            self.pause_button.content = pause
            changed.append(self.pause_button)
        mapped = "Back to play" if play.mapping else "Map"
        if self.map_button is not None and self.map_button.content != mapped:
            self.map_button.content = mapped
            changed.append(self.map_button)
        if self.tools.show(play.tools()):
            changed.append(self.tools.control)
        if self.offer.show(play.offer()):
            changed.append(self.offer.control)
        return changed
