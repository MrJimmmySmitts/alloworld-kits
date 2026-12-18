"""Tests for Tiled maps (sketchkit[tiled]), read from the little map in ``maps``."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from sketchkit.sprites import Frame

MAPS = Path(__file__).parent / "maps"
SHEET = str(MAPS / "dungeon.png")


class Recorder:
    """A sketch that notes each sprite drawn: (frame, x, y, width, height, flip)."""

    def __init__(self) -> None:
        self.sprites: list[tuple[Frame, float, float, float, float, bool]] = []
        self.smoothed: list[bool] = []

    def sprite(
        self,
        frame: Frame,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        flip: bool = False,
        smooth: bool = False,
    ) -> None:
        self.sprites.append((frame, x, y, width, height, flip))
        self.smoothed.append(smooth)


@unittest.skipIf(importlib.util.find_spec("pytmx") is None, "pytmx isn't installed")
class TiledTests(unittest.TestCase):
    def setUp(self) -> None:
        from sketchkit.tiled import read_map

        self.map = read_map(MAPS / "room.tmx")

    def test_the_map_its_size_and_properties(self) -> None:
        room = self.map
        self.assertEqual(
            (room.width, room.height, room.tile_width, room.tile_height), (3, 2, 16, 16)
        )
        self.assertEqual(room.properties["music"], "crypt")
        self.assertEqual(
            [layer.name for layer in room.layers], ["floor", "walls"], "groups opened"
        )

    def test_tiles_are_pieces_of_their_sheet(self) -> None:
        floor = self.map.layer("floor")
        first, second, third = floor.rows[0]
        assert first is not None and second is not None and third is not None
        self.assertEqual(first.frame, Frame(SHEET, 0, 0, 16, 16))
        self.assertEqual(third.frame, Frame(SHEET, 32, 0, 16, 16))
        self.assertIsNone(floor.rows[1][1], "an empty cell")
        self.assertIs(floor.rows[1][0], first, "a tile is made once and shared")

    def test_a_flipped_tile_is_mirrored(self) -> None:
        flipped = self.map.layer("floor").rows[1][2]
        assert flipped is not None
        self.assertTrue(flipped.flip)
        self.assertEqual(flipped.frame, Frame(SHEET, 0, 0, 16, 16))

    def test_an_animated_tile_plays_its_frames(self) -> None:
        tile = self.map.layer("floor").rows[0][1]
        assert tile is not None and tile.animation is not None
        self.assertEqual(tile.animation.seconds, (0.1, 0.3))
        self.assertEqual(tile.frame_at(0.05), Frame(SHEET, 16, 0, 16, 16))
        self.assertEqual(tile.frame_at(0.2), Frame(SHEET, 16, 16, 16, 16))
        self.assertEqual(tile.frame_at(0.45), Frame(SHEET, 16, 0, 16, 16), "and loops")

    def test_tile_properties_say_where_the_walls_are(self) -> None:
        self.assertEqual(self.map.layer("floor").where("solid"), [(1, 0), (2, 0)])
        self.assertEqual(self.map.layer("walls").where("solid"), [(0, 0), (1, 0), (2, 0)])
        self.assertEqual(self.map.layer("floor").where("lava"), [])

    def test_things_are_placed_in_tiles(self) -> None:
        hero, door = self.map.things
        self.assertEqual((hero.name, hero.kind, hero.layer), ("hero", "start", "spawns"))
        self.assertEqual((hero.x, hero.y, hero.width), (1.0, 0.5, 0.0))
        self.assertEqual((door.x, door.y, door.width, door.height), (2.0, 0.0, 1.0, 2.0))
        self.assertEqual(door.properties["to"], "crypt-2")
        self.assertEqual(self.map.of_kind("door"), [door])
        self.assertEqual(self.map.things_in("spawns"), [hero, door])

    def test_a_layer_is_drawn_tile_by_tile(self) -> None:
        from sketchkit.tiled import draw_layer

        sketch = Recorder()
        draw_layer(sketch, self.map.layer("floor"), 0.2, left=1.0, unit=2.0)  # type: ignore[arg-type]
        places = [(x, y, flip) for _frame, x, y, _w, _h, flip in sketch.sprites]
        self.assertEqual(places, [(1.0, 0.0, False), (3.0, 0.0, False), (5.0, 0.0, False),
                                  (1.0, 2.0, False), (5.0, 2.0, True)])  # fmt: skip
        self.assertEqual(sketch.sprites[1][0], Frame(SHEET, 16, 16, 16, 16), "0.2 s in")
        self.assertEqual({(w, h) for _f, _x, _y, w, h, _flip in sketch.sprites}, {(2.0, 2.0)})
        self.assertEqual(set(sketch.smoothed), {False}, "crisp unless asked")
        draw_layer(sketch, self.map.layer("walls"), smooth=True)  # type: ignore[arg-type]
        self.assertEqual(sketch.smoothed[-3:], [True] * 3)

    def test_cells_can_be_left_out(self) -> None:
        from sketchkit.tiled import draw_layer

        sketch = Recorder()
        draw_layer(sketch, self.map.layer("floor"), skip={(1, 0), (2, 1)})  # type: ignore[arg-type]
        places = [(x, y) for _frame, x, y, _w, _h, _flip in sketch.sprites]
        self.assertEqual(places, [(0.0, 0.0), (2.0, 0.0), (0.0, 1.0)])

    def test_a_missing_or_broken_map_or_unknown_layer_is_refused(self) -> None:
        from sketchkit.tiled import read_map

        with self.assertRaises(KeyError):
            self.map.layer("roof")
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                read_map(Path(folder) / "none.tmx")
            broken = Path(folder) / "broken.tmx"
            broken.write_text("<map", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_map(broken)

    def test_a_tile_turned_upside_down_is_refused(self) -> None:
        from sketchkit.tiled import read_map

        text = (MAPS / "room.tmx").read_text(encoding="utf-8").replace("2147483649", "1073741825")
        upside_down = MAPS / "upside-down.tmx"  # (beside the tileset it uses)
        upside_down.write_text(text, encoding="utf-8")
        try:
            with self.assertRaises(ValueError):
                read_map(upside_down)
        finally:
            upside_down.unlink()


if __name__ == "__main__":
    unittest.main()
