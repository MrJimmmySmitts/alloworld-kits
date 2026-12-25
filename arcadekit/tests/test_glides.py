"""Tests for glides: seen on the way to where something already is."""

from __future__ import annotations

import unittest
from collections.abc import Hashable

from arcadekit.effects import Effects
from arcadekit.glides import Glide, eased, gliding
from arcadekit.vector import Vec


class GlideTests(unittest.TestCase):
    def test_it_sets_off_quickly_and_settles_where_it_is(self) -> None:
        seen: Effects[Hashable] = Effects()
        seen.replace(Glide(4, "card", Vec(0, 10)))
        glide = seen.get(gliding("card"))
        assert isinstance(glide, Glide)
        ways = []
        while seen.on(gliding("card")):
            ways.append(glide.at(Vec(64, 10)))
            seen.tick()
        self.assertEqual(ways, [Vec(0, 10), Vec(37, 10), Vec(56, 10), Vec(63, 10)])
        self.assertEqual(glide.at(Vec(64, 10)), Vec(64, 10), "there")

    def test_a_thing_has_one_at_most_and_others_their_own(self) -> None:
        seen: Effects[Hashable] = Effects()
        for thing, start in (("a", 1), ("b", 2), ("a", 3)):
            seen.replace(Glide(5, thing, Vec(start, 0)))
        self.assertEqual(len(seen.left), 2)
        glide = seen.get(gliding("a"))
        assert isinstance(glide, Glide)
        self.assertEqual(glide.start, Vec(3, 0))

    def test_easing_stays_between_the_ends(self) -> None:
        self.assertEqual([eased(gone) for gone in (-1, 0, 0.5, 1, 2)], [0, 0, 0.875, 1, 1])


if __name__ == "__main__":
    unittest.main()
