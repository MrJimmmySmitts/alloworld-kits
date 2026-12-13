"""The phone's play area: a game drawn on Flet canvases, sending only what changed.

The game is drawn on one canvas; the map of a zoomed game and its note on a
second over it, which fills the play area (and says its size, by
``on_resize``). A zoomed game is drawn from its corner on a canvas the game's
size, moved to where the camera has it, so a drag moves the canvas and only
squares coming into sight are new. Each canvas keeps last frame's shapes
(:class:`~sketchkit.flet.shapes.ShapeCache`), so a still frame
sends the phone nothing.

A game whose spec says how it looks (``look``) isn't drawn at all while that,
its place and size stay the same: a still frame costs nothing. A zoomed one is
drawn with a margin round the part in view (``PAD``), so a drag only moves the
canvas until it goes past that margin.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft
import flet.canvas as cv

from arcadeshell.play import Play
from arcadeshell.spec import GameSpec
from sketchkit.fit import Fit
from sketchkit.flet.canvas import CanvasSketch
from sketchkit.flet.marks import Mark
from sketchkit.flet.shapes import ShapeCache
from sketchkit.palette import Palette

MAP = (120.0, 72.0)  # the most room the map of a zoomed game takes, in pixels
MAP_INSET = 12.0  # between the map and the play area's corner, in pixels
NOTE_RISE = 40.0  # how far above the bottom a note sits on a zoomed game, in pixels
PAD = 2.0  # drawn round the part of a zoomed game in view, in the game's units


class Board:
    """The play area of a game of ``spec``: its canvases, and drawing a play on them."""

    def __init__(
        self,
        spec: GameSpec[Any],
        colours: Palette,
        resized: Callable[[cv.CanvasResizeEvent], None],
    ) -> None:
        """Make the canvases; ``resized`` hears the play area's size."""
        self.spec = spec
        self.colours = colours
        self.canvas = cv.Canvas(left=0, top=0, right=0, bottom=0)
        self.overlay = cv.Canvas(left=0, top=0, right=0, bottom=0, on_resize=resized)
        self._shapes = ShapeCache()
        self._overlay_shapes = ShapeCache()
        self._drawn: tuple[object, ...] | None = None  # how the game canvas was last drawn
        self._drawn_view: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
        self._overlay_drawn: tuple[object, ...] | None = None
        # (Clipped: a zoomed game is drawn past the edges of the play area.)
        self.control = ft.Container(
            ft.Stack([self.canvas, self.overlay]),
            expand=True,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        )

    def draw(self, play: Play) -> list[ft.Control]:
        """Draw ``play`` as it is now; return the canvases that changed (to update)."""
        return self._draw_game(play) + self._draw_overlay(play)

    def _draw_game(self, play: Play) -> list[ft.Control]:
        game, canvas = play.game, self.canvas
        fit = play.fit()
        moved = False
        if play.camera is not None:
            place = {
                "left": round(fit.left, 1),
                "top": round(fit.top, 1),
                "width": round(game.width * fit.scale, 1),
                "height": round(game.height * fit.scale, 1),
                "right": None,
                "bottom": None,
            }
            for name, value in place.items():
                if getattr(canvas, name) != value:
                    setattr(canvas, name, value)
                    moved = True
            view = (-fit.left, -fit.top, play.width - fit.left, play.height - fit.top)
        else:
            view = (0.0, 0.0, play.width, play.height)
        looks = self._looks(play, fit, placed=play.camera is None)
        if looks is not None and looks == self._drawn and _inside(view, self._drawn_view):
            return [canvas] if moved else []  # as last drawn: nothing to draw
        if play.camera is not None:
            if looks is not None:
                pad = PAD * fit.scale
                view = (view[0] - pad, view[1] - pad, view[2] + pad, view[3] + pad)
            sketch = CanvasSketch(Fit(fit.scale, 0.0, 0.0), self.colours, view)
        else:
            sketch = CanvasSketch(fit, self.colours, view)
        self._drawn, self._drawn_view = looks, view
        if play.hidden:
            sketch.frame(0, 0, game.width, game.height)
        else:
            self.spec.draw(sketch, game)
        note = play.note()
        if note and play.camera is None:
            sketch.banner(note, game.width, self.spec.banner_at)
        shapes = self._shapes.shapes(sketch.marks)
        if shapes is not None:
            canvas.shapes = shapes
        return [canvas] if shapes is not None or moved else []

    def _looks(self, play: Play, fit: Fit, *, placed: bool) -> tuple[object, ...] | None:
        """Return all that decides how ``play`` is drawn, or None if its spec doesn't say.

        ``placed``: where the fit puts the game counts (it isn't moved as a canvas).
        """
        look = self.spec.look
        if look is None:
            return None
        game = play.game
        where = (round(fit.left, 1), round(fit.top, 1)) if placed else None
        return (
            id(game), look(game), play.hidden, play.note(), round(fit.scale, 3), where,
            play.width, play.height, self.colours,
        )  # fmt: skip

    def _draw_overlay(self, play: Play) -> list[ft.Control]:
        camera = play.camera
        if camera is not None and self.spec.look is not None:
            seen = camera.seen()
            looks = (
                self._looks(play, play.fit(), placed=False), camera.whole,
                tuple(round(edge, 1) for edge in (seen.left, seen.top, seen.width, seen.height)),
            )  # fmt: skip
            if looks == self._overlay_drawn:
                return []
            self._overlay_drawn = looks
        marks: list[Mark] = []
        if camera is not None and not camera.whole and not play.hidden:
            marks += self._map(play)
        note = play.note()
        if note and camera is not None:  # (on the screen, wherever the game's moved to)
            screen = CanvasSketch(Fit(1.0, 0.0, 0.0), self.colours)
            screen.banner(note, play.width, play.height - NOTE_RISE)
            marks += screen.marks
        shapes = self._overlay_shapes.shapes(marks)
        if shapes is None:
            return []
        self.overlay.shapes = shapes
        return [self.overlay]

    def _map(self, play: Play) -> list[Mark]:
        """Return the map of the whole game, in the play area's top right corner."""
        game, camera, draw = play.game, play.camera, self.spec.overview
        if camera is None or draw is None:
            return []
        scale = min(MAP[0] / game.width, MAP[1] / game.height)
        left = play.width - MAP_INSET - game.width * scale
        sketch = CanvasSketch(Fit(scale, left, MAP_INSET), self.colours)
        seen = camera.seen()
        draw(sketch, game, (seen.left, seen.top, seen.width, seen.height))
        return sketch.marks


def _inside(
    view: tuple[float, float, float, float], drawn: tuple[float, float, float, float]
) -> bool:
    """Return whether ``view`` (left, top, right, bottom) lies within ``drawn``."""
    return (
        view[0] >= drawn[0] and view[1] >= drawn[1] and view[2] <= drawn[2] and view[3] <= drawn[3]
    )
