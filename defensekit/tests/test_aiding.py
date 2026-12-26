"""Tests for towers that strengthen their neighbours: who, by how much, and until when."""

from __future__ import annotations

import random
import unittest
from dataclasses import replace
from typing import Any

from test_defence import PULSER
from test_playing import PLAY, SHOWS, SPOT, click, playing, seen, tap

from arcadekit.vector import Vec
from defensekit.attacks import Pulse
from defensekit.battle import Battle, Field
from defensekit.foes import Ladder, Rank
from defensekit.stats import AidStats, Stats, sets
from defensekit.tiers import Paths, Tier
from defensekit.towers import Kind
from defensekit.track import Track

FIELD = Field(Track.of([(0, 18), (20, 18)]), (0, 0, 20, 20))
RING = Pulse(key="ring", name="Ring")
SOOTHER = Kind("soother", "Soother", 10, Stats(2.0, wait=1.0, damage=0), does=RING)
BANK = Kind("bank", "Bank", 10, Stats(2.0))  # it doesn't fight
DRUM = Kind(
    "drum", "Drum", 50, AidStats(3.0, quickens=0.8),
    paths=Paths(((Tier("Louder", 10, "", (sets(quickens=0.5),)),
                  Tier("Sharp", 10, "", (sets(sharpens=1),))),
                 (Tier("Tall", 10, "", (sets(lengthens=1.5),)),
                  Tier("Lamp", 10, "", (sets(reveals=True),))))),
)  # fmt: skip


def battle() -> Battle[Any]:
    return Battle(FIELD, Ladder([Rank("page", 1.0)]), random.Random(1))


class AidingTests(unittest.TestCase):
    def test_those_in_its_reach_that_fight_act_more_often(self) -> None:
        fight = battle()
        near, far = fight.place(PULSER, Vec(5, 8)), fight.place(PULSER, Vec(5, 8.1))
        bank, own = fight.place(BANK, Vec(5, 6)), PULSER.base
        drum = fight.place(DRUM, Vec(5, 5))
        self.assertAlmostEqual(near.stats.wait, own.wait * 0.8)
        self.assertEqual((near.stats.reach, near.stats.damage), (own.reach, own.damage))
        self.assertTrue(near.aided, "right at its edge")
        self.assertEqual((far.stats, far.aided), (own, False))
        self.assertEqual((bank.stats, bank.aided), (BANK.base, False))
        self.assertFalse(drum.aided)

    def test_one_placed_after_it_is_helped_too_until_it_goes(self) -> None:
        fight = battle()
        drum = fight.place(DRUM, Vec(5, 5))
        tower = fight.place(PULSER, Vec(5, 7))
        self.assertTrue(tower.aided)
        fight.remove(drum)
        self.assertEqual((tower.stats, tower.aided), (PULSER.base, False))

    def test_its_tiers_and_theirs_count_at_once(self) -> None:
        fight = battle()
        drum, tower = fight.place(DRUM, Vec(5, 5)), fight.place(PULSER, Vec(5, 7))
        soother, own = fight.place(SOOTHER, Vec(5, 4)), PULSER.base
        for path, count in ((0, 2), (1, 1)):
            for _ in range(count):
                fight.upgrade(drum, path)
        self.assertAlmostEqual(tower.stats.wait, own.wait * 0.5)
        self.assertAlmostEqual(tower.stats.reach, own.reach + 1.5)
        self.assertEqual(tower.stats.damage, own.damage + 1)
        self.assertEqual(soother.stats.damage, 0, "one that hurts nobody still doesn't")
        self.assertFalse(tower.stats.keen)
        fight.upgrade(tower, 0)
        self.assertEqual(tower.stats.damage, own.damage + 2, "its own tier, and the help")

    def test_help_does_not_add_up_the_best_of_each_kind_counts(self) -> None:
        fight = battle()
        tower = fight.place(PULSER, Vec(5, 5))
        loud, tall = fight.place(DRUM, Vec(3, 5)), fight.place(DRUM, Vec(7, 5))
        fight.upgrade(loud, 0)
        for _ in range(2):
            fight.upgrade(tall, 1)
        self.assertAlmostEqual(tower.stats.wait, PULSER.base.wait * 0.5)
        self.assertAlmostEqual(tower.stats.reach, PULSER.base.reach + 1.5)
        self.assertTrue(tower.stats.keen)
        for drum in (loud, tall):
            self.assertEqual(drum.stats, DRUM.stats(drum.levels), "they don't help each other")

    def test_two_that_sharpen_are_no_sharper_than_one(self) -> None:
        fight = battle()
        tower = fight.place(PULSER, Vec(5, 5))
        for spot in (Vec(3, 5), Vec(7, 5)):
            drum = fight.place(DRUM, spot)
            for _ in range(2):
                fight.upgrade(drum, 0)
        self.assertEqual(tower.stats.damage, PULSER.base.damage + 1)

    def test_one_that_sees_the_hidden_still_does_beside_one_that_reveals_nothing(self) -> None:
        fight = battle()
        keen = fight.place(replace(PULSER, base=replace(PULSER.base, keen=True)), Vec(5, 5))
        fight.place(DRUM, Vec(3, 5))
        self.assertTrue(keen.aided and keen.stats.keen)

    def test_one_that_helps_is_not_helped_even_if_it_fights(self) -> None:
        fight = battle()
        both = fight.place(replace(DRUM, does=RING), Vec(5, 5))
        fight.place(DRUM, Vec(3, 5))
        self.assertEqual((both.stats, both.aided), (DRUM.base, False))

    def test_a_tier_bought_in_a_match_helps_at_once(self) -> None:
        game = playing(setup=replace(PLAY, kinds=(PULSER, DRUM, BANK)))
        game.coin = 1000
        tower, drum = game.place(PULSER, SPOT), game.place(DRUM, SPOT + Vec(2, 0))
        assert tower is not None and drum is not None
        self.assertTrue(game.upgrade(drum, 0))
        self.assertAlmostEqual(tower.stats.wait, PULSER.base.wait * 0.5)

    def test_it_really_does_act_more_often(self) -> None:
        gone = []
        for helped in (False, True):
            fight = battle()
            fight.place(replace(SOOTHER, base=Stats(30.0, wait=1.0)), Vec(5, 5))
            if helped:
                fight.upgrade(fight.place(DRUM, Vec(5, 7)), 0)
            for _ in range(20):
                fight.horde.add("page")
            count = 0
            for _ in range(10 * 120):
                fight.horde.add("page")
                fight.step()
                count += sum(flash.age == 0 for flash in fight.flashes)
            gone.append(count)
        self.assertGreater(gone[1], gone[0] * 1.8)


class ShowingTests(unittest.TestCase):
    def test_the_card_counts_who_it_helps_and_a_line_runs_to_each(self) -> None:
        game = playing(setup=replace(PLAY, kinds=(PULSER, DRUM, BANK)))
        game.place(PULSER, SPOT)
        plain = len(seen(game).calls)
        game.place(DRUM, SPOT + Vec(2, 0))
        self.assertGreater(len(seen(game).calls), plain)
        before = sum(name == "line" for name, *_ in seen(game).calls)
        tap(game, SPOT + Vec(2, 0))
        after = seen(game)
        self.assertIn("Drum  ·  helps 1", after.words())
        self.assertEqual(sum(name == "line" for name, *_ in after.calls), before + 1)

    def test_placing_one_shows_who_it_would_help(self) -> None:
        self.assertEqual(SHOWS.kinds, 3)
        game = playing(setup=replace(PLAY, kinds=(PULSER, DRUM, BANK)))
        game.place(PULSER, SPOT)
        click(game, "kind 1")
        lines = []
        for spot in (SPOT + Vec(10, 0), SPOT + Vec(2, 0)):
            game.aim(spot.x, spot.y)
            lines.append(sum(name == "line" for name, *_ in seen(game).calls))
        self.assertEqual(lines[1], lines[0] + 1)

    def test_one_that_is_helped_has_a_mark(self) -> None:
        game = playing(setup=replace(PLAY, kinds=(PULSER, DRUM, BANK)))
        tower = game.place(PULSER, SPOT)
        assert tower is not None
        plain = len(seen(game).calls)
        tower.aided = True
        self.assertEqual(len(seen(game).calls), plain + 2, "an arrowhead over it")


if __name__ == "__main__":
    unittest.main()
