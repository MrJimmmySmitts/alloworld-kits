"""Drops and pickups: what the fallen leave, and picking it up."""

from __future__ import annotations

import random
import unittest
from collections import Counter

from arcadekit.loot import REACH, Drops, Pickup, Slots, gather
from arcadekit.vector import Vec


class DropsTests(unittest.TestCase):
    def test_it_drops_at_its_chance_by_weight(self) -> None:
        drops = Drops(0.5, {"fire": 3, "ice": 1})
        rng = random.Random(1)
        rolled = Counter(drops.roll(rng) for _ in range(4000))
        self.assertAlmostEqual(rolled[None] / 4000, 0.5, delta=0.03)
        self.assertAlmostEqual(rolled["fire"] / (rolled["fire"] + rolled["ice"]), 0.75, delta=0.03)

    def test_the_same_seed_drops_the_same(self) -> None:
        drops = Drops(0.3, {"a": 1, "b": 1, "c": 1})
        first = [drops.roll(random.Random(7)) for _ in range(1)]
        rng_a, rng_b = random.Random(7), random.Random(7)
        self.assertEqual(
            [drops.roll(rng_a) for _ in range(50)], [drops.roll(rng_b) for _ in range(50)]
        )
        self.assertEqual(first, [Drops(0.3, {"c": 1, "b": 1, "a": 1}).roll(random.Random(7))])

    def test_surely_always_drops_and_an_empty_table_never(self) -> None:
        rng = random.Random(3)
        sure = Drops(0.1, {"gem": 1}).surely()
        self.assertEqual({sure.roll(rng) for _ in range(50)}, {"gem"})
        self.assertIsNone(Drops(1.0, {}).roll(rng))
        self.assertIsNone(Drops(1.0, {"gem": 0}).roll(rng))


class SlotsTests(unittest.TestCase):
    def test_it_fills_up_then_refuses(self) -> None:
        slots = Slots(2)
        self.assertTrue(slots.add("fire"))
        self.assertTrue(slots.add("fire"))
        self.assertTrue(slots.full)
        self.assertFalse(slots.add("ice"))
        self.assertEqual(
            (slots.held, slots.count("fire"), slots.count("ice")), (["fire", "fire"], 2, 0)
        )

    def test_a_swap_lets_one_go_for_the_new(self) -> None:
        slots = Slots(2, ["fire", "ice"])
        self.assertEqual(slots.swap(0, "sharp"), "fire")
        self.assertEqual(slots.held, ["sharp", "ice"])
        with self.assertRaises(IndexError):
            slots.swap(2, "fire")

    def test_it_grows_and_shrinks_letting_go_of_the_last(self) -> None:
        slots = Slots(2, ["fire", "ice"])
        self.assertEqual(slots.resize(3), [])
        self.assertFalse(slots.full)
        slots.add("sharp")
        self.assertEqual(slots.resize(1), ["ice", "sharp"])
        self.assertEqual((slots.size, slots.held), (1, ["fire"]))
        self.assertEqual(slots.resize(-2), ["fire"])
        self.assertEqual(slots.size, 0)


class GatherTests(unittest.TestCase):
    def test_what_is_within_reach_is_picked_up(self) -> None:
        near = Pickup(Vec(1, 1 + REACH), "gem")
        far = Pickup(Vec(1, 2 + REACH), "gem", 3)
        taken, left = gather(Vec(1, 1), [near, far])
        self.assertEqual((taken, left), ([near], [far]))
        taken, left = gather(Vec(1, 1), [far], reach=2.0)
        self.assertEqual((taken, left), ([far], []))
