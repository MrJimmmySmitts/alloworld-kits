"""Walls made up by chance."""

import unittest
from random import Random

from ballkit.blocks import Kind
from ballkit.making import Gap, Recipe, Run, made

STONE, GOLD, STEEL = Kind("s", "Stone"), Kind("g", "Gold"), Kind("#", "Steel", health=None)


class MakingTests(unittest.TestCase):
    def test_the_same_seed_makes_the_same_wall(self) -> None:
        recipe = Recipe(4, STONE, ((GOLD, 0.3),), Run(STEEL, 0.5, 2, 3), Gap(0.5, 2))
        walls = [made(recipe, 10, Random(seed)) for seed in (1, 1, 2)]
        self.assertEqual(walls[0], walls[1])
        self.assertNotEqual(walls[0], walls[2])
        self.assertEqual([len(row) for row in walls[0]], [10] * 4)

    def test_plain_with_no_chances(self) -> None:
        self.assertEqual(made(Recipe(2, STONE), 3, Random(1)), ("sss", "sss"))

    def test_kinds_fall_as_often_as_their_chance(self) -> None:
        recipe = Recipe(100, STONE, ((GOLD, 0.2), (STEEL, 0.5)))
        marks = "".join(made(recipe, 100, Random(1)))
        for mark, chance in (("g", 0.2), ("#", 0.5), ("s", 0.3)):
            self.assertAlmostEqual(marks.count(mark) / len(marks), chance, delta=0.02)

    def test_a_run_is_one_a_row_of_its_lengths_and_never_on_top(self) -> None:
        rows = made(Recipe(300, STONE, run=Run(STEEL, 1.0, 2, 4)), 6, Random(1))
        self.assertEqual(rows[0], "ssssss")
        lengths = {row.count("#") for row in rows[1:]}
        self.assertEqual(lengths, {2, 3, 4})
        self.assertTrue(all("#" * row.count("#") in row for row in rows), "side by side")
        self.assertTrue(any(row.startswith("#") for row in rows))
        self.assertTrue(any(row.endswith("#") for row in rows))

    def test_a_gap_can_be_anywhere_even_on_top(self) -> None:
        rows = made(Recipe(200, STONE, gap=Gap(1.0, 2)), 6, Random(1))
        self.assertEqual({row.index("  ") for row in rows}, {0, 1, 2, 3, 4})
        self.assertTrue(all(row.count(" ") == 2 and len(row) == 6 for row in rows))

    def test_runs_and_gaps_come_as_often_as_their_chance(self) -> None:
        recipe = Recipe(2000, STONE, run=Run(STEEL, 0.25, 1, 1), gap=Gap(0.1, 1))
        rows = made(recipe, 40, Random(1))
        self.assertAlmostEqual(sum("#" in row for row in rows) / 2000, 0.25, delta=0.03)
        self.assertAlmostEqual(sum(" " in row for row in rows) / 2000, 0.1, delta=0.03)


if __name__ == "__main__":
    unittest.main()
