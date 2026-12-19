"""Pops: words that rise for a moment, counted in steps."""

from __future__ import annotations

import unittest

from arcadekit.core import steps
from arcadekit.pops import POP_SECONDS, Pops
from arcadekit.vector import Vec


class PopTests(unittest.TestCase):
    def test_a_pop_ages_through_its_time_then_goes(self) -> None:
        pops = Pops()
        pop = pops.add(Vec(2, 3), "Crit!", colour="amber")
        self.assertEqual((pop.words, pop.colour, pop.age), ("Crit!", "amber", 0.0))
        for _ in range(steps(POP_SECONDS) // 2):
            pops.tick()
        self.assertAlmostEqual(pop.age, 0.5, places=2)
        self.assertEqual(len(pops), 1)
        for _ in range(steps(POP_SECONDS)):
            pops.tick()
        self.assertEqual(list(pops), [])

    def test_each_lasts_its_own_time_and_clear_drops_them_all(self) -> None:
        pops = Pops()
        pops.add(Vec(), "short", seconds=0.1)
        pops.add(Vec(), "long", seconds=1.0)
        for _ in range(steps(0.1)):
            pops.tick()
        self.assertEqual([pop.words for pop in pops], ["long"])
        pops.clear()
        self.assertEqual(len(pops), 0)

    def test_even_the_shortest_shows_for_a_step(self) -> None:
        pops = Pops()
        pop = pops.add(Vec(), "blink", seconds=0.0)
        self.assertEqual(pop.lasts, 1)
        pops.tick()
        self.assertEqual(len(pops), 0)
