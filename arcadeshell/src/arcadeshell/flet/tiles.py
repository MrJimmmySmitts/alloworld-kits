"""A game's drawing spread over canvases a tile each, so a frame updates only what changed.

Flet works out a canvas's update by comparing every shape on it, changed or
not: on one canvas holding a whole board, that costs a phone more than a frame.
:class:`Tiles` puts each mark on the canvas of the square tile its middle is
in, so a frame that changes a few squares updates the few tiles they're on.

The canvases' :class:`flet.Stack` is *isolated*: Flet leaves out what's in it
when it updates anything the stack is in, so moving the whole
(:attr:`Tiles.control`, by updating what holds it) costs only the stack's place,
never the canvases' shapes; a canvas whose shapes changed is updated itself.

Given the part in sight, a tile out of sight isn't updated at once: it waits,
and each frame updates a few that wait (:meth:`Tiles.catch_up`: an eighth of
them, at least one), so a drag that brings a strip of tiles into the margin
drawn round the view spreads their cost over the frames before they're seen.
A tile that comes into sight is updated at once.

A mark bigger than a tile (a board's background) goes on a canvas below the
tiles if it's drawn before any that fits one, or above them if after. A mark is
drawn above or below the marks of its own tile as the game drew it, but tiles
are in no order among themselves: a game whose marks stray far over a
neighbouring tile's should keep to one tile (``size=None``).

A canvas clips what's drawn on it at its own size, and so would the stack, which
is the game's size. A game may draw past its edge (a rim round a board, seen when
the view is moved past the edge), so the stack doesn't clip, and the canvases
below and above the tiles reach :data:`BLEED` pixels past the game all round,
their marks moved by as much to match.
"""

from __future__ import annotations

import math
from typing import cast

import flet as ft
import flet.canvas as cv

from sketchkit.flet.marks import CIRCLE, LINE, RECT, SPRITE, Mark
from sketchkit.flet.shapes import ShapeCache

Key = tuple[int, int]
Area = tuple[float, float, float, float]  # left, top, right, bottom, in pixels
EVERYWHERE: Area = (-math.inf, -math.inf, math.inf, math.inf)
BLEED = 144.0  # how far past the game the canvases below and above the tiles reach, in pixels
NOWHERE: Area = (math.inf, math.inf, math.inf, math.inf)  # (as seen: every tile waits)
SPREAD = 8  # frames to spread the waiting tiles over (at least one a frame)
SHAPES = 100  # about the most shapes a frame draws ahead, out of sight (a third of a frame)


def isolate(control: ft.Control) -> None:
    """Have Flet leave out what's in ``control`` when it updates anything ``control`` is in.

    (Flet marks its own page so; it has no public way to mark another control.)
    """
    setattr(control, "_isolated", True)  # noqa: B010 - private to Flet, unknown to its types


class _Layer:
    """One canvas, its shapes from last time, and the marks it's yet to show."""

    def __init__(self, bleed: float = 0.0) -> None:
        self.bleed = bleed  # how far the canvas reaches past the game all round, in pixels
        self.canvas = cv.Canvas(left=-bleed, top=-bleed, right=-bleed, bottom=-bleed)
        self.cache = ShapeCache()
        self.shown: list[Mark] = []
        self.waiting: list[Mark] | None = None  # (None: it shows what it should)
        self.area: Area | None = None  # where its marks are (None: it shows none)
        self.goes: Area | None = None  # where the marks it waits to show are

    def show(self, marks: list[Mark]) -> bool:
        """Give the canvas ``marks``; return whether its shapes changed."""
        if self.waiting is not None:
            self.waiting, self.area = None, self.goes
        self.shown = marks
        bleed = self.bleed
        shapes = self.cache.shapes([_moved(mark, bleed) for mark in marks] if bleed else marks)
        if shapes is None:
            return False
        self.canvas.shapes = shapes
        return True


class Tiles:
    """A drawing spread over canvases, a tile each, in a :class:`flet.Stack`."""

    def __init__(self) -> None:
        """Start with nothing drawn: a canvas below the tiles and one above."""
        self._below, self._above = _Layer(BLEED), _Layer(BLEED)
        self._tiles: dict[Key, _Layer] = {}
        self._spare: list[_Layer] = []
        self._waiting: list[_Layer] = []  # out of sight, to update a frame at a time
        self.control = ft.Stack(
            [self._below.canvas, self._above.canvas], clip_behavior=ft.ClipBehavior.NONE
        )
        """The canvases, to place on the page (and to move, as one)."""
        isolate(self.control)

    def canvases(self) -> list[cv.Canvas]:
        """Return every canvas, bottom first."""
        return [canvas for canvas in self.control.controls if isinstance(canvas, cv.Canvas)]

    def show(
        self, marks: list[Mark], size: float | None, seen: Area | None = None
    ) -> tuple[list[ft.Control], bool]:
        """Draw ``marks`` on tiles ``size`` pixels square (``None``: all on one).

        ``seen``: the pixels in sight; a tile wholly outside them waits (``None``:
        none waits), unless its canvas is new. ``NOWHERE``: every tile waits, new
        ones too, for :meth:`fill`.

        Returns:
            The canvases to update, and whether a canvas was added (:attr:`control`
            to update first, which adds it; its shapes come as a tile's do).
        """
        below: list[Mark] = []
        above: list[Mark] = []
        tiled: dict[Key, list[Mark]] = {}
        for mark in marks:
            key = _key(_bounds(mark), size)
            if above or (key is None and tiled):  # (once over the tiles, as drawn: a card's words)
                above.append(mark)
            elif key is None:
                below.append(mark)
            elif key in tiled:
                tiled[key].append(mark)
            else:
                tiled[key] = [mark]
        changed = [
            layer.canvas for layer, group in ((self._below, below), (self._above, above))
            if layer.show(group)
        ]  # fmt: skip
        gone = [self._tiles.pop(key) for key in list(self._tiles) if key not in tiled]
        added = False
        for key, group in tiled.items():
            layer = self._tiles.get(key)
            if layer is None and not (gone or self._spare):  # (a new canvas: sent as it's added)
                layer = self._tiles[key] = _Layer()
                self.control.controls.insert(-1, layer.canvas)
                added = True
                if seen is not NOWHERE:  # (unless every tile is to wait: added empty)
                    layer.show(group)
                    layer.area = EVERYWHERE if size is None else _area(group)
                    continue
            elif layer is None:  # (a canvas whose tile went out of sight draws this one instead)
                layer = self._tiles[key] = gone.pop() if gone else self._spare.pop()
            elif layer.waiting is None and layer.shown == group:
                continue  # (as it is)
            self._wait(layer, group, EVERYWHERE if size is None else _area(group))
        if added:  # (and spares, so a drag that needs a few more tiles needn't add them)
            for _ in range(len(tiled) // 2):
                layer = _Layer()
                self._spare.append(layer)
                self.control.controls.insert(-1, layer.canvas)
        for layer in gone:  # (out of sight, and not needed for another)
            self._wait(layer, [], None)
            self._spare.append(layer)
        return changed + self.catch_up(seen, more=0), added  # (enough for one frame)

    def catch_up(self, seen: Area | None, more: int | None = None) -> list[ft.Control]:
        """Update each waiting tile now in sight (``seen``), and ``more``; return their canvases.

        ``seen`` ``None``: update every one. ``more`` ``None``: a share of those
        waiting (:data:`SPREAD`), but no more than about :data:`SHAPES` shapes.
        """
        due = [layer for layer in self._waiting if self._in_sight(layer, seen)]
        rest = [layer for layer in self._waiting if layer not in due]
        if more is None:
            more, shapes = 0, 0
            while more < math.ceil(len(rest) / SPREAD):
                shapes += len(rest[more].waiting or [])
                if more and shapes > SHAPES:
                    break
                more += 1
        due += rest[:more]
        self._waiting = rest[more:]
        changed: list[ft.Control] = []
        for layer in due:
            if layer.waiting is not None and layer.show(layer.waiting):
                changed.append(layer.canvas)
        return changed

    def fill(self, seen: Area, shapes: int) -> list[ft.Control]:
        """Update waiting tiles, those in sight (``seen``) first, about ``shapes`` shapes' worth.

        At least one, if any wait. Returns their canvases.
        """
        order = sorted(self._waiting, key=lambda layer: not self._in_sight(layer, seen))
        changed: list[ft.Control] = []
        count = 0
        for layer in order:
            if count and count + len(layer.waiting or []) > shapes:
                break
            count += len(layer.waiting or [])
            self._waiting.remove(layer)
            if layer.waiting is not None and layer.show(layer.waiting):
                changed.append(layer.canvas)
        return changed

    def ready(self, seen: Area) -> bool:
        """Return whether every tile in sight (``seen``) shows what it should."""
        return not any(self._in_sight(layer, seen) for layer in self._waiting)

    def _wait(self, layer: _Layer, marks: list[Mark], area: Area | None) -> None:
        """Have ``layer`` show ``marks`` (which are in ``area``) when it's next updated."""
        if layer.waiting is None:
            self._waiting.append(layer)
        layer.waiting, layer.goes = marks, area

    def _in_sight(self, layer: _Layer, seen: Area | None) -> bool:
        """Return whether ``layer``, where it is or where it goes, may be in sight."""
        return seen is None or _meets(layer.area, seen) or _meets(layer.goes, seen)


def _key(bounds: Area, size: float | None) -> Key | None:
    """Return the tile a mark's middle is in, or ``None`` if it's bigger than a tile.

    ``None`` too for a mark reaching past the game's top or left edge (a rim): a tile
    cuts off what's outside it, and the canvases below and above the tiles don't.
    """
    if size is None:
        return (0, 0)
    left, top, right, bottom = bounds
    if right - left > size or bottom - top > size or left < 0 or top < 0:
        return None
    return (math.floor((left + right) / 2 / size), math.floor((top + bottom) / 2 / size))


def _bounds(mark: Mark) -> Area:
    """Return the pixels ``mark`` covers (text: just its place)."""
    kind = mark[0]
    if kind in (RECT, SPRITE):
        left, top, width, height = cast("tuple[float, float, float, float]", mark[1:5])
        return left, top, left + width, top + height
    if kind == CIRCLE:
        x, y, radius = cast("tuple[float, float, float]", mark[1:4])
        return x - radius, y - radius, x + radius, y + radius
    if kind == LINE:
        x1, y1, x2, y2 = cast("tuple[float, float, float, float]", mark[1:5])
        return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)
    x, y = cast("tuple[float, float]", mark[1:3])  # (TEXT: written round its place)
    return x, y, x, y


def _moved(mark: Mark, by: float) -> Mark:
    """Return ``mark`` moved ``by`` pixels right and down (a line's both ends)."""
    kind = mark[0]
    x, y = cast("tuple[float, float]", mark[1:3])
    if kind == LINE:
        x2, y2 = cast("tuple[float, float]", mark[3:5])
        return (kind, x + by, y + by, x2 + by, y2 + by, *mark[5:])
    return (kind, x + by, y + by, *mark[3:])  # (every other kind starts at its place)


def _area(marks: list[Mark]) -> Area:
    """Return the pixels ``marks`` (at least one) cover."""
    boxes = [_bounds(mark) for mark in marks]
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def _meets(area: Area | None, seen: Area) -> bool:
    """Return whether ``area`` (``None``: nowhere) and ``seen`` overlap."""
    if area is None:
        return False
    return area[2] >= seen[0] and area[3] >= seen[1] and area[0] <= seen[2] and area[1] <= seen[3]
