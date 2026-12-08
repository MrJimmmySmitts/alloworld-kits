"""Tests for raising stats in turn with a level."""

from __future__ import annotations

import unittest

from arcadekit.growth import Levels, Progress, raise_in_turn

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


class LevelsTests(unittest.TestCase):
    """The curve every game used before it came here: Expeditions' step 2, The Forge's 10."""

    def test_each_level_takes_a_step_more_than_the_last(self) -> None:
        levels = Levels(step=2, top=10)
        self.assertEqual([levels.xp_for(n) for n in range(6)], [0, 0, 2, 6, 12, 20])
        self.assertEqual(levels.xp_for(50), levels.xp_for(10), "no further than the top")

    def test_the_level_experience_reaches(self) -> None:
        levels = Levels(step=10, top=4)
        self.assertEqual([levels.level_for(xp) for xp in (0, 9, 10, 29, 30, 60, 10**9)],
                         [1, 1, 2, 2, 3, 4, 4])  # fmt: skip

    def test_progress_into_the_next_level_and_at_the_top(self) -> None:
        levels = Levels(step=2, top=3)
        self.assertEqual(Progress(levels, 3).level, 2)
        self.assertEqual(Progress(levels, 3).into, (1, 4))
        self.assertFalse(Progress(levels, 3).top)
        self.assertTrue(Progress(levels, 6).top)
        self.assertEqual(Progress(levels, 6).into, (0, 0))


if __name__ == "__main__":
    unittest.main()
