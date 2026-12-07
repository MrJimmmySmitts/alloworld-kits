"""Tests for raising stats in turn with a level."""

from __future__ import annotations

import unittest

from arcadekit.growth import raise_in_turn

ORDER = ("a", "b", "c")
MOST = {"a": 2, "b": 1, "c": 2}


class GrowthTests(unittest.TestCase):
    def test_level_one_and_below_are_plain(self) -> None:
        for level in (-3, 0, 1):
            self.assertEqual(raise_in_turn(level, ORDER, MOST), {"a": 0, "b": 0, "c": 0})

    def test_each_level_raises_the_next_stat_in_turn(self) -> None:
        self.assertEqual(raise_in_turn(2, ORDER, MOST), {"a": 1, "b": 0, "c": 0})
        self.assertEqual(raise_in_turn(4, ORDER, MOST), {"a": 1, "b": 1, "c": 1})

    def test_a_stat_at_its_most_is_skipped_and_it_stops_when_all_are(self) -> None:
        self.assertEqual(raise_in_turn(6, ORDER, MOST), {"a": 2, "b": 1, "c": 2})
        self.assertEqual(raise_in_turn(99, ORDER, MOST), {"a": 2, "b": 1, "c": 2})


if __name__ == "__main__":
    unittest.main()
