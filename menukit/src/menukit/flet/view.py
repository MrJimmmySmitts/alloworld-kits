"""A :class:`~menukit.flow.Flow` on a Flet canvas: drawn, ticked, and handed taps and keys.

:class:`FlowView` is the phone's counterpart of :class:`menukit.qt.view.FlowView`. It
paints the screen on top through sketchkit's
:class:`~sketchkit.flet.canvas.CanvasSketch`, its stage fitted to the canvas (and turned with
it, if the flow turns), over the screen's backdrop from edge to edge; only what changed since
the last frame is sent
(:class:`~sketchkit.flet.shapes.ShapeCache`). Its clock runs on the page's event loop,
about 60 times a second, by the real time gone. Taps go to the flow by where they are on
the stage, and so does the pointer as it hovers (a mouse, on a computer); keys from a
keyboard go by their names (:func:`key_name`). Once a screen quits, ``finished`` hears
the status.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from typing import Any, Protocol

import flet as ft
import flet.canvas as cv

from menukit.flow import Flow
from sketchkit.fit import Fit
from sketchkit.flet.canvas import CanvasSketch
from sketchkit.flet.marks import RECT, Mark, px
from sketchkit.flet.shapes import ShapeCache
from sketchkit.palette import Palette
from sketchkit.sketch import Point

FRAME = 1 / 60
"""The time between frames, at best (seconds)."""
LONGEST_TICK = 0.25
"""The most time one tick may count, in seconds (after a stall, the flow doesn't leap)."""
NAMES = {
    "Arrow Up": "Up",
    "Arrow Down": "Down",
    "Arrow Left": "Left",
    "Arrow Right": "Right",
    " ": "Space",
    "Numpad Enter": "Enter",
}
KNOWN = frozenset({"Up", "Down", "Left", "Right", "Enter", "Space", "Escape", "Tab", "Backspace"})


class Runner(Protocol):
    """What the view needs of Flet's page: a way to run its clock."""

    def run_task(self, handler: Callable[[], Any]) -> Any:
        """Run ``handler`` (a coroutine function) on the page's event loop."""


def key_name(key: str) -> str:
    """Return the name of Flet's ``key`` as menukit's screens know it (``""``: one they don't)."""
    name = NAMES.get(key, key)
    if name in KNOWN or (len(name) == 1 and name.isalpha()):
        return name.upper() if len(name) == 1 else name
    return ""


class FlowView:
    """Shows ``flow`` in ``colours``; ``finished`` hears the status once a screen quits.

    :attr:`control` goes on the page; :meth:`start` sets the clock going.
    """

    def __init__(
        self,
        flow: Flow,
        colours: Palette,
        finished: Callable[[int], None] = lambda _status: None,
    ) -> None:
        """Make the view (its clock starts with :meth:`start`)."""
        self.flow = flow
        self.colours = colours
        self.finished = finished
        self.width = self.height = 0.0
        self.done = False
        self._running = False
        self._cache = ShapeCache()
        self.canvas = cv.Canvas([], expand=True, on_resize=self._resized)
        self.control = ft.GestureDetector(
            content=self.canvas,
            on_tap_down=self._tapped,
            on_hover=self._hovered,
            expand=True,
        )

    def fit(self) -> Fit:
        """Return how the stage fits the canvas."""
        stage = self.flow.stage
        return Fit.of(stage.width, stage.height, self.width, self.height, 0)

    def start(self, page: Runner) -> None:
        """Set the clock going on ``page``'s event loop."""
        if not self._running and not self.done:
            self._running = True
            page.run_task(self._run)

    def stop(self) -> None:
        """Stop the clock."""
        self._running = False

    async def _run(self) -> None:
        last = time.perf_counter()
        while self._running:
            await asyncio.sleep(FRAME)
            now = time.perf_counter()
            self.step(now - last)
            last = now

    def step(self, seconds: float) -> None:
        """Let ``seconds`` go by on the flow (at most :data:`LONGEST_TICK`), and show it."""
        self.flow.tick(min(max(seconds, 0.0), LONGEST_TICK))
        self._after()

    def key(self, key: str) -> None:
        """Hand Flet's ``key`` to the flow by its name (one it doesn't know does nothing)."""
        name = key_name(key)
        if name:
            self.flow.key(name)
            self._after()

    def marks(self) -> list[Mark]:
        """Return the frame as marks: the backdrop edge to edge, then the screen on top."""
        backdrop = self.flow.screen.backdrop or self.colours.bg
        sketch = CanvasSketch(self.fit(), self.colours)
        sketch.marks.append((RECT, 0.0, 0.0, px(self.width), px(self.height), 0.0, backdrop, None))
        self.flow.draw(sketch)
        return sketch.marks

    def redraw(self) -> None:
        """Draw the frame, sending only what changed."""
        if self.width <= 0 or self.height <= 0:
            return
        shapes = self._cache.shapes(self.marks())
        if shapes is None:
            return
        self.canvas.shapes = shapes
        with contextlib.suppress(RuntimeError):  # (not on a page yet)
            self.canvas.update()

    def _after(self) -> None:
        """Stop and say so once the flow has finished, or show what changed."""
        if not self.flow.finished:
            self.redraw()
            return
        if self.done:  # (heard once)
            return
        self.done = True
        self.stop()
        self.finished(self.flow.status or 0)

    def _at(self, x: float, y: float) -> Point:
        return self.fit().to_game(x, y)

    def _resized(self, event: cv.CanvasResizeEvent) -> None:
        self.width, self.height = float(event.width), float(event.height)
        self.flow.fit_to(self.width, self.height)
        self.redraw()

    def _tapped(self, event: ft.TapEvent[Any]) -> None:
        position = event.local_position
        if position is not None:
            self.flow.press(self._at(position.x, position.y))
            self._after()

    def _hovered(self, event: ft.HoverEvent[Any]) -> None:
        position = event.local_position
        if position is not None:
            self.flow.point(self._at(position.x, position.y))
            self.redraw()
