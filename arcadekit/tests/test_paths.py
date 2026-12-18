"""Ways round a grid: distances, stepping nearer and away, paths, and line of sight."""

from __future__ import annotations

import unittest

from arcadekit.paths import Grid, cell_of, centre, crossed
from arcadekit.vector import Vec


def grid(*rows: str, diagonal: bool = True) -> Grid:
    """A grid from rows of text: ``#`` blocked, anything else open."""
    blocked = {(x, y) for y, row in enumerate(rows) for x, mark in enumerate(row) if mark == "#"}
    return Grid.of(len(rows[0]), len(rows), blocked, diagonal=diagonal)


ROOM = grid(
    ".....",
    ".###.",
    ".....",
)


class CellTests(unittest.TestCase):
    def test_cells_and_their_middles(self) -> None:
        self.assertEqual(cell_of(Vec(2.9, 0.1)), (2, 0))
        self.assertEqual(cell_of(Vec(-0.5, 1.0)), (-1, 1))
        self.assertEqual(centre((2, 0)), Vec(2.5, 0.5))


class StepTests(unittest.TestCase):
    def test_steps_never_cut_a_corner(self) -> None:
        self.assertEqual(set(ROOM.steps((0, 0))), {(1, 0), (0, 1)}, "(1, 1) is blocked")
        self.assertEqual(set(ROOM.steps((0, 1))), {(0, 0), (0, 2)}, "no diagonal past the wall")
        self.assertEqual(ROOM.steps((2, 1)), [], "a blocked cell")
        open_room = grid("...", "...", "...")
        self.assertEqual(len(open_room.steps((1, 1))), 8)
        self.assertEqual(len(grid("...", "...", "...", diagonal=False).steps((1, 1))), 4)

    def test_distances_go_round_walls_and_are_kept(self) -> None:
        field = ROOM.distances((0, 0))
        self.assertEqual(field[(4, 2)], 6, "round the wall, no corners cut")
        self.assertNotIn((2, 1), field)
        self.assertIs(ROOM.distances((0, 0)), field, "kept")
        self.assertEqual(ROOM.distances((2, 1)), {}, "a blocked goal")

    def test_towards_and_the_path(self) -> None:
        field = ROOM.distances((0, 0))
        nearer = ROOM.towards((4, 2), (0, 0))
        assert nearer is not None
        self.assertEqual(field[nearer], field[(4, 2)] - 1, "either way round, as short")
        self.assertIsNone(ROOM.towards((0, 0), (0, 0)), "there")
        path = ROOM.path((0, 2), (4, 2))
        self.assertEqual(path, [(1, 2), (2, 2), (3, 2), (4, 2)])
        walled = grid(".#.", ".#.", ".#.")
        self.assertEqual(walled.path((0, 0), (2, 0)), [], "no way through")
        self.assertIsNone(walled.towards((0, 0), (2, 0)))

    def test_away_steps_farther_until_cornered(self) -> None:
        hall = grid(".......")
        self.assertEqual(hall.away((3, 0), (2, 0)), (4, 0))
        self.assertIsNone(hall.away((6, 0), (2, 0)), "cornered")
        self.assertIsNone(grid(".#.").away((0, 0), (2, 0)), "out of its reach")

    def test_only_so_many_fields_are_kept(self) -> None:
        wide = grid("." * 40)
        first = wide.distances((0, 0))
        for x in range(1, 40):
            wide.distances((x, 0))
        self.assertIsNot(wide.distances((0, 0)), first, "the oldest let go")


class SightTests(unittest.TestCase):
    def test_a_line_crosses_the_cells_it_passes(self) -> None:
        self.assertEqual(crossed(Vec(0.5, 0.5), Vec(3.5, 0.5)), [(0, 0), (1, 0), (2, 0), (3, 0)])
        self.assertEqual(crossed(Vec(3.5, 0.5), Vec(0.5, 0.5))[-1], (0, 0), "backwards too")
        self.assertEqual(crossed(Vec(0.5, 0.5), Vec(0.5, 0.5)), [(0, 0)])
        through_corner = crossed(Vec(0.5, 0.5), Vec(1.5, 1.5))
        self.assertEqual(set(through_corner), {(0, 0), (1, 0), (0, 1), (1, 1)})
        steep = crossed(Vec(0.2, 0.9), Vec(0.6, 3.1))
        self.assertEqual(steep, [(0, 0), (0, 1), (0, 2), (0, 3)])
        from_an_edge = crossed(Vec(2.0, 0.5), Vec(0.5, 0.5))
        self.assertEqual(from_an_edge, [(2, 0), (1, 0), (0, 0)])

    def test_walls_block_sight(self) -> None:
        self.assertTrue(ROOM.sees(Vec(0.5, 0.5), Vec(4.5, 0.5)))
        self.assertFalse(ROOM.sees(Vec(2.5, 0.5), Vec(2.5, 2.5)), "the wall between")
        self.assertFalse(ROOM.sees(Vec(0.5, 0.5), Vec(1.5, 1.5)), "into the wall")
        self.assertFalse(
            grid("#.", ".#").sees(Vec(1.5, 0.5), Vec(0.5, 1.5)), "between two corners"
        )


if __name__ == "__main__":
    unittest.main()
