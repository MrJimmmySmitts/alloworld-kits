"""Tests for how hard a defence is: the same one, faster and poorer."""

from __future__ import annotations

import unittest

from defensekit.challenge import Challenge, challenge_of
from defensekit.defence import Setup
from defensekit.foes import Ladder, Rank
from defensekit.stats import Stats
from defensekit.towers import Kind
from defensekit.waves import Group, Wave

LADDER = Ladder([
    Rank("page", 2.0),
    Rank("plate", 1.0, 4, ("page", "page"), frozenset({"big"}), frozenset({"fire"}), hidden=True),
])  # fmt: skip
SETUP = Setup(LADDER, [Wave.of(Group("plate", 1))], (Kind("k", "K", 100, Stats(2.0)),),
              coin=650, pay=100, lives=20)  # fmt: skip
NORMAL, HARD = Challenge("", "Normal"), Challenge("hard", "Hard", pace=1.5, coin=0.75)


class ChallengeTests(unittest.TestCase):
    def test_a_harder_one_has_faster_foes_and_less_coin_and_nothing_else(self) -> None:
        hard = HARD.of(SETUP)
        self.assertEqual([hard.ladder[key].speed for key in ("page", "plate")], [3.0, 1.5])
        self.assertEqual((hard.coin, hard.pay), (488, 75))
        self.assertEqual((hard.lives, hard.kinds, hard.waves),
                         (SETUP.lives, SETUP.kinds, SETUP.waves))  # fmt: skip
        plate, was = hard.ladder["plate"], LADDER["plate"]
        self.assertEqual((plate.toughness, plate.becomes, plate.tags, plate.shrugs, plate.hidden),
                         (was.toughness, was.becomes, was.tags, was.shrugs, True))  # fmt: skip
        self.assertEqual(hard.ladder.harm("plate"), LADDER.harm("plate"))

    def test_the_ordinary_one_changes_nothing(self) -> None:
        same = NORMAL.of(SETUP)
        self.assertEqual((same.coin, same.pay, same.ladder.ranks),
                         (SETUP.coin, SETUP.pay, LADDER.ranks))  # fmt: skip
        self.assertEqual((SETUP.coin, LADDER["page"].speed), (650, 2.0), "nor what it's given")

    def test_it_is_found_by_its_key_or_the_first_is(self) -> None:
        self.assertIs(challenge_of((NORMAL, HARD), "hard"), HARD)
        for key in ("", "'; DROP TABLE saves; --"):
            self.assertIs(challenge_of((NORMAL, HARD), key), NORMAL)

    def test_one_that_cannot_be_played_is_refused(self) -> None:
        for pace, coin in ((0.0, 1.0), (-1.0, 1.0), (1.0, -0.1)):
            with self.subTest(pace=pace, coin=coin), self.assertRaises(ValueError):
                Challenge("bad", "Bad", pace, coin)


if __name__ == "__main__":
    unittest.main()
