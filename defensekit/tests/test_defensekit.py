"""Tests for defensekit: the road, foes in layers, waves, aiming, upgrade paths and placing."""

from __future__ import annotations

import random
import unittest

from arcadekit.behaviours import Behaviour, World
from arcadekit.collide import Ball
from arcadekit.combat import Fighter, moved
from arcadekit.conditions import Status
from arcadekit.core import STEPS_A_SECOND, steps
from arcadekit.entities import Entity, in_reach
from arcadekit.loot import Pickup
from arcadekit.paths import Grid
from arcadekit.vector import Vec
from defensekit.foes import SPREAD, Horde, Ladder, Rank
from defensekit.following import Follow
from defensekit.placing import Blocked, blocked
from defensekit.targeting import Aim, chain, pick
from defensekit.tiers import Paths, Shut, Tier
from defensekit.track import Track
from defensekit.waves import Group, Spawner, Wave

ELL = Track.of([(0, 0), (10, 0), (10, 5)])  # 15 long: right, then down


def ladder() -> Ladder:
    return Ladder(
        [
            Rank("page", 2.0),
            Rank("knight", 1.0, toughness=2, becomes=("page",)),
            Rank("pair", 1.0, becomes=("knight", "page")),
            Rank("ghost", 1.0, tags=frozenset({"hidden"})),
        ]
    )


class ReachTests(unittest.TestCase):
    def test_a_foe_answers_the_question_everything_else_does(self) -> None:
        horde = Horde(ELL, ladder())
        near, far = horde.add("knight", 4.0), horde.add("page", 9.0)
        gem = Pickup(Vec(5, 1), "gem")
        there: list[Entity] = [far, gem, near]
        self.assertEqual(in_reach(there, Vec(5, 0), 1.0), [gem, near])
        self.assertEqual(near.spot, near.position)  # (what games called it first)


class FollowTests(unittest.TestCase):
    """The same behaviour a foe walks by, steering something that isn't one."""

    def setUp(self) -> None:
        self.world = World(Grid.of(20, 20, set()), None, random.Random(1))
        self.walker = Fighter(Ball(ELL.start, Vec(), 0.3), 3)

    def step(self, walk: Follow, count: int) -> None:
        for _ in range(count):
            moved(self.walker, walk.steer(self.walker, self.world, 0.1), ())
            self.walker.effects.step(self.walker)

    def test_a_fighter_goes_round_the_corner_to_the_end_and_stands(self) -> None:
        walk = Follow(ELL)
        self.step(walk, 50)
        self.assertAlmostEqual(self.walker.position.x, 5.0)
        self.assertAlmostEqual(walk.distance, 5.0, delta=0.11)
        self.step(walk, 75)
        self.assertAlmostEqual(self.walker.position.x, 10.0)
        self.assertAlmostEqual(self.walker.position.y, 2.5, delta=0.11)
        self.step(walk, 50)
        self.assertTrue(walk.done)
        self.assertLessEqual((self.walker.position - ELL.end).length, 0.05)
        self.assertEqual(walk.steer(self.walker, self.world, 0.1), Vec())

    def test_knocked_off_or_stunned_it_goes_on_from_where_it_is(self) -> None:
        walk = Follow(ELL)
        self.step(walk, 50)
        self.walker.push = Vec(-0.05, 0.1)
        self.walker.effects.start(Status.STUNNED, 60)
        self.step(walk, 60)
        self.assertGreater(self.walker.position.y, 1.0)
        self.assertLess(walk.distance, 5.2, "it got no farther")
        self.step(walk, 200)
        self.assertTrue(walk.done)

    def test_a_foe_walks_by_it(self) -> None:
        horde = Horde(ELL, ladder())
        page = horde.add("page", 3.0)
        self.assertIsInstance(page.walk, Behaviour)
        page.distance = 4.0
        self.assertEqual((page.walk.distance, page.walk.spot), (4.0, Vec(4, 0)))


class TrackTests(unittest.TestCase):
    def test_the_corner_after_a_distance_is_the_next_point_or_the_end(self) -> None:
        corners = [ELL.corner_after(far) for far in (-1.0, 0.0, 9.9, 10.0, 15.0, 99.0)]
        self.assertEqual(corners, [0.0, 10.0, 10.0, 15.0, 15.0, 15.0])

    def test_a_distance_along_is_a_spot_on_the_road(self) -> None:
        self.assertEqual(ELL.length, 15)
        self.assertEqual(ELL.at(5), Vec(5, 0))
        self.assertEqual(ELL.at(12), Vec(10, 2))
        self.assertEqual(ELL.at(-3), ELL.start)
        self.assertEqual(ELL.at(99), ELL.end)

    def test_its_heading_is_the_way_the_piece_goes(self) -> None:
        self.assertEqual(ELL.heading(3), Vec(1, 0))
        self.assertEqual(ELL.heading(11), Vec(0, 1))
        self.assertEqual(ELL.heading(99), Vec(0, 1))

    def test_the_gap_and_the_nearest_point_along(self) -> None:
        self.assertAlmostEqual(ELL.gap(Vec(4, 2)), 2)
        self.assertAlmostEqual(ELL.nearest(Vec(4, 2)), 4)
        self.assertAlmostEqual(ELL.gap(Vec(12, 3)), 2)
        self.assertAlmostEqual(ELL.nearest(Vec(12, 3)), 13)

    def test_transposed_and_moved(self) -> None:
        upright = ELL.transposed()
        self.assertEqual(upright.points, (Vec(0, 0), Vec(0, 10), Vec(5, 10)))
        self.assertEqual(upright.length, ELL.length)
        self.assertEqual(ELL.moved(Vec(1, 2)).start, Vec(1, 2))

    def test_a_road_must_go_somewhere(self) -> None:
        with self.assertRaises(ValueError):
            Track.of([(1, 1)])
        with self.assertRaises(ValueError):
            Track.of([(0, 0), (0, 0), (1, 0)])


class LadderTests(unittest.TestCase):
    def test_harm_counts_layers_and_hits_count_toughness(self) -> None:
        ranks = ladder()
        self.assertEqual(ranks.harm("page"), 1)
        self.assertEqual(ranks.harm("knight"), 2)
        self.assertEqual(ranks.harm("pair"), 4)
        self.assertEqual(ranks.hits("knight"), 3)
        self.assertEqual(ranks.hits("pair"), 5)
        self.assertIn("ghost", ranks)
        self.assertNotIn("dragon", ranks)

    def test_a_bad_ladder_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            Ladder([Rank("a", 1), Rank("a", 1)])
        with self.assertRaises(ValueError):
            Ladder([Rank("a", 1, becomes=("b",))])
        with self.assertRaises(ValueError):
            Ladder([Rank("a", 1, becomes=("b",)), Rank("b", 1, becomes=("a",))])
        with self.assertRaises(ValueError):
            Ladder([Rank("a", 1, toughness=0)])


class HordeTests(unittest.TestCase):
    def horde(self) -> Horde:
        return Horde(ELL, ladder())

    def test_foes_walk_at_their_speed_and_get_through(self) -> None:
        horde = self.horde()
        page = horde.add("page")
        for _ in range(STEPS_A_SECOND):
            self.assertEqual(horde.step(), [])
        self.assertAlmostEqual(page.distance, 2.0)
        self.assertAlmostEqual(page.position.x, 2.0)
        through = []
        for _ in range(steps(7)):
            through += horde.step()
        self.assertEqual(through, [page])
        self.assertTrue(horde.clear)

    def test_a_foes_pace_is_its_slow_or_none_of_it_stunned(self) -> None:
        page = self.horde().add("page")
        self.assertEqual((page.slow, page.pace), (1.0, 1.0))
        page.slow_down(0.5, 10)
        self.assertEqual((page.slow, page.pace), (0.5, 0.5))
        page.stun(5)
        self.assertEqual((page.slow, page.pace), (0.5, 0.0))

    def test_slowed_and_stunned(self) -> None:
        horde = self.horde()
        page = horde.add("page")
        page.slow_down(0.5, steps(1))
        page.slow_down(0.8, steps(5))  # weaker: the stronger stays
        for _ in range(steps(1)):
            horde.step()
        self.assertAlmostEqual(page.distance, 1.0)
        self.assertFalse(page.slowed)
        page.stun(steps(1))
        self.assertTrue(page.stunned)
        for _ in range(steps(1)):
            horde.step()
        self.assertAlmostEqual(page.distance, 1.0)

    def test_a_slow_as_strong_lasts_the_longer(self) -> None:
        page = self.horde().add("page")
        page.slow_down(0.5, 10)
        page.slow_down(0.5, 30)
        page.slow_down(0.5, 5)
        self.assertEqual(page.effects.left[Status.SLOWED], 30)

    def test_a_beaten_foe_becomes_its_ranks_where_it_fell(self) -> None:
        horde = self.horde()
        pair = horde.add("pair", 6.0)
        pair.slow_down(0.5, 40)
        pair.stun(12)
        struck = horde.hit(pair, 1)
        self.assertTrue(struck.gone)
        self.assertEqual(struck.beaten, 1)
        self.assertEqual([foe.key for foe in struck.left], ["knight", "page"])
        self.assertEqual([foe.distance for foe in struck.left], [6.0, 6.0 - SPREAD])
        self.assertEqual([foe.key for foe in horde.foes], ["knight", "page"])
        self.assertTrue(all(foe.effects.left[Status.SLOWED] == 40 for foe in horde.foes))
        self.assertTrue(all(foe.effects.left[Status.STUNNED] == 12 for foe in horde.foes))

    def test_extra_damage_carries_into_the_rank_beneath(self) -> None:
        horde = self.horde()
        knight = horde.add("knight")
        struck = horde.hit(knight, 3)  # two to beat the knight, one for the page
        self.assertEqual((struck.beaten, struck.left, struck.gone), (2, (), True))
        self.assertTrue(horde.clear)

    def test_a_hit_short_of_the_toughness_leaves_it(self) -> None:
        horde = self.horde()
        knight = horde.add("knight")
        self.assertEqual(horde.strength(knight), 3)
        struck = horde.hit(knight, 1)
        self.assertFalse(struck.gone)
        self.assertEqual(horde.strength(knight), 2)

    def test_a_foe_already_gone_takes_nothing(self) -> None:
        horde = self.horde()
        page = horde.add("page")
        horde.hit(page, 1)
        self.assertEqual(horde.hit(page, 5).beaten, 0)
        self.assertFalse(horde.hit(horde.add("page"), 0).gone)

    def test_within_puts_the_farthest_along_first(self) -> None:
        horde = self.horde()
        near = horde.add("page", 4.0)
        far = horde.add("page", 5.0)
        horde.add("page", 14.0)
        self.assertEqual(horde.within(Vec(4.5, 1), 2), [far, near])


class WaveTests(unittest.TestCase):
    def test_a_wave_laid_out_in_steps(self) -> None:
        wave = Wave.of(Group("page", 3, gap=1.0), Group("knight", 1, start=0.5))
        self.assertEqual(wave.foes, 4)
        self.assertEqual(wave.seconds, 2.0)
        self.assertEqual(
            wave.schedule(),
            ((0, "page"), (steps(0.5), "knight"), (steps(1), "page"), (steps(2), "page")),
        )

    def test_the_spawner_sends_each_in_on_its_step(self) -> None:
        spawner = Spawner(Wave.of(Group("page", 2, gap=0.0), Group("knight", 1, start=1.0)))
        self.assertEqual(spawner.step(), ["page", "page"])
        came = []
        while not spawner.done:
            came += spawner.step()
        self.assertEqual(came, ["knight"])
        self.assertEqual(spawner.ticks, steps(1) + 1)
        self.assertEqual(spawner.left, 0)

    def test_an_empty_wave_is_done_at_once(self) -> None:
        self.assertTrue(Spawner(Wave.of(Group("page", 0))).done)
        self.assertEqual(Wave.of().seconds, 0.0)


class TargetingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.horde = Horde(ELL, ladder())
        self.back = self.horde.add("knight", 3.0)
        self.middle = self.horde.add("page", 5.0)
        self.front = self.horde.add("page", 7.0)
        self.ghost = self.horde.add("ghost", 6.0)

    def test_each_aim(self) -> None:
        here = Vec(3, 1)
        self.assertIs(pick(self.horde, here, 10, Aim.FIRST), self.front)
        self.assertIs(pick(self.horde, here, 10, Aim.LAST), self.back)
        self.assertIs(pick(self.horde, here, 10, Aim.STRONG), self.back)
        self.assertIs(pick(self.horde, Vec(5.8, 1), 10, Aim.CLOSE), self.ghost)

    def test_what_isnt_seen_or_in_reach_isnt_picked(self) -> None:
        seen = lambda foe: not foe.has("hidden")
        self.assertIs(pick(self.horde, Vec(5.8, 1), 10, Aim.CLOSE, seen), self.middle)
        self.assertIsNone(pick(self.horde, Vec(0, 9), 2))

    def test_aims_go_round(self) -> None:
        self.assertEqual([aim.next() for aim in Aim], [Aim.LAST, Aim.STRONG, Aim.CLOSE, Aim.FIRST])
        self.assertEqual(Aim.STRONG.label, "Strong")

    def test_a_chain_leaps_to_the_nearest_each_time(self) -> None:
        self.assertEqual(
            chain(self.horde, self.front, 2, 1.5), [self.front, self.ghost, self.middle]
        )
        seen = lambda foe: not foe.has("hidden")
        self.assertEqual(chain(self.horde, self.front, 5, 1.5, seen), [self.front])


class TierTests(unittest.TestCase):
    PATHS = Paths(
        (
            (Tier("A1", 10), Tier("A2", 20), Tier("A3", 30)),
            (Tier("B1", 15), Tier("B2", 25)),
        )
    )

    def test_one_path_taken_far_shuts_the_far_end_of_the_other(self) -> None:
        paths = self.PATHS
        levels = paths.start
        levels = paths.raised(levels, 0)
        levels = paths.raised(levels, 1)
        levels = paths.raised(levels, 0)
        self.assertEqual(levels, (2, 1))
        self.assertIs(paths.shut(levels, 1), Shut.OTHER_PATH)
        self.assertIsNone(paths.next(levels, 1))
        levels = paths.raised(levels, 0)
        self.assertIs(paths.shut(levels, 0), Shut.TOP)
        self.assertEqual(paths.spent(levels), 10 + 20 + 30 + 15)
        with self.assertRaises(ValueError):
            paths.raised(levels, 0)

    def test_the_next_tier(self) -> None:
        self.assertEqual(self.PATHS.next((0, 0), 1), Tier("B1", 15))


class PlacingTests(unittest.TestCase):
    def where(self, spot: Vec) -> Blocked | None:
        return blocked(
            spot, 0.5, field=(0, -5, 20, 10), roads=[ELL], road_width=1.0,
            others=[(Vec(5, 5), 0.5)],
        )  # fmt: skip

    def test_what_stands_in_the_way(self) -> None:
        self.assertIsNone(self.where(Vec(5, 3)))
        self.assertIs(self.where(Vec(5, 0.8)), Blocked.ROAD)
        self.assertIs(self.where(Vec(5.6, 5.2)), Blocked.CROWDED)
        self.assertIs(self.where(Vec(19.8, 3)), Blocked.OUTSIDE)


if __name__ == "__main__":
    unittest.main()
