"""The phone's play area: a game drawn on Flet canvases, sending only what changed.

The game is drawn on one canvas; its note, and its map while that's open, on a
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

The map is a screen of its own, in the same place: while it's open
(:attr:`~arcadeshell.play.Play.mapping`) the game's canvas is hidden and not
drawn, and the map of the whole fills the play area. It's drawn once as it
opens, and again only if the game changes; it's never drawn while the game is
played, so a drag costs only the game's own canvas.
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
        shown = not play.mapping
        moved = canvas.visible != shown
        if moved:
            canvas.visible = shown
            self._drawn = None  # (drawn afresh as the map closes)
        if not shown:
            return [canvas] if moved else []  # (hidden behind the map, it isn't drawn)
        fit = play.fit()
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
        look = play.look()
        if look is None:
            return None
        where = (round(fit.left, 1), round(fit.top, 1)) if placed else None
        return (look, round(fit.scale, 3), where, play.width, play.height, self.colours)

    def _draw_overlay(self, play: Play) -> list[ft.Control]:
        camera = play.camera
        if camera is not None and play.look() is not None:
            seen = tuple(round(edge, 1) for edge in play.seen()) if play.mapping else None
            looks = (play.look(), seen, play.width, play.height, self.colours)
            if looks == self._overlay_drawn:
                return []
            self._overlay_drawn = looks
        marks: list[Mark] = []
        if play.mapping and not play.hidden:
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
        """Return the map of the whole game, filling the play area, the part in view outlined."""
        draw = self.spec.overview
        if draw is None:
            return []
        sketch = CanvasSketch(play.map_fit(), self.colours)
        draw(sketch, play.game, play.seen())
        return sketch.marks


def _inside(
    view: tuple[float, float, float, float], drawn: tuple[float, float, float, float]
) -> bool:
    """Return whether ``view`` (left, top, right, bottom) lies within ``drawn``."""
    return (
        view[0] >= drawn[0] and view[1] >= drawn[1] and view[2] <= drawn[2] and view[3] <= drawn[3]
    )
