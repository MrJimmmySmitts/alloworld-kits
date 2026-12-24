"""Tests for tags, and what gives a thing more."""

from __future__ import annotations

import unittest

from arcadekit.tags import Gain, gained


class TagTests(unittest.TestCase):
    """What gains add."""

    def test_a_gain_is_for_what_has_all_its_tags(self) -> None:
        gain = Gain(("ranged", "fire"), ("burns",))
        self.assertTrue(gain.suits(("fire", "ranged", "area")))
        self.assertFalse(gain.suits(("fire",)))
        self.assertTrue(Gain((), ("all",)).suits(()))

    def test_what_is_gained_comes_after_its_own_once_each(self) -> None:
        burns = Gain(("fire",), ("burns", "fire"))
        self.assertEqual(gained(("fire",), [burns, burns]), ("fire", "burns"))
        self.assertEqual(gained(("ice",), [burns]), ("ice",))

    def test_a_gain_goes_by_its_own_tags_so_order_never_matters(self) -> None:
        first, then = Gain(("a",), ("b",)), Gain(("b",), ("c",))
        self.assertEqual(gained(("a",), [first, then]), ("a", "b"))
        self.assertEqual(gained(("a",), [then, first]), ("a", "b"))


if __name__ == "__main__":
    unittest.main()
