"""Tests for flashes, seen for a moment."""

from __future__ import annotations

import unittest

from arcadekit.flashes import FLASH_SECONDS, Flashes
from arcadekit.vector import Vec


class FlashTests(unittest.TestCase):
    def test_each_lasts_its_time_and_goes(self) -> None:
        flashes = Flashes()
        bolt = flashes.add("bolt", Vec(1, 2), Vec(3, 4), size=2.0, seconds=4 / 120)
        flashes.add("splat", Vec(5, 6), seconds=2 / 120)
        self.assertEqual((bolt.points, bolt.size, bolt.age), ((Vec(1, 2), Vec(3, 4)), 2.0, 0.0))
        flashes.tick()
        self.assertEqual([flash.age for flash in flashes], [0.25, 0.5])
        flashes.tick()
        self.assertEqual([flash.look for flash in flashes], ["bolt"])
        flashes.clear()
        self.assertEqual(len(flashes), 0)

    def test_even_the_shortest_is_seen(self) -> None:
        flashes = Flashes()
        self.assertEqual(flashes.add("blink", Vec(), seconds=0.0).lasts, 1)
        self.assertEqual(flashes.add("usual", Vec()).lasts, round(FLASH_SECONDS * 120))


if __name__ == "__main__":
    unittest.main()
