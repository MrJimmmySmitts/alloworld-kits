"""Floors of rooms: a row, a grown floor, the crawl through it, and doorways."""

from __future__ import annotations

import random
import unittest

from arcadekit.floors import (
    BOSS,
    ROOM,
    START,
    TREASURE,
    Crawl,
    Floor,
    Side,
    arrival,
    doorways,
    through,
)
from arcadekit.vector import Vec


class SideTests(unittest.TestCase):
    def test_sides_face_each_other(self) -> None:
        self.assertIs(Side.LEFT.opposite, Side.RIGHT)
        self.assertIs(Side.UP.opposite, Side.DOWN)
        self.assertEqual(Side.RIGHT.beyond((2, 3)), (3, 3))
        self.assertEqual(Side.UP.beyond((2, 3)), (2, 2))


class LineTests(unittest.TestCase):
    def test_three_rooms_left_to_right(self) -> None:
        floor = Floor.line(3)
        self.assertEqual(floor.rooms, {(0, 0): START, (1, 0): ROOM, (2, 0): BOSS})
        self.assertEqual(floor.sides((1, 0)), [Side.LEFT, Side.RIGHT])
        self.assertEqual(floor.sides((0, 0)), [Side.RIGHT])
        self.assertEqual(floor.dead_ends(), [(2, 0)])
        self.assertEqual(floor.steps_from_start()[(2, 0)], 2)
        self.assertEqual(Floor.line(1).rooms, {(0, 0): START})
        with self.assertRaises(ValueError):
            Floor.line(0)


class GrownTests(unittest.TestCase):
    def test_it_branches_with_a_boss_at_the_farthest_end(self) -> None:
        for seed in range(30):
            with self.subTest(seed=seed):
                floor = Floor.grown(random.Random(seed), 10)
                self.assertEqual(len(floor.rooms), 10)
                steps = floor.steps_from_start()
                self.assertEqual(set(steps), set(floor.rooms), "every room reachable")
                kinds = list(floor.rooms.values())
                self.assertEqual(
                    (kinds.count(START), kinds.count(BOSS), kinds.count(TREASURE)), (1, 1, 1)
                )
                boss = next(cell for cell, kind in floor.rooms.items() if kind == BOSS)
                self.assertIn(boss, floor.dead_ends())
                self.assertEqual(steps[boss], max(steps[end] for end in floor.dead_ends()))

    def test_the_same_seed_the_same_floor(self) -> None:
        self.assertEqual(Floor.grown(random.Random(4), 8), Floor.grown(random.Random(4), 8))
        self.assertNotEqual(Floor.grown(random.Random(4), 8), Floor.grown(random.Random(5), 8))

    def test_small_floors_and_impossible_ones(self) -> None:
        self.assertEqual(Floor.grown(random.Random(1), 1).rooms, {(0, 0): START})
        two = Floor.grown(random.Random(1), 2)
        self.assertEqual(sorted(two.rooms.values()), [BOSS, START])
        with self.assertRaises(ValueError):
            Floor.grown(random.Random(1), 0)
        with self.assertRaises(ValueError):
            Floor.grown(random.Random(1), 5, tries=0)


class CrawlTests(unittest.TestCase):
    def test_doors_open_once_the_room_is_cleared(self) -> None:
        crawl = Crawl.of(Floor.line(3))
        self.assertEqual((crawl.here, crawl.kind, crawl.is_cleared), ((0, 0), START, False))
        self.assertEqual(crawl.doors(), {Side.RIGHT: False})
        with self.assertRaises(ValueError):
            crawl.go(Side.RIGHT)
        crawl.clear()
        self.assertEqual(crawl.doors(), {Side.RIGHT: True})
        with self.assertRaises(ValueError):
            crawl.go(Side.LEFT)
        self.assertEqual(crawl.go(Side.RIGHT), (1, 0))
        self.assertEqual(crawl.doors(), {Side.LEFT: False, Side.RIGHT: False}, "shut till cleared")
        self.assertEqual(crawl.seen, {(0, 0), (1, 0)})
        crawl.clear()
        crawl.go(Side.LEFT)
        self.assertTrue(crawl.is_cleared, "back in a cleared room")
        self.assertFalse(crawl.done)
        crawl.go(Side.RIGHT)
        crawl.go(Side.RIGHT)
        crawl.clear()
        self.assertTrue(crawl.done)

    def test_it_starts_in_a_room(self) -> None:
        with self.assertRaises(ValueError):
            Crawl(Floor.line(2), (5, 5))


class DoorwayTests(unittest.TestCase):
    def test_doors_in_the_middle_of_each_wall(self) -> None:
        doors = doorways(16, 11)
        self.assertEqual(doors[Side.LEFT].cells, {(0, 5)})
        self.assertEqual(doors[Side.RIGHT].cells, {(15, 5)})
        self.assertEqual(doors[Side.UP].cells, {(7, 0), (8, 0)})
        self.assertEqual(doors[Side.DOWN].cells, {(7, 10), (8, 10)})

    def test_coming_through_a_door_and_stepping_into_one(self) -> None:
        self.assertEqual(arrival(16, 11, Side.LEFT), Vec(1.5, 5.5))
        self.assertEqual(arrival(16, 11, Side.RIGHT), Vec(14.5, 5.5))
        self.assertEqual(arrival(16, 11, Side.UP), Vec(8.0, 1.5))
        self.assertEqual(arrival(16, 11, Side.DOWN), Vec(8.0, 9.5))
        doors = doorways(16, 11)
        self.assertIs(through(Vec(15.2, 5.5), doors), Side.RIGHT)
        self.assertIsNone(through(Vec(14.9, 5.5), doors))
        self.assertIsNone(through(Vec(15.2, 5.5), {Side.LEFT: doors[Side.LEFT]}), "no door there")


if __name__ == "__main__":
    unittest.main()
