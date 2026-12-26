"""Tests for what's dragged: where it is, and what it's dropped on; and for splitting a box."""

from __future__ import annotations

import unittest

from arcadekit.vector import Vec
from hudkit.carrying import Carried, landing
from hudkit.place import Box

LEFT, RIGHT, FAR = Box(0, 0, 10, 10), Box(12, 0, 10, 10), Box(50, 50, 10, 10)
PLACES = (("left", LEFT), ("right", RIGHT), ("far", FAR))


class CarryingTests(unittest.TestCase):
    def test_it_is_held_where_it_was_picked_up(self) -> None:
        self.assertEqual(Carried("card", Vec(2, 3)).corner(Vec(10, 10)), Vec(8, 7))

    def test_it_lands_on_what_it_covers_most(self) -> None:
        self.assertEqual(landing(Box(4, 2, 10, 10), PLACES, lambda _: True), "left")
        self.assertEqual(landing(Box(8, 2, 10, 10), PLACES, lambda _: True), "right")
        self.assertEqual(landing(Box(6, 0, 10, 10), PLACES, lambda _: True), "left", "level")

    def test_of_those_that_take_it(self) -> None:
        self.assertEqual(landing(Box(4, 2, 10, 10), PLACES, lambda p: p != "left"), "right")
        self.assertIsNone(landing(Box(4, 2, 10, 10), PLACES, lambda p: p == "far"))
        self.assertIsNone(landing(Box(22, 0, 10, 10), PLACES, lambda _: True), "only touching")


class SplitTests(unittest.TestCase):
    def test_boxes_share_what_they_both_cover(self) -> None:
        self.assertEqual(LEFT.shared(Box(6, 7, 10, 10)), 12)
        self.assertEqual(LEFT.shared(Box(2, 3, 4, 5)), 20, "all of a smaller one")
        self.assertEqual((LEFT.shared(RIGHT), LEFT.shared(Box(0, 10, 10, 5))), (0, 0))

    def test_a_box_splits_across_and_down(self) -> None:
        box = Box(1, 2, 20, 8)
        self.assertEqual(box.across(3, 1), (Box(1, 2, 6, 8), Box(8, 2, 6, 8), Box(15, 2, 6, 8)))
        self.assertEqual(box.down(2, 2), (Box(1, 2, 20, 3), Box(1, 7, 20, 3)))
        self.assertEqual(box.across(1), (box,))


if __name__ == "__main__":
    unittest.main()
