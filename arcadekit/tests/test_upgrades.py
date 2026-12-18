"""Level-ups and upgrades: the pool, offers by weight, taking, climbing, choosing."""

from __future__ import annotations

import random
import unittest
from collections import Counter

from arcadekit.growth import Levels
from arcadekit.upgrades import Choice, Climb, Rarity, Upgrade, Upgrades

POOL = (
    Upgrade("belly", "Bigger belly", "+5 slime", most=3),
    Upgrade("quick", "Quick spit", "Spit faster"),
    Upgrade("heavy", "Heavy glob", "+1 damage", Rarity.RARE),
    Upgrade("split", "Split glob", "Three at once", Rarity.EPIC, needs=("heavy",)),
)


class PoolTests(unittest.TestCase):
    def test_keys_are_unique_and_needs_are_in_the_pool(self) -> None:
        with self.assertRaises(ValueError):
            Upgrades.of([Upgrade("a", "A"), Upgrade("a", "B")])
        with self.assertRaises(ValueError):
            Upgrades.of([Upgrade("a", "A", needs=("b",))])

    def test_taken_up_to_its_most_and_only_once_its_needs_are(self) -> None:
        upgrades = Upgrades.of(POOL)
        self.assertFalse(upgrades.can_take("split"), "needs a heavy glob first")
        upgrades.take("heavy")
        self.assertTrue(upgrades.can_take("split"))
        with self.assertRaises(ValueError):
            upgrades.take("heavy")
        for _ in range(3):
            self.assertEqual(upgrades.take("belly").name, "Bigger belly")
        self.assertEqual(upgrades.count("belly"), 3)
        self.assertFalse(upgrades.can_take("belly"))


class OfferTests(unittest.TestCase):
    def test_three_different_ones_that_can_be_taken(self) -> None:
        upgrades = Upgrades.of(POOL)
        for seed in range(30):
            offered = upgrades.offer(random.Random(seed))
            keys = [upgrade.key for upgrade in offered]
            self.assertEqual(len(set(keys)), 3, seed)
            self.assertNotIn("split", keys, "not yet: it needs a heavy glob")

    def test_fewer_when_the_pool_runs_dry_and_none_when_it_s_empty(self) -> None:
        upgrades = Upgrades.of(POOL[:2])
        self.assertEqual(len(upgrades.offer(random.Random(1))), 2)
        upgrades.take("quick")
        for _ in range(3):
            upgrades.take("belly")
        self.assertEqual(upgrades.offer(random.Random(1)), [])

    def test_the_same_seed_the_same_offer_and_rarer_ones_less_often(self) -> None:
        upgrades = Upgrades.of(POOL)
        self.assertEqual(upgrades.offer(random.Random(7)), upgrades.offer(random.Random(7)))
        seen: Counter[str] = Counter()
        rng = random.Random(3)
        for _ in range(2000):
            seen.update(up.key for up in upgrades.offer(rng, count=1))
        self.assertGreater(seen["belly"], seen["heavy"] * 1.4, "common over rare")
        self.assertEqual(Rarity.EPIC.weight, 10)


class ClimbTests(unittest.TestCase):
    def test_each_level_reached_is_a_level_up_once(self) -> None:
        climb = Climb(Levels(step=5, top=10))
        self.assertEqual(climb.gain(4), 0)
        self.assertEqual(climb.gain(1), 1, "level 2 at 5")
        self.assertEqual(climb.gain(10), 1, "level 3 at 15")
        self.assertEqual(climb.gain(35), 2, "levels 4 and 5 at 30 and 50")
        self.assertEqual(climb.gain(-3), 0, "experience isn't lost")
        self.assertEqual((climb.xp, climb.progress.level), (50, 5))


class ChoiceTests(unittest.TestCase):
    def test_moved_round_pointed_at_and_picked(self) -> None:
        choice = Choice(list(POOL[:3]))
        self.assertEqual(choice.picked, POOL[0])
        choice.move(-1)
        self.assertEqual(choice.picked, POOL[2], "round to the last")
        choice.move(1)
        choice.point(1)
        self.assertEqual(choice.picked, POOL[1])
        choice.point(None)
        choice.point(7)
        self.assertEqual(choice.at, 1)
        empty = Choice([])
        empty.move(1)
        self.assertIsNone(empty.picked)


if __name__ == "__main__":
    unittest.main()
