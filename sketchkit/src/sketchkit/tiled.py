"""Rooms laid out in the Tiled map editor (``sketchkit[tiled]``, read with pytmx).

:func:`read_map` reads a ``.tmx`` map (and its ``.tsx`` tilesets) into a
:class:`TileMap`: its tile layers, each a grid of :class:`Tile` (a sprite
:class:`~sketchkit.sprites.Frame`, animated if Tiled animates it, mirrored if it's
flipped), and the things placed on its object layers (:class:`Thing`: spawn
points, doors, walls to collide with). Positions and sizes are in tiles, so a game
whose units are tiles can use them as they are. :func:`draw_layer` draws a tile
layer with any :class:`~sketchkit.sketch.Sketch`.

pytmx does the reading. Tiled can also rotate a tile or turn it upside down; a
sketch only mirrors, so a map that does either is refused.
"""

from __future__ import annotations

from collections.abc import Container, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytmx
from pytmx.pytmx import TiledGroupLayer

from sketchkit.sprites import Animation, Frame

if TYPE_CHECKING:
    from sketchkit.sketch import Sketch

TILE_KEYS = frozenset({"id", "width", "height", "source", "trans", "frames", "colliders"})
"""What pytmx puts among a tile's properties that Tiled's own properties aren't."""


@dataclass(frozen=True)
class Tile:
    """One cell's tile: its sprite, animated or not, mirrored or not, and its properties."""

    frame: Frame
    animation: Animation | None = None
    flip: bool = False  # mirrored left to right
    properties: Mapping[str, Any] = field(default_factory=dict, compare=False)

    def frame_at(self, seconds: float) -> Frame:
        """Return the sprite to show ``seconds`` in (the same one, if it's still)."""
        return self.frame if self.animation is None else self.animation.at(seconds)


@dataclass(frozen=True)
class TileLayer:
    """A layer of tiles: ``rows`` of cells, top to bottom, each a :class:`Tile` or empty."""

    name: str
    rows: tuple[tuple[Tile | None, ...], ...]
    properties: Mapping[str, Any] = field(default_factory=dict, compare=False)

    def cells(self) -> list[tuple[int, int, Tile]]:
        """Return each tile with its column and row, row by row."""
        return [
            (column, row, tile)
            for row, cells in enumerate(self.rows)
            for column, tile in enumerate(cells)
            if tile is not None
        ]

    def where(self, name: str) -> list[tuple[int, int]]:
        """Return the column and row of each tile whose property ``name`` is set (truthy)."""
        return [(column, row) for column, row, tile in self.cells() if tile.properties.get(name)]


@dataclass(frozen=True)
class Thing:
    """Something placed on an object layer, in tiles from the map's top left.

    ``kind`` is its class in Tiled (its type, in older maps); a point has no size.
    """

    name: str
    kind: str
    layer: str
    x: float
    y: float
    width: float = 0.0
    height: float = 0.0
    properties: Mapping[str, Any] = field(default_factory=dict, compare=False)


@dataclass(frozen=True)
class TileMap:
    """A map: ``width`` by ``height`` tiles of ``tile_width`` by ``tile_height`` pixels."""

    width: int
    height: int
    tile_width: int
    tile_height: int
    layers: tuple[TileLayer, ...]
    things: tuple[Thing, ...] = ()
    properties: Mapping[str, Any] = field(default_factory=dict, compare=False)

    def layer(self, name: str) -> TileLayer:
        """Return the tile layer called ``name``."""
        for layer in self.layers:
            if layer.name == name:
                return layer
        raise KeyError(f"No tile layer {name!r} in the map")

    def things_in(self, layer: str) -> list[Thing]:
        """Return the things on the object layer called ``layer``, in order."""
        return [thing for thing in self.things if thing.layer == layer]

    def of_kind(self, kind: str) -> list[Thing]:
        """Return the things of class ``kind``, on any layer."""
        return [thing for thing in self.things if thing.kind == kind]


def read_map(path: Path | str) -> TileMap:
    """Read the Tiled map at ``path`` (a ``.tmx`` file); raise ``ValueError`` if it can't be.

    Every layer is read, shown or hidden: a game decides which to draw.
    """
    try:
        source = pytmx.TiledMap(str(path))
    # (XML that won't parse raises a SyntaxError: ElementTree's ParseError.)
    except (OSError, SyntaxError, ValueError, KeyError, TypeError) as error:
        raise ValueError(f"Can't read the map {path}: {error}") from error
    if source.orientation != "orthogonal":
        raise ValueError(f"{path}: only square-on maps are drawn, not {source.orientation}")
    tile_width, tile_height = int(source.tilewidth), int(source.tileheight)
    tiles: dict[int, Tile | None] = {0: None}
    layers: list[TileLayer] = []
    things: list[Thing] = []
    for layer in _layers(source.layers):
        if isinstance(layer, pytmx.TiledTileLayer):
            rows = tuple(
                tuple(_tile(source, gid, tiles, path) for gid in row) for row in layer.data
            )
            layers.append(TileLayer(str(layer.name), rows, dict(layer.properties)))
        elif isinstance(layer, pytmx.TiledObjectGroup):
            things += (_thing(thing, str(layer.name), tile_width, tile_height) for thing in layer)
    return TileMap(
        int(source.width),
        int(source.height),
        tile_width,
        tile_height,
        tuple(layers),
        tuple(things),
        dict(source.properties),
    )


def draw_layer(
    sketch: Sketch,
    layer: TileLayer,
    seconds: float = 0.0,
    *,
    left: float = 0.0,
    top: float = 0.0,
    unit: float = 1.0,
    smooth: bool = False,
    skip: Container[tuple[int, int]] = (),
) -> None:
    """Draw ``layer``, ``seconds`` into its animations, with its top left at ``left``, ``top``.

    ``unit`` is the size of one tile in the game's units (1: the game's units are tiles).
    The tiles are drawn crisp, or smoothed if ``smooth``. Cells in ``skip`` (column, row)
    are left out: a wall's tiles where a door stands open, say.
    """
    for column, row, tile in layer.cells():
        if (column, row) in skip:
            continue
        x, y = left + column * unit, top + row * unit
        sketch.sprite(tile.frame_at(seconds), x, y, unit, unit, flip=tile.flip, smooth=smooth)


def _layers(layers: Any) -> list[Any]:
    """Return the layers in drawing order, without the groups.

    pytmx already lists the layers in a group among the others, in drawing
    order, and the group itself as one more (empty) layer; that one is left out.
    """
    return [layer for layer in layers if not isinstance(layer, TiledGroupLayer)]


def _tile(source: Any, gid: int, tiles: dict[int, Tile | None], path: Path | str) -> Tile | None:
    """Return the tile ``gid`` stands for (made once, then shared by every cell that has it)."""
    if gid in tiles:
        return tiles[gid]
    _sheet, _box, flags = source.images[gid]
    if flags and (flags.flipped_vertically or flags.flipped_diagonally):
        raise ValueError(f"{path}: a tile is rotated or upside down; only mirroring is drawn")
    properties = dict(source.get_tile_properties_by_gid(gid) or {})
    frames = properties.get("frames") or []
    animation = None
    if frames:
        animation = Animation(
            tuple(_frame(source, frame.gid) for frame in frames),
            tuple(frame.duration / 1000 for frame in frames),
        )
    own = {key: value for key, value in properties.items() if key not in TILE_KEYS}
    flip = bool(flags and flags.flipped_horizontally)
    tile = Tile(_frame(source, gid), animation, flip, own)
    tiles[gid] = tile
    return tile


def _frame(source: Any, gid: int) -> Frame:
    """Return the sprite for ``gid``: a piece of its tileset's sheet, or an image of its own."""
    sheet, box, _flags = source.images[gid]
    if box is None:  # (a tile from a collection of images: the whole image)
        properties = source.get_tile_properties_by_gid(gid) or {}
        box = (0, 0, properties.get("width") or 0, properties.get("height") or 0)
    x, y, width, height = box
    return Frame(str(Path(sheet)), int(x), int(y), int(width), int(height))


def _thing(thing: Any, layer: str, tile_width: int, tile_height: int) -> Thing:
    kind = getattr(thing, "class", None) or getattr(thing, "type", None) or ""
    return Thing(
        name=str(thing.name or ""),
        kind=str(kind),
        layer=layer,
        x=float(thing.x) / tile_width,
        y=float(thing.y) / tile_height,
        width=float(thing.width) / tile_width,
        height=float(thing.height) / tile_height,
        properties=dict(thing.properties),
    )
