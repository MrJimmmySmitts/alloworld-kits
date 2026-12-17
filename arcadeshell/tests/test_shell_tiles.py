"""Tests for a game's drawing spread over canvases a tile each (Flet)."""

from __future__ import annotations

import unittest
from typing import Any
from unittest import mock

try:
    import flet as ft
    import flet.canvas as cv
except ImportError:  # the Flet back end is optional
    ft = None  # type: ignore[assignment]  # (the tests skip)

TILE = 100.0
EVERYWHERE = (-1e9, -1e9, 1e9, 1e9)


def box(left: float, top: float, size: float = 10.0, colour: str = "#00FF00") -> Any:
    """Return a square mark at (``left``, ``top``)."""
    return ("rect", float(left), float(top), size, size, 0.0, colour, None)


def drawn(canvas: Any) -> list[tuple[float, float]]:
    """Return where each shape on ``canvas`` is."""
    return [(shape.x, shape.y) for shape in canvas.shapes]


@unittest.skipIf(ft is None, "Flet isn't installed")
class TilesTests(unittest.TestCase):
    def tiles(self, marks: list[Any]) -> Any:
        from arcadeshell.flet.tiles import Tiles

        tiles = Tiles()
        tiles.show(marks, TILE, EVERYWHERE)
        return tiles

    def test_each_mark_goes_on_the_tile_its_middle_is_in(self) -> None:
        tiles = self.tiles([box(5, 5), box(20, 30), box(150, 5), box(95, 5)])
        shown = sorted(drawn(canvas) for canvas in tiles.canvases() if canvas.shapes)
        self.assertEqual(shown, [[(5.0, 5.0), (20.0, 30.0)], [(150.0, 5.0), (95.0, 5.0)]])

    def test_a_change_updates_only_its_tile(self) -> None:
        marks = [box(5, 5), box(150, 5), box(5, 150)]
        tiles = self.tiles(marks)
        changed, added = tiles.show([box(5, 5), box(150, 5, colour="#FF0000"), box(5, 150)], TILE)
        self.assertEqual([drawn(canvas) for canvas in changed], [[(150.0, 5.0)]])
        self.assertFalse(added, "no new canvas")
        again = [box(5, 5), box(150, 5, colour="#FF0000"), box(5, 150)]
        self.assertEqual(tiles.show(again, TILE), ([], False), "as last time: nothing")

    def test_a_mark_bigger_than_a_tile_goes_below_or_above(self) -> None:
        under = ("rect", 0.0, 0.0, 500.0, 500.0, 0.0, "#000000", None)
        over = ("line", 0.0, 0.0, 400.0, 0.0, "#FFFFFF", 2.0)
        tiles = self.tiles([under, box(5, 5), over])
        canvases = tiles.canvases()
        self.assertEqual(len(canvases[0].shapes), 1)
        self.assertEqual(canvases[0].shapes[0].width, 500.0, "drawn first: below the tiles")
        self.assertEqual(len(canvases[-1].shapes), 1)
        line = canvases[-1].shapes[0]
        self.assertEqual(line.x2 - line.x1, 400.0, "drawn last: above them")

    def test_a_mark_past_the_games_edge_is_not_cut_off(self) -> None:
        from arcadeshell.flet.tiles import BLEED

        rim = ("rect", -20.0, -20.0, 540.0, 540.0, 20.0, "#AA8800", None)
        over = ("line", -30.0, 50.0, 400.0, 50.0, "#FFFFFF", 2.0)
        tiles = self.tiles([rim, box(5, 5), over])
        self.assertEqual(tiles.control.clip_behavior, ft.ClipBehavior.NONE, "no clip")
        for canvas in (tiles.canvases()[0], tiles.canvases()[-1]):
            reach = (canvas.left, canvas.top, canvas.right, canvas.bottom)
            self.assertEqual(reach, (-BLEED,) * 4, "a canvas clips at its own size")
        self.assertEqual(drawn(tiles.canvases()[0]), [(BLEED - 20, BLEED - 20)])
        line = tiles.canvases()[-1].shapes[0]
        self.assertEqual((line.x1, line.y1, line.x2), (BLEED - 30, BLEED + 50, BLEED + 400))
        tile = next(canvas for canvas in tiles.canvases()[1:-1] if canvas.shapes)
        self.assertEqual(drawn(tile), [(5.0, 5.0)], "a tile's marks are where they were")

    def test_a_small_mark_past_the_top_or_left_edge_goes_under_the_tiles(self) -> None:
        from arcadeshell.flet.tiles import BLEED

        rim = ("rect", -10.0, -10.0, 100.0, 100.0, 10.0, "#AA8800", None)  # (a tiny game's)
        tiles = self.tiles([rim, box(5, 5)])
        self.assertEqual(drawn(tiles.canvases()[0]), [(BLEED - 10, BLEED - 10)], "not in a tile")

    def test_what_is_drawn_after_a_mark_over_the_tiles_stays_over_it(self) -> None:
        card = ("rect", 0.0, 0.0, 400.0, 200.0, 8.0, "#222222", None)  # (bigger than a tile)
        words = ("text", 50.0, 50.0, "Tap here", 16.0, "#FFFFFF", False)
        tiles = self.tiles([box(5, 5), card, words])
        above = tiles.canvases()[-1]
        self.assertEqual([type(shape).__name__ for shape in above.shapes], ["Rect", "Text"],
                         "the card's words over the card, as drawn")  # fmt: skip

    def test_without_a_size_it_is_all_one_tile(self) -> None:
        from arcadeshell.flet.tiles import Tiles

        tiles = Tiles()
        marks = [box(5, 5), box(500, 5), ("rect", 0.0, 0.0, 900.0, 900.0, 0.0, "#000", None)]
        tiles.show(marks, None)
        self.assertEqual([len(canvas.shapes) for canvas in tiles.canvases()], [0, 3, 0])

    def test_a_tile_out_of_sight_waits_and_one_in_sight_does_not(self) -> None:
        tiles = self.tiles([box(5, 5), box(505, 5)])
        seen = (0.0, 0.0, 100.0, 100.0)
        changed, _ = tiles.show([box(5, 5, colour="#F00"), box(505, 5, colour="#F00")], TILE, seen)
        self.assertEqual([drawn(canvas) for canvas in changed], [[(5.0, 5.0)]], "in sight: now")
        later = tiles.catch_up(seen)
        self.assertEqual([drawn(canvas) for canvas in later], [[(505.0, 5.0)]], "a frame later")
        self.assertEqual(tiles.catch_up(seen), [], "caught up")

    def test_a_waiting_tile_that_comes_into_sight_is_drawn_at_once(self) -> None:
        tiles = self.tiles([box(100 * n + 5, 5) for n in range(20)])
        moved = [box(100 * n + 5, 5, colour="#F00") for n in range(20)]
        tiles.show(moved, TILE, (0.0, 0.0, 100.0, 100.0))
        later = tiles.catch_up((1500.0, 0.0, 1600.0, 100.0), more=0)
        self.assertEqual([drawn(canvas) for canvas in later], [[(1505.0, 5.0)]])

    def test_a_tile_gone_out_of_sight_lends_its_canvas_to_one_coming_in(self) -> None:
        tiles = self.tiles([box(5, 5), box(105, 5)])
        count = len(tiles.canvases())
        changed, added = tiles.show([box(105, 5), box(205, 5)], TILE)
        self.assertFalse(added)
        self.assertEqual(len(tiles.canvases()), count)
        self.assertEqual([drawn(canvas) for canvas in changed], [[(205.0, 5.0)]])
        self.assertEqual(
            sorted(drawn(canvas) for canvas in tiles.canvases() if canvas.shapes),
            [[(105.0, 5.0)], [(205.0, 5.0)]],
            "and nothing is left where it was",
        )

    def test_moving_them_sends_their_place_but_not_their_shapes(self) -> None:
        import msgpack
        from flet.controls.base_control import BaseControl
        from flet.controls.object_patch import ObjectPatch
        from flet.messaging.protocol import configure_encode_object_for_msgpack

        encode = configure_encode_object_for_msgpack(BaseControl)
        tiles = self.tiles([box(10 * n, 10 * n) for n in range(100)])
        holder = ft.Container(ft.Stack([tiles.control]))
        first = msgpack.packb(holder, default=encode)  # (as the page first sends it)
        tiles.control.left = 25
        with mock.patch.object(cv.Rect, "_before_update_safe") as visited:  # (each it compares)
            patch, _, _ = ObjectPatch.from_diff(holder, holder, control_cls=BaseControl)
        sent = msgpack.packb(patch.to_message(), default=encode)
        self.assertIn(b"left", sent)
        self.assertLess(len(sent), len(first) / 20)
        self.assertEqual(visited.call_count, 0, "Flet didn't compare the shapes")


if __name__ == "__main__":
    unittest.main()
