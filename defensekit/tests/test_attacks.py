"""Tests for what towers do: shooting, pulsing, casting, laying traps, and a sweep of the road."""

from __future__ import annotations

import random
import unittest
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from arcadekit.actions import Load, Shoot
from arcadekit.core import steps
from arcadekit.powers import Power
from arcadekit.vector import Vec
from defensekit.attacks import Bolt, Lay, Pulse, Sweep
from defensekit.battle import Battle, Field, Takings
from defensekit.foes import Foe, Ladder, Rank
from defensekit.missiles import Missile
from defensekit.stats import BoltStats, ShotStats, Stats, TrapStats, sets
from defensekit.tiers import Paths, Tier
from defensekit.towers import Kind
from defensekit.track import Track
from defensekit.working import Working

ROAD = Track.of([(0, 5), (20, 5)])
LADDER = Ladder(
    [
        Rank("page", 1.0),
        Rank("pair", 1.0, becomes=("page",)),
        Rank("runner", 6.0),
        Rank("post", 0.0, toughness=1000),
        Rank("plate", 0.0, toughness=1000, shrugs=frozenset({"fire"})),
        Rank("spy", 0.0, toughness=1000, hidden=True),
    ]
)
SPIT = Shoot[Working[Any], str](key="spit", name="Spit")
PULSE = Pulse(key="chill", name="Chill")
BOLT = Bolt(key="bolt", name="Bolt")
LAY = Lay(key="thorns", name="Thorns")


def kind(does: Any, stats: Stats) -> Kind[Any]:
    """Return a tower that does that, with those numbers."""
    return Kind("it", "It", 100, stats, does=does)


def battle(does: Any, stats: Stats, spot: Vec, seed: int = 1) -> Battle[Any]:
    """Return a battle with one tower at ``spot``."""
    fight: Battle[Any] = Battle(Field(ROAD, (0, 0, 20, 10)), LADDER, random.Random(seed))
    fight.place(kind(does, stats), spot)
    return fight


def run(fight: Battle[Any], count: int, done: Callable[[], bool] = lambda: False) -> int:
    """Step ``fight`` up to ``count`` times, or until ``done``; return how many it took."""
    for n in range(count):
        if done():
            return n
        fight.step()
    return count


def health(*foes: Foe) -> list[int]:
    return [foe.health for foe in foes]


class NeedsTests(unittest.TestCase):
    def test_a_tower_without_the_numbers_for_it_is_refused_when_its_made(self) -> None:
        for does, needs in ((SPIT, "ShotStats"), (BOLT, "BoltStats"), (LAY, "TrapStats")):
            with self.subTest(needs=needs), self.assertRaisesRegex(ValueError, needs):
                kind(does, Stats(3.0))
        kind(PULSE, Stats(3.0))

    def test_only_one_that_shoots_can(self) -> None:
        fight = battle(PULSE, Stats(3.0), Vec(5, 3))
        with self.assertRaisesRegex(TypeError, "ShotStats"):
            Working(fight, fight.towers[0]).loose(SPIT)


class ShootTests(unittest.TestCase):
    """A post stands still two units off; a shot starts half a unit out, and hits half one in."""

    STATS = ShotStats(3.0, wait=10.0, speed=12.0)  # a tenth of a unit a step

    def shot(self, stats: ShotStats, *where: float, key: str = "post") -> list[Foe]:
        """Shoot once at foes at ``where`` along the road; return them, once it's over."""
        fight = battle(SPIT, stats, Vec(5, 3))
        foes = [fight.horde.add(key, distance) for distance in where]
        run(fight, 1)
        run(fight, 200, lambda: not fight.flying)
        self.assertEqual(fight.flying, [])
        self.fight = fight
        return foes

    def test_a_shot_lands_when_it_gets_there(self) -> None:
        fight = battle(SPIT, self.STATS, Vec(5, 3))
        post = fight.horde.add("post", 5.0)
        took = run(fight, 100, lambda: post.health < 1000)
        self.assertIn(took, (10, 11))
        self.assertEqual(fight.towers[0].facing, Vec(0, 1))
        self.assertEqual(fight.flying, [])

    def test_it_goes_through_as_many_as_it_pierces(self) -> None:
        for pierce, left in ((1, [999, 1000, 1000]), (2, [999, 999, 1000]), (9, [999] * 3)):
            with self.subTest(pierce=pierce):
                foes = self.shot(replace(self.STATS, pierce=pierce), 5.0, 5.0, 5.0)
                self.assertEqual(health(*foes), left)

    def test_what_a_beaten_foe_becomes_is_its_next(self) -> None:
        self.shot(replace(self.STATS, pierce=2), 5.0, key="pair")
        self.assertEqual(self.fight.takings(), Takings(2, 2))
        self.assertEqual(self.fight.towers[0].beaten, 2)

    def test_several_at_once_spread(self) -> None:
        fight = battle(SPIT, replace(self.STATS, shots=3, spread=90.0), Vec(5, 3))
        fight.horde.add("post", 5.0)
        run(fight, 1)
        shots = [each for each in fight.flying if isinstance(each, Missile)]
        ways = [(shot.position - Vec(5, 3)).normalised() for shot in shots]
        self.assertEqual([round(way.x, 3) for way in ways], [0.707, 0.0, -0.707])

    def test_it_leads_a_foe_on_the_move(self) -> None:
        fight = battle(SPIT, self.STATS, Vec(5, 3))
        fight.horde.add("runner", 5.0)
        run(fight, 60)
        self.assertEqual(fight.takings().layers, 1)
        fight = battle(SPIT, self.STATS, Vec(5, 3))
        fight.horde.add("runner", 5.0).stun(1000)
        run(fight, 1)
        self.assertAlmostEqual(fight.towers[0].facing.x, 0.0)  # (stunned: right at it)

    def test_it_flies_its_whole_range_and_no_farther(self) -> None:
        for beyond, flies in ((1.0, 40), (1.04, 41)):  # (never short of it)
            with self.subTest(beyond=beyond):
                self.assertEqual(self.flown(replace(self.STATS, beyond=beyond)), flies)

    def flown(self, stats: ShotStats) -> int:
        """Shoot at a foe that's gone at once; return the steps the shot was in the air."""
        fight = battle(SPIT, stats, Vec(5, 3))
        post = fight.horde.add("post", 5.0)
        fight.step()
        fight.horde.foes.remove(post)
        return run(fight, 500, lambda: not fight.flying) + 1

    def test_off_the_field_its_gone(self) -> None:
        self.assertEqual(self.flown(replace(self.STATS, beyond=50.0)), 66)

    def test_a_burst_strikes_those_near_where_it_lands(self) -> None:
        stats = replace(self.STATS, burst=2.0, burst_damage=5)
        foes = self.shot(stats, 5.0, 4.4, 3.5)
        self.assertEqual(health(*foes), [994, 995, 1000])
        self.assertEqual([(f.look, f.size) for f in self.fight.flashes], [("burst", 2.0)])

    def test_a_loaded_shot_is_the_same_shot_harder(self) -> None:
        heavy = Shoot[Working[Any], str](key="h", name="H", load=Load(damage=3.0, wait=2.0))
        stats = replace(self.STATS, burst=2.0, burst_damage=5)
        fight = battle(heavy, stats, Vec(5, 3))
        post = fight.horde.add("post", 5.0)
        run(fight, 30)
        self.assertEqual(post.health, 1000 - 3 - 15)
        self.assertEqual(fight.towers[0].waiting, steps(20.0) - 29)

    def test_it_slows_and_stuns_if_it_does(self) -> None:
        (post,) = self.shot(replace(self.STATS, slow=0.5, slow_for=5.0, stun_for=5.0), 5.0)
        self.assertEqual((post.slow, post.stunned), (0.5, True))

    def test_its_harm_is_shrugged_off_burst_and_all_until_its_hotter(self) -> None:
        fiery = replace(self.STATS, harm="fire", burst=1.0, burst_damage=1)
        self.assertEqual(health(*self.shot(fiery, 5.0, key="plate")), [1000])
        self.assertEqual(health(*self.shot(replace(fiery, harm="white"), 5.0, key="plate")), [998])

    def test_a_tier_bought_doesnt_change_a_shot_in_the_air(self) -> None:
        hard = Paths(((Tier("Hard", 1, "", (sets(damage=50, burst_damage=50),)),),))
        stats = replace(self.STATS, burst=1.0, burst_damage=1)
        fight = battle(SPIT, stats, Vec(5, 3))
        tower = fight.towers[0]
        tower.kind = replace(tower.kind, paths=hard)
        tower.levels = (0,)
        post = fight.horde.add("post", 5.0)
        run(fight, 1)
        tower.buy(0)
        run(fight, 60)
        self.assertEqual(post.health, 998)


class PulseTests(unittest.TestCase):
    STATS = Stats(2.5, wait=10.0, damage=1, slow=0.5, slow_for=1.0, stun_for=0.5)

    def test_it_strikes_all_near_seen_or_not(self) -> None:
        fight = battle(PULSE, self.STATS, Vec(5, 3))
        near, spy, far = (
            fight.horde.add(key, at) for key, at in (("post", 5.0), ("spy", 6.0), ("post", 9.0))
        )
        run(fight, 1)
        self.assertEqual(health(near, spy, far), [999, 999, 1000])
        self.assertEqual([foe.stunned for foe in (near, spy, far)], [True, True, False])
        (ring,) = fight.flashes
        self.assertEqual((ring.look, ring.points, ring.size), ("chill", (Vec(5, 3),), 2.5))

    def test_what_a_beaten_foe_becomes_is_slowed(self) -> None:
        fight = battle(PULSE, self.STATS, Vec(5, 3))
        fight.horde.add("pair", 5.0)
        run(fight, 1)
        self.assertEqual([(foe.key, foe.slow) for foe in fight.horde.foes], [("page", 0.5)])

    def test_with_no_time_for_it_nobody_is_slowed(self) -> None:
        fight = battle(PULSE, Stats(2.5), Vec(5, 3))
        post = fight.horde.add("post", 5.0)
        run(fight, 1)
        self.assertEqual((post.slowed, post.stunned), (False, False))

    def test_with_nobody_near_it_waits(self) -> None:
        fight = battle(PULSE, self.STATS, Vec(5, 3))
        fight.horde.add("post", 12.0)
        run(fight, 1)
        self.assertEqual(len(fight.flashes), 0)


class BoltTests(unittest.TestCase):
    STATS = BoltStats(2.5, wait=10.0, leaps=2, leap=1.5, stun_for=0.5)

    def test_it_leaps_on_so_many_times_and_no_farther_each(self) -> None:
        fight = battle(BOLT, self.STATS, Vec(5, 3))
        posts = [fight.horde.add("post", at) for at in (5.0, 6.0, 7.0, 8.0)]
        fight.horde.foes.sort(key=lambda foe: foe.distance)
        run(fight, 1)  # at the farthest along in reach (6.0), then its nearest, 5.0, then none
        self.assertEqual(health(*posts), [999, 999, 1000, 1000])
        (bolt,) = fight.flashes
        self.assertEqual((bolt.look, bolt.points[0]), ("bolt", Vec(5, 3)))
        self.assertEqual([point.x for point in bolt.points[1:]], [6.0, 5.0])

    def test_it_stops_when_its_leaps_are_spent(self) -> None:
        fight = battle(BOLT, replace(self.STATS, leaps=1), Vec(5, 3))
        posts = [fight.horde.add("post", at) for at in (6.0, 5.0, 4.0)]
        run(fight, 1)
        self.assertEqual(health(*posts), [999, 999, 1000])
        self.assertEqual(fight.towers[0].facing, (Vec(6, 5) - Vec(5, 3)).normalised())

    def test_what_a_beaten_foe_becomes_is_stunned_too(self) -> None:
        fight = battle(BOLT, self.STATS, Vec(5, 3))
        fight.horde.add("pair", 5.0)
        run(fight, 1)
        self.assertEqual([(f.key, f.stunned) for f in fight.horde.foes], [("page", True)])

    def test_it_doesnt_aim_at_the_hidden(self) -> None:
        fight = battle(BOLT, self.STATS, Vec(5, 3))
        spy = fight.horde.add("spy", 5.0)
        run(fight, 1)
        self.assertEqual(spy.health, 1000)


class LayTests(unittest.TestCase):
    STATS = TrapStats(3.0, wait=0.5, foes=4, traps=2, most=3, lasts=0.0, slow=0.5, slow_for=1.0,
                      stun_for=0.5, damage=2, harm="fire")  # fmt: skip

    def test_they_lie_on_the_road_in_reach_as_its_numbers_say(self) -> None:
        fight = battle(LAY, self.STATS, Vec(5, 3))
        fight.horde.add("post", 15.0)
        run(fight, 1)
        self.assertEqual(len(fight.traps), 2)
        tower = fight.towers[0]
        for trap in fight.traps:
            self.assertLessEqual((trap.position - Vec(5, 3)).length, 3.0)
            self.assertEqual(trap.position, ROAD.at(trap.distance))
            self.assertEqual((trap.foes, trap.damage, trap.slow, trap.slow_for, trap.stun_for),
                             (4, 2, 0.5, steps(1.0), steps(0.5)))  # fmt: skip
            self.assertEqual((trap.life, trap.harm, trap.by), (0, "fire", tower))
        way = (fight.traps[-1].position - Vec(5, 3)).normalised()
        self.assertEqual(tower.facing, way)

    def test_its_never_more_than_its_most(self) -> None:
        fight = battle(LAY, self.STATS, Vec(5, 3))
        fight.horde.add("post", 15.0)
        run(fight, 1)
        _, second = fight.traps
        run(fight, steps(0.5) + 1)
        self.assertEqual(len(fight.traps), 3)
        self.assertIs(fight.traps[0], second)

    def test_it_lays_none_with_nobody_coming_or_no_road(self) -> None:
        fight = battle(LAY, self.STATS, Vec(5, 3))
        run(fight, 20)
        self.assertEqual(fight.traps, [])
        fight = battle(LAY, self.STATS, Vec(5, 1))
        fight.horde.add("post", 5.0)
        run(fight, 20)
        self.assertEqual(fight.traps, [])

    def test_whoever_comes_is_slowed_and_stunned(self) -> None:
        fight = battle(LAY, replace(self.STATS, harm=""), Vec(5, 3))
        posts = [fight.horde.add("post", at / 4) for at in range(12, 29)]
        run(fight, 1)
        struck = [post for post in posts if post.health < 1000]
        self.assertTrue(struck)
        self.assertTrue(all(post.stunned and post.slow == 0.5 for post in struck))


class SweepTests(unittest.TestCase):
    ROAR = Sweep(key="roar", name="Roar", damage=1, stun_for=2.0)

    def test_everyone_on_the_road_wherever_they_are(self) -> None:
        fight = battle(PULSE, Stats(0.1), Vec(5, 1))
        post, spy = fight.horde.add("post", 0.0), fight.horde.add("spy", 19.0)
        fight.horde.add("pair", 10.0)
        roar = Power(self.ROAR, seconds=1.0, charged=True)
        self.assertTrue(roar.use(fight))
        self.assertEqual(health(post, spy), [999, 999])
        self.assertEqual(sorted(foe.key for foe in fight.horde.foes), ["page", "post", "spy"])
        self.assertTrue(all(foe.stunned for foe in fight.horde.foes))
        self.assertEqual(fight.takings(), Takings(1, 1))
        self.assertEqual(fight.towers[0].beaten, 0)
        (flash,) = fight.flashes
        self.assertEqual((flash.look, flash.points, flash.lasts), ("roar", (Vec(20, 5),), 96))

    def test_its_harm_can_be_shrugged_off_and_it_neednt_stun(self) -> None:
        fight = battle(PULSE, Stats(0.1), Vec(5, 1))
        plate, post = fight.horde.add("plate", 3.0), fight.horde.add("post", 3.0)
        replace(self.ROAR, harm="fire", stun_for=0.0, damage=4).land(fight)
        self.assertEqual((health(plate, post), post.stunned), ([1000, 996], False))


class FlashTests(unittest.TestCase):
    def test_a_battles_flashes_fade_on_its_steps(self) -> None:
        fight = battle(PULSE, Stats(0.1), Vec(5, 1))
        fight.flashes.add("ring", Vec(), seconds=2 / 120)
        run(fight, 1)
        self.assertEqual([flash.age for flash in fight.flashes], [0.5])
        run(fight, 1)
        self.assertEqual(len(fight.flashes), 0)


if __name__ == "__main__":
    unittest.main()
