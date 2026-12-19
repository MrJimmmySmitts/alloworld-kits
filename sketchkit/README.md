# sketchkit

2D drawing in a game's own units, for any toolkit. Write the drawing once against the `Sketch` interface; a back end draws it.

- Core (no dependencies): `sketchkit.sketch` (`Sketch`, `Point`, `XY`; `Sketch.shape` draws a closed shape through points, straight or `smooth` (`curve`: a closed Catmull-Rom spline through them), such as a soft body's membrane), `sketchkit.fit` (`Fit`: scale and centre a game on an area), `sketchkit.palette` (`Palette`, `mix`), `sketchkit.camera` (`Camera`: pinch-zoom, wheel zoom and drag for a game bigger than the screen, moving until an edge is in the middle of the screen and, when it fits whole, keeping what it draws past its edge (`edge`, a rim) on screen, not zooming at all if it fits whole at a size to touch or click, opening close enough to touch (`TAPPABLE`) or click (`CLICKABLE`), and `centre_on` a place). A sketch's `seen()` gives the part of the game in sight, in its units, so a big game draws only that, `sketchkit.sprites` (`Frame`, `Animation`, `Atlas`, read from Aseprite's or TexturePacker's JSON with `read_atlas_json`, from a grid of cells such as Piskel exports with `grid`, or from a tile list such as the 0x72 dungeon tileset's with `read_tile_list`).
- `sketchkit.hud` (no dependencies): what's drawn over play. `card` (a panel to pick: a title, a tag such as its rarity, and words wrapped to fit), laid in a `row` that `hit` finds a click in, over play `shade`d behind them: the level-up choice of three. `gauge` (a bar filled towards its most, with the count: health, ammo, charge; or in `segments`, such as cores, one partly filled drawn its own colour), `pips` (a row of squares, each its colour: hearts, a foe's health), `tally` (a dot and a count: ammo, keys), `prompt` (a bubble saying what a key does: `[E] Open`, or `Locked`, dim), `pop` (words rising and shrinking as an `arcadekit.pops.Pop` ages: `Crit!`, a damage number), and `minimap` (a floor's rooms seen, the one you're in, the cleared ones, outlines of those beside, and marks such as the boss's).
- `sketchkit.tiled` (`pip install sketchkit[tiled]`, read with pytmx): `read_map` reads a room laid out in the Tiled editor (`.tmx`, with its `.tsx` tilesets) into a `TileMap`: tile layers of `Tile` (a sprite `Frame`, animated or mirrored as Tiled has it, with its properties, so `where("solid")` finds the walls) and the `Thing`s on its object layers (spawn points, doors), placed in tiles. `draw_layer` draws a layer with any sketch, leaving out the cells in `skip` (a wall's tiles where a door stands open).
- `sketchkit.qt` (`pip install sketchkit[qt]`): `QtSketch` paints with a `QPainter` in a widget's `paintEvent`; sprites are cut from their sheet as they're drawn.
- `sketchkit.flet` (`pip install sketchkit[flet]`): `CanvasSketch` collects plain marks; a `ShapeCache` turns them into canvas shapes, reusing last frame's for unchanged marks so Flet only sends what changed (a still frame sends nothing). Pass `view` to leave out what's out of sight. A `banner` too long for one line wraps, the band growing upwards to hold it. Flet's canvas can't cut a frame from a sheet or keep pixel art crisp, so each sprite is cut, flipped and scaled to its whole pixels with Pillow, and kept (`sketchkit.flet.images`).

Sprites, in the drawing code (any back end):

```python
atlas = read_tile_list(tiles.read_text(), sheet_path)
idle = atlas.animation("knight_m_idle")
sketch.sprite(idle.at(game.seconds), hero.x, hero.y, 1, 1.75, flip=hero.facing_left)
```

On the phone:

```python
sketch = CanvasSketch(
    Fit.of(game.width, game.height, width, height, 8), palette, (0, 0, width, height)
)
draw(sketch, game)  # your drawing code, written against Sketch
shapes = cache.shapes(sketch.marks)  # None if nothing changed
if shapes is not None:
    canvas.shapes = shapes
    canvas.update()
```

Install for development: `python -m pip install -e sketchkit`. Tests: `python -m pytest sketchkit/tests`.
