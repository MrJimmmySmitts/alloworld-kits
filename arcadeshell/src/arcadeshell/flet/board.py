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

A pinch changes the scale every frame, and drawing every tile again each time
would send the whole game each frame, in pieces the phone shows as they come
(tiles at two scales side by side). So while it goes on the tiles as drawn are
stretched to the new scale (one update of their place). Once the scale has held
for :data:`SETTLE` frames, the game is drawn at it on a second set of tiles
behind, those in sight first, about :data:`~arcadeshell.flet.tiles.SHAPES`
shapes a frame; when every tile in sight is drawn, the two sets swap, in one
update.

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

from arcadeshell.flet.tiles import NOWHERE, SHAPES, Tiles, isolate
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
SETTLE = 8  # frames a pinch's scale stays put before the game is drawn at it
Area = tuple[float, float, float, float]  # left, top, right, bottom, in pixels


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
        self.tiles = Tiles()  # the game as it shows
        self._back = Tiles()  # where a pinch's new scale is drawn while it's stretched
        self._back.control.visible = False
        for stack in (self.tiles.control, self._back.control):
            stack.left = stack.top = stack.right = stack.bottom = 0
        self.game = ft.Stack(
            [self._back.control, self.tiles.control], left=0, top=0, right=0, bottom=0
        )
        """The game's tiles, in front and behind (hidden while the map is open)."""
        self.overlay = cv.Canvas(left=0, top=0, right=0, bottom=0, on_resize=resized)
        isolate(self.overlay)  # (moving the game leaves its shapes out)
        self._overlay_shapes = ShapeCache()
        self._drawn: tuple[object, ...] | None = None  # how the game was last drawn
        self._drawn_view: Area = (0.0, 0.0, 0.0, 0.0)
        self._drawn_scale: float | None = None  # the scale it was last drawn at
        self._last_scale: float | None = None  # last frame's
        self._still = 0  # frames the scale has stayed the same
        self._filling: tuple[object, ...] | None = None  # what's drawn behind: looks, scale
        self._filling_view: Area = (0.0, 0.0, 0.0, 0.0)
        self._overlay_drawn: tuple[object, ...] | None = None
        # (Clipped: a zoomed game is drawn past the edges of the play area.)
        self.control = ft.Container(
            ft.Stack([self.game, self.overlay]),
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
        game, shown = play.game, not play.mapping
        moved = self.game.visible != shown
        if moved:
            self.game.visible = shown
            self._drawn = None  # (drawn afresh as the map closes)
        if not shown:
            return [self.control] if moved else []  # (hidden behind the map, it isn't drawn)
        fit = play.fit()
        scale = round(fit.scale, 3)
        self._still = self._still + 1 if scale == self._last_scale else 0
        self._last_scale = scale
        looks = self._looks(play, fit, placed=play.camera is None)
        if play.camera is not None:
            view = (-fit.left, -fit.top, play.width - fit.left, play.height - fit.top)
            drawn = self._drawn_scale
            moved |= _place(self.tiles.control, fit, game.width, game.height, drawn or scale)
            if drawn is not None and scale != drawn and looks is not None:
                if self._still < SETTLE:  # (mid-pinch: the tiles as drawn, stretched)
                    self._filling = None
                    return [self.control] if moved else []
                return self._fill(play, fit, scale, looks, view, moved=moved)
        else:
            view = (0.0, 0.0, play.width, play.height)
        seen = view if play.camera is not None else None
        wanted = self._wanted(view, fit) if seen else view
        same = looks is not None and looks == self._drawn and scale == self._drawn_scale
        if same and _inside(wanted, self._drawn_view):
            changed = self.tiles.catch_up(seen)  # as last drawn: only tiles that wait
            return ([self.control] if moved else []) + changed
        if play.camera is not None and looks is not None:
            view = wanted
        sketch = self._sketch(play, fit, view)
        self._drawn, self._drawn_view, self._drawn_scale = looks, view, scale
        tile = TILE if play.camera is not None else None
        changed, added = self.tiles.show(sketch.marks, tile, seen)
        return ([self.control] if moved or added else []) + changed

    def _fill(
        self,
        play: Play,
        fit: Fit,
        scale: float,
        looks: tuple[object, ...],
        view: Area,
        *,
        moved: bool,
    ) -> list[ft.Control]:
        """Draw the game at a pinch's new ``scale`` on the tiles behind, a few a frame.

        The stretched tiles stay in front until every tile behind that's in sight
        is drawn; then the two swap, in one update.
        """
        back = self._back
        moved |= _place(back.control, fit, play.game.width, play.game.height, scale)
        added, layers = False, list[ft.Control]()
        if self._filling != (looks, scale):
            self._filling = (looks, scale)
            self._filling_view = self._wanted(view, fit)
            sketch = self._sketch(play, fit, self._filling_view)
            # (every tile waits; what's bigger than a tile, a rim say, is sent now)
            layers, added = back.show(sketch.marks, TILE, NOWHERE)
        changed = layers + back.fill(view, SHAPES)
        if not back.ready(view):
            return ([self.control] if moved or added else []) + changed
        self.tiles.control.visible, back.control.visible = False, True
        self.tiles, self._back = back, self.tiles
        self._drawn, self._drawn_view, self._drawn_scale = looks, self._filling_view, scale
        self._filling = None
        return ([self.control] if added else []) + changed + [self.control]

    def _wanted(self, view: Area, fit: Fit) -> Area:
        """Return the pixels of a zoomed game's tiles near ``view``, drawn before they're seen."""
        return _to_tiles(_widened(view, max(PAD * fit.scale, TILE)))

    def _sketch(self, play: Play, fit: Fit, view: Area) -> CanvasSketch:
        """Return ``play`` drawn at ``fit``'s scale (from its corner if zoomed), in ``view``."""
        game = play.game
        if play.camera is not None:
            sketch = CanvasSketch(Fit(fit.scale, 0.0, 0.0), self.colours, view)
        else:
            sketch = CanvasSketch(fit, self.colours, view)
        if play.hidden:
            sketch.frame(0, 0, game.width, game.height)
        else:
            self.spec.drawing(too_far=play.too_far)(sketch, game)
        note = play.note()
        if note and play.camera is None:
            at = game.height / 2 if self.spec.centred_notes else self.spec.banner_at
            sketch.banner(note, game.width, at)
        return sketch

    def _looks(self, play: Play, fit: Fit, *, placed: bool) -> tuple[object, ...] | None:
        """Return all that decides how ``play`` is drawn but its scale, or None if unsaid.

        ``placed``: where the fit puts the game counts (its tiles aren't moved).
        """
        look = play.look()
        if look is None:
            return None
        where = (round(fit.left, 1), round(fit.top, 1)) if placed else None
        return (look, where, play.width, play.height, self.colours)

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
            at = play.height / 2 if self.spec.centred_notes else play.height - NOTE_RISE
            screen.banner(note, play.width, at)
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


def _place(stack: ft.Stack, fit: Fit, width: float, height: float, drawn: float) -> bool:
    """Put a zoomed game's tiles, drawn at scale ``drawn``, where ``fit`` has it; say if moved.

    Drawn at another scale than ``fit``'s, they're stretched to it.
    """
    stretch = round(fit.scale, 3) / drawn
    place: dict[str, object] = {
        "left": round(fit.left, 1),
        "top": round(fit.top, 1),
        "width": round(width * drawn, 1),
        "height": round(height * drawn, 1),
        "right": None,
        "bottom": None,
        "scale": None if stretch == 1.0 else ft.Scale(stretch, alignment=ft.Alignment.TOP_LEFT),
    }
    moved = False
    for name, value in place.items():
        if getattr(stack, name) != value:
            setattr(stack, name, value)
            moved = True
    return moved


def _widened(view: Area, by: float) -> Area:
    """Return ``view`` (left, top, right, bottom) widened by ``by`` all round."""
    return (view[0] - by, view[1] - by, view[2] + by, view[3] + by)


def _to_tiles(view: Area) -> Area:
    """Return ``view`` widened to whole tiles, so a tile is drawn all or not at all."""
    return (
        math.floor(view[0] / TILE) * TILE,
        math.floor(view[1] / TILE) * TILE,
        math.ceil(view[2] / TILE) * TILE,
        math.ceil(view[3] / TILE) * TILE,
    )


def _inside(view: Area, drawn: Area) -> bool:
    """Return whether ``view`` (left, top, right, bottom) lies within ``drawn``."""
    return (
        view[0] >= drawn[0] and view[1] >= drawn[1] and view[2] <= drawn[2] and view[3] <= drawn[3]
    )
