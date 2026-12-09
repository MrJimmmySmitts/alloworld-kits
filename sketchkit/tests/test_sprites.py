"""Tests for sketchkit.sprites: frames, animations, and reading what art tools export."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sketchkit.sprites import Animation, Atlas, Frame, grid, read_atlas_json, read_tile_list

A = Frame("sheet.png", 0, 0, 16, 16)
B = Frame("sheet.png", 16, 0, 16, 16)
C = Frame("sheet.png", 32, 0, 16, 16)


class AnimationTests(unittest.TestCase):
    def test_each_frame_shows_for_its_time_and_it_loops(self) -> None:
        walk = Animation((A, B, C), (0.1, 0.2, 0.1))
        self.assertEqual(walk.length, 0.4)
        found = [walk.at(t) for t in (0.0, 0.05, 0.1, 0.29, 0.3, 0.41, -1.0)]
        self.assertEqual(found, [A, A, B, B, C, A, A])
        self.assertFalse(walk.done(10.0), "a loop never ends")

    def test_one_that_doesnt_loop_stops_on_its_last_frame(self) -> None:
        swing = Animation.even((A, B), 0.1, loop=False)
        self.assertEqual([swing.at(t) for t in (0.15, 0.2, 5.0)], [B, B, B])
        self.assertFalse(swing.done(0.19))
        self.assertTrue(swing.done(0.2))

    def test_it_needs_a_time_above_0_for_each_frame(self) -> None:
        with self.assertRaises(ValueError):
            Animation((A, B), (0.1,))
        with self.assertRaises(ValueError):
            Animation((), ())
        with self.assertRaises(ValueError):
            Animation((A,), (0.0,))


class GridTests(unittest.TestCase):
    def test_cells_row_by_row(self) -> None:
        frames = grid(Path("art") / "hero.png", 16, 24, columns=3, rows=2)
        self.assertEqual(len(frames), 6)
        self.assertEqual(frames[0], Frame("art/hero.png", 0, 0, 16, 24))
        self.assertEqual(frames[4], Frame("art/hero.png", 16, 24, 16, 24))
        self.assertEqual(len(grid("hero.png", 16, 16, 4, 4, count=13)), 13)


class AtlasJsonTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, data: object) -> Path:
        path = self.folder / "hero.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def entry(self, x: int, duration: int) -> dict[str, object]:
        return {"frame": {"x": x, "y": 0, "w": 16, "h": 16}, "duration": duration}

    def test_asepriteʼs_table_layout_with_tags(self) -> None:
        path = self.write({
            "frames": {
                "hero 0.aseprite": self.entry(0, 100),
                "hero 1.aseprite": self.entry(16, 200),
                "hero 2.aseprite": self.entry(32, 100),
            },
            "meta": {"image": "hero.png", "frameTags": [
                {"name": "walk", "from": 0, "to": 2, "direction": "forward"},
                {"name": "back", "from": 0, "to": 1, "direction": "reverse"},
                {"name": "bob", "from": 0, "to": 2, "direction": "pingpong"},
            ]},
        })  # fmt: skip
        atlas = read_atlas_json(path)
        sheet = (self.folder / "hero.png").as_posix()
        self.assertEqual(atlas.frame("hero 1"), Frame(sheet, 16, 0, 16, 16))
        walk = atlas.animation("walk")
        self.assertEqual([f.x for f in walk.frames], [0, 16, 32])
        self.assertEqual(walk.seconds, (0.1, 0.2, 0.1))
        self.assertEqual([f.x for f in atlas.animation("back").frames], [16, 0])
        self.assertEqual([f.x for f in atlas.animation("bob").frames], [0, 16, 32, 16])

    def test_texturepackerʼs_list_layout_without_durations(self) -> None:
        path = self.write({
            "frames": [
                {"filename": "slime.png", "frame": {"x": 0, "y": 8, "w": 8, "h": 8}},
            ],
            "meta": {"image": "slimes.png"},
        })  # fmt: skip
        atlas = read_atlas_json(path)
        self.assertEqual(atlas.frame("slime").y, 8)
        self.assertEqual(atlas.animations, {})

    def test_anything_else_is_refused(self) -> None:
        cases: list[object] = [{}, {"frames": [], "meta": {}}]
        cases.append({"frames": [{"frame": 1}], "meta": {"image": "x"}})
        for data in cases:
            with self.subTest(data=data), self.assertRaises(ValueError):
                read_atlas_json(self.write(data))
        (self.folder / "hero.json").write_text("not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            read_atlas_json(self.folder / "hero.json")


class TileListTests(unittest.TestCase):
    LIST = """
floor_1 16 64 16 16
knight_m_idle_anim 128 68 16 28 4
"""

    def test_frames_and_animations_side_by_side(self) -> None:
        atlas = read_tile_list(self.LIST, Path("tiles") / "dungeon.png", seconds=0.15)
        self.assertEqual(atlas.frame("floor_1"), Frame("tiles/dungeon.png", 16, 64, 16, 16))
        idle = atlas.animation("knight_m_idle")
        self.assertIs(idle, atlas.animation("knight_m_idle_anim"))
        self.assertEqual([f.x for f in idle.frames], [128, 144, 160, 176])
        self.assertEqual(idle.seconds, (0.15,) * 4)
        self.assertEqual(atlas.frame("knight_m_idle_anim_f2").x, 160)
        self.assertEqual(atlas.frame("knight_m_idle_anim").x, 128, "its first frame")

    def test_a_line_that_isnt_a_place_is_refused(self) -> None:
        for line in ("floor 1 2 3", "floor a b c d", "floor 1 2 3 4 5 6"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                read_tile_list(line, "dungeon.png")

    def test_atlases_merge(self) -> None:
        one = Atlas({"a": A}, {"walk": Animation.even((A, B))})
        two = Atlas({"a": C, "b": B})
        merged = one.merged(two)
        self.assertEqual((merged.frame("a"), merged.frame("b")), (C, B))
        self.assertIn("walk", merged.animations)


if __name__ == "__main__":
    unittest.main()
