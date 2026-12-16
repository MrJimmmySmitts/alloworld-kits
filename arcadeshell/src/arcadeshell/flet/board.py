"""The phone's play area: a game drawn on Flet canvases, sending only what changed.

The game is drawn on :class:`~arcadeshell.flet.tiles.Tiles`; its note, and its
map while that's open, on a canvas over it, which fills the play area (and says
its size, by ``on_resize``). A zoomed game is drawn from its corner, on tiles
(:data:`TILE`) that together are the game's size, moved as one to where the
camera has it: a drag only moves them (an update of :attr:`Board.control`,
which leaves their shapes out), and only tiles coming into sight are new. A
game that isn't zoomed is drawn on one tile. Each canvas keeps last frame's
shapes (:class:`~sketchkit.flet.shapes.ShapeCache`), so a still frame sends the
phone nothing.

A game whose spec says how it looks (``look``) isn't drawn at all while that,
its place and size stay the same: a still frame costs nothing. A zoomed one is
drawn with a margin round the part in view (``PAD``, and at least a tile),
widened to whole tiles, so a drag only moves the tiles until another row or
column of them comes within that margin. Then only those are drawn afresh, a
few a frame while they're out of sight, so no frame of the drag costs much.

The map is a screen of its own, in the same place: while it's open
(:attr:`~arcadeshell.play.Play.mapping`) the game's tiles are hidden and not
drawn, and the map of the whole fills the play area. It's drawn once as it
opens, and again only if the game changes; it's never drawn while the game is
played, so a drag costs only the game's own tiles.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import flet as ft
import flet.canvas as cv

from arcadeshell.flet.tiles import Tiles, isolate
from arcadeshell.play import Play
from arcadeshell.spec import GameSpec
from sketchkit.fit import Fit
from sketchkit.flet.canvas import CanvasSketch
from sketchkit.flet.marks import Mark
from sketchkit.flet.shapes import ShapeCache
from sketchkit.palette import Palette

NOTE_RISE = 40.0  # how far above the bottom a note sits on a zoomed game, in pixels
PAD = 2.0  # drawn round the part of a zoomed game in view, in the game's units
TILE = 144.0  # a zoomed game's tiles, in pixels square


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
        self.tiles = Tiles()
        self.tiles.control.left = self.tiles.control.top = 0
        self.tiles.control.right = self.tiles.control.bottom = 0
        self.overlay = cv.Canvas(left=0, top=0, right=0, bottom=0, on_resize=resized)
        isolate(self.overlay)  # (moving the game leaves its shapes out)
        self._overlay_shapes = ShapeCache()
        self._drawn: tuple[object, ...] | None = None  # how the game was last drawn
        self._drawn_view: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
        self._overlay_drawn: tuple[object, ...] | None = None
        # (Clipped: a zoomed game is drawn past the edges of the play area.)
        self.control = ft.Container(
            ft.Stack([self.tiles.control, self.overlay]),
            expand=True,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        )

    def draw(self, play: Play) -> list[ft.Control]:
        """Draw ``play`` as it is now; return the controls that changed (to update).

        When the game's tiles only moved (or one was added), that's :attr:`control`,
        whose update sends their places but not their shapes.
        """
        return self._draw_game(play) + self._draw_overlay(play)

    def _draw_game(self, play: Play) -> list[ft.Control]:
        game, tiles = play.game, self.tiles.control
        shown = not play.mapping
        moved = tiles.visible != shown
        if moved:
            tiles.visible = shown
            self._drawn = None  # (drawn afresh as the map closes)
        if not shown:
            return [self.control] if moved else []  # (hidden behind the map, it isn't drawn)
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
                if getattr(tiles, name) != value:
                    setattr(tiles, name, value)
                    moved = True
            view = (-fit.left, -fit.top, play.width - fit.left, play.height - fit.top)
        else:
            view = (0.0, 0.0, play.width, play.height)
        looks = self._looks(play, fit, placed=play.camera is None)
        seen = view if play.camera is not None else None
        # (A zoomed game's tiles near the view, so they're drawn before they're seen.)
        wanted = _to_tiles(_widened(view, max(PAD * fit.scale, TILE))) if seen else view
        if looks is not None and looks == self._drawn and _inside(wanted, self._drawn_view):
            changed = self.tiles.catch_up(seen)  # as last drawn: only tiles that wait
            return ([self.control] if moved else []) + changed
        if play.camera is not None:
            if looks is not None:
                view = wanted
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
        tile = TILE if play.camera is not None else None
        changed, added = self.tiles.show(sketch.marks, tile, seen)
        return ([self.control] if moved or added else []) + changed

    def _looks(self, play: Play, fit: Fit, *, placed: bool) -> tuple[object, ...] | None:
        """Return all that decides how ``play`` is drawn, or None if its spec doesn't say.

        ``placed``: where the fit puts the game counts (its tiles aren't moved).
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


def _widened(
    view: tuple[float, float, float, float], by: float
) -> tuple[float, float, float, float]:
    """Return ``view`` (left, top, right, bottom) widened by ``by`` all round."""
    return (view[0] - by, view[1] - by, view[2] + by, view[3] + by)


def _to_tiles(view: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Return ``view`` widened to whole tiles, so a tile is drawn all or not at all."""
    return (
        math.floor(view[0] / TILE) * TILE,
        math.floor(view[1] / TILE) * TILE,
        math.ceil(view[2] / TILE) * TILE,
        math.ceil(view[3] / TILE) * TILE,
    )


def _inside(
    view: tuple[float, float, float, float], drawn: tuple[float, float, float, float]
) -> bool:
    """Return whether ``view`` (left, top, right, bottom) lies within ``drawn``."""
    return (
        view[0] >= drawn[0] and view[1] >= drawn[1] and view[2] <= drawn[2] and view[3] <= drawn[3]
    )
