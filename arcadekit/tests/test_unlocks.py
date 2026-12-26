"""Tests for what opens as a level rises."""

from __future__ import annotations

import unittest

from arcadekit.unlocks import Unlock, Unlocks

STARS, SUN, MOON = Unlock("stars", "Stars"), Unlock("sun", "Sun", 4), Unlock("moon", "Moon", 2)
BACKS = Unlocks("card back", (STARS, SUN, MOON))


class UnlocksTests(unittest.TestCase):
    def test_they_open_by_level(self) -> None:
        self.assertEqual(BACKS.open(0), (STARS,))
        self.assertEqual(BACKS.open(2), (STARS, MOON))
        self.assertEqual(BACKS.open(4), (STARS, SUN, MOON))

    def test_only_an_open_one_can_be_picked(self) -> None:
        self.assertEqual(BACKS.picked("moon", 2), MOON)
        self.assertEqual(BACKS.picked("sun", 2), STARS)
        self.assertEqual(BACKS.picked("nothing", 9), STARS)

    def test_the_next_is_the_lowest_shut_and_after_goes_round(self) -> None:
        self.assertEqual([BACKS.next_at(level) for level in (0, 1, 2, 4)], [MOON, MOON, SUN, None])
        self.assertEqual([BACKS.after(key, 2) for key in ("stars", "moon")], [MOON, STARS])
        self.assertEqual(BACKS.after("sun", 2), MOON, "one that isn't open counts as the first")

    def test_a_rise_opens_those_on_the_way(self) -> None:
        self.assertEqual(BACKS.opened(1, 4), (SUN, MOON))
        self.assertEqual(BACKS.opened(2, 4), (SUN,))
        self.assertEqual(BACKS.opened(0, 1), ())
        self.assertEqual(BACKS.opened(4, 4), ())

    def test_the_first_must_be_open(self) -> None:
        for each in ((), (SUN, STARS)):
            with self.assertRaisesRegex(ValueError, "card back"):
                Unlocks("card back", each)


if __name__ == "__main__":
    unittest.main()
