"""Fights: hits and guarding, healing, knockback through walls, and the melee arc."""

from __future__ import annotations

import random
import unittest

from arcadekit.collide import Ball, Box
from arcadekit.combat import (
    BURN_EVERY,
    CRIT_TIMES,
    Arc,
    Boost,
    Dash,
    Fighter,
    Status,
    critical,
    free,
    heal,
    hurt,
    moved,
    smoulder,
    taken,
)
from arcadekit.core import STEPS_A_SECOND, per_step, steps
from arcadekit.vector import Vec

MIDDLE = Vec(5, 5)


def fighter(health: int = 3, team: str = "", at: Vec = MIDDLE) -> Fighter:
    return Fighter(Ball(at, Vec(), 0.3), health, team)


class TimeTests(unittest.TestCase):
    def test_seconds_and_speeds_in_steps(self) -> None:
        self.assertEqual(steps(0.5), STEPS_A_SECOND // 2)
        self.assertAlmostEqual(per_step(STEPS_A_SECOND * 2.0), 2.0)


class HurtTests(unittest.TestCase):
    def test_a_hit_lands_then_guards_and_stuns(self) -> None:
        target = fighter()
        self.assertTrue(hurt(target, 1, Vec(0.1, 0), guard=0.5, stun=0.2))
        self.assertEqual(target.health, 2)
        self.assertTrue(target.stunned and target.guarded)
        self.assertFalse(hurt(target, 1, guard=0.5), "guarded")
        for _ in range(steps(0.5)):
            target.effects.tick()
        self.assertFalse(target.effects.on(Status.GUARD))
        self.assertTrue(hurt(target, 5))
        self.assertEqual(target.health, 0)
        self.assertFalse(target.alive)
        self.assertFalse(hurt(target, 1), "already down")

    def test_healing_stops_at_the_most_and_not_for_the_fallen(self) -> None:
        target = fighter(health=5)
        self.assertEqual(target.most, 5, "its health to start")
        hurt(target, 3)
        self.assertEqual(heal(target, 10), 3)
        self.assertEqual(target.health, 5)
        capped = Fighter(Ball(Vec(), Vec(), 0.3), 2, most=4)
        self.assertEqual(heal(capped, 1), 1)
        hurt(capped, 3)
        self.assertEqual(heal(capped, 1), 0, "down for good")


class MoveTests(unittest.TestCase):
    def test_a_push_carries_a_stunned_fighter_and_fades(self) -> None:
        target = fighter()
        hurt(target, 1, Vec(0.1, 0), stun=1)
        moved(target, Vec(0, 0.5), [])
        self.assertAlmostEqual(target.body.position.x, 5.1)
        self.assertAlmostEqual(target.body.position.y, 5.0, msg="stunned: its own way ignored")
        for _ in range(200):
            moved(target, Vec(), [])
        self.assertEqual(target.push, Vec())

    def test_walls_stop_a_push(self) -> None:
        target = fighter()
        hurt(target, 1, Vec(1.0, 0))
        for _ in range(10):
            moved(target, Vec(), [Box(6, 0, 7, 10, tag="wall", bounce=0.0)])
        self.assertLessEqual(target.body.position.x, 6 - 0.3 + 1e-6)


class ArcTests(unittest.TestCase):
    def swing(self) -> Arc:
        return Arc.swung(Vec(2, 0), reach=1.3, degrees=130, seconds=0.15, damage=2, push=12)

    def test_its_shape(self) -> None:
        arc = self.swing()
        here = Vec(5, 5)
        self.assertEqual(arc.way, Vec(1, 0))
        self.assertTrue(arc.reaches(here, Vec(6, 5), 0.3), "ahead")
        self.assertTrue(arc.reaches(here, Vec(5.9, 5.6), 0.3), "within the arc")
        self.assertFalse(arc.reaches(here, Vec(4, 5), 0.3), "behind")
        self.assertFalse(arc.reaches(here, Vec(8, 5), 0.3), "out of reach")
        self.assertTrue(arc.reaches(here, Vec(5.1, 5), 0.3), "right on top")

    def test_it_strikes_each_once_never_its_own_side_and_ends(self) -> None:
        arc = self.swing()
        here = Vec(5, 5)
        foe, friend, far = (
            fighter(team="foe", at=Vec(6, 5)),
            fighter(team="hero", at=Vec(6, 5.2)),
            fighter(at=Vec(9, 5)),
        )
        landed = arc.strike(here, [foe, friend, far], team="hero", guard=0.2)
        self.assertEqual(landed, [foe])
        self.assertEqual((foe.health, friend.health, far.health), (1, 3, 3))
        self.assertAlmostEqual(foe.push.x, per_step(12))
        foe.effects = type(foe.effects)()  # its guard gone
        self.assertEqual(arc.strike(here, [foe], team="hero"), [], "once a swing")
        for _ in range(steps(0.15)):
            self.assertFalse(arc.over)
            arc.tick()
        self.assertTrue(arc.over)


if __name__ == "__main__":
    unittest.main()


class DashTests(unittest.TestCase):
    def dash(self) -> Dash:
        return Dash(distance=3.0, wait=0.8, guard=0.2)

    def test_it_carries_the_fighter_about_its_distance(self) -> None:
        runner = fighter()
        self.assertTrue(self.dash().go(runner, Vec(2, 0)))
        for _ in range(steps(1.0)):
            moved(runner, Vec(), [])
        self.assertAlmostEqual(runner.body.position.x - MIDDLE.x, 3.0, delta=0.05)
        self.assertAlmostEqual(runner.body.position.y, MIDDLE.y)
        self.assertEqual(runner.push, Vec(), "it's over")

    def test_a_wall_stops_it(self) -> None:
        runner = fighter()
        self.dash().go(runner, Vec(1, 0))
        for _ in range(steps(1.0)):
            moved(runner, Vec(), [Box(6, 0, 7, 10, tag="wall", bounce=0.0)])
        self.assertLessEqual(runner.body.position.x, 6 - 0.3 + 1e-6)

    def test_guarded_for_a_moment_then_hits_land_again(self) -> None:
        runner = fighter()
        self.dash().go(runner, Vec(0, 1))
        self.assertFalse(hurt(runner, 1), "guarded")
        for _ in range(steps(0.2)):
            runner.effects.tick()
        self.assertTrue(hurt(runner, 1))

    def test_it_waits_before_the_next(self) -> None:
        dash, runner = self.dash(), fighter()
        self.assertTrue(dash.go(runner, Vec(1, 0)))
        self.assertFalse(dash.ready)
        self.assertFalse(dash.go(runner, Vec(1, 0)), "waiting")
        for _ in range(steps(0.8)):
            dash.tick()
        self.assertTrue(dash.ready)
        self.assertTrue(dash.go(runner, Vec(1, 0)))

    def test_not_towards_nowhere_nor_stunned_nor_down(self) -> None:
        dash = self.dash()
        self.assertFalse(dash.go(fighter(), Vec()))
        stunned = fighter()
        hurt(stunned, 1, stun=0.5)
        self.assertFalse(dash.go(stunned, Vec(1, 0)))
        down = fighter(health=1)
        hurt(down, 1)
        self.assertFalse(dash.go(down, Vec(1, 0)))
        self.assertTrue(dash.ready, "a dash that didn't happen doesn't wait")

    def test_with_no_guard_hits_still_land(self) -> None:
        runner = fighter()
        Dash(distance=2.0, wait=0.5).go(runner, Vec(1, 0))
        self.assertTrue(hurt(runner, 1))


class BoostTests(unittest.TestCase):
    def test_paid_on_for_its_time_then_waits_from_its_start(self) -> None:
        paid: list[int] = []

        def pay(cost: int) -> bool:
            paid.append(cost)
            return True

        boost = Boost(seconds=1.0, wait=3.0, cost=3)
        self.assertFalse(boost.on)
        self.assertTrue(boost.go(pay))
        self.assertEqual(paid, [3])
        self.assertTrue(boost.on and not boost.ready)
        for _ in range(steps(1.0)):
            boost.tick()
        self.assertFalse(boost.on)
        self.assertFalse(boost.go(), "waiting")
        for _ in range(steps(2.0)):
            boost.tick()
        self.assertTrue(boost.ready)
        self.assertTrue(boost.go())

    def test_not_if_the_cost_cant_be_paid(self) -> None:
        boost = Boost(seconds=1.0, wait=2.0, cost=5)
        self.assertFalse(boost.go(lambda cost: False))
        self.assertFalse(boost.on)
        self.assertTrue(boost.ready, "a boost that didn't start doesn't wait")

    def test_free_by_default_and_never_waits_less_than_it_lasts(self) -> None:
        boost = Boost(seconds=2.0, wait=0.5)
        self.assertTrue(free(99))
        self.assertTrue(boost.go())
        for _ in range(steps(1.0)):
            boost.tick()
        self.assertFalse(boost.go(), "still on")


class ArmourTests(unittest.TestCase):
    def test_armour_takes_off_less_its_penetration_but_a_hit_always_does_one(self) -> None:
        armoured = fighter(health=10)
        armoured.armour = 2
        self.assertEqual(taken(armoured, 5), 3)
        self.assertEqual(taken(armoured, 5, penetration=1), 4)
        self.assertEqual(taken(armoured, 5, penetration=9), 5, "no more than the hit")
        self.assertEqual(taken(armoured, 1), 1, "always at least 1")
        self.assertEqual(taken(armoured, 0), 0)
        hurt(armoured, 5)
        self.assertEqual(armoured.health, 7)


class CritTests(unittest.TestCase):
    def test_a_crit_is_rolled_from_the_games_random(self) -> None:
        self.assertEqual(critical(3, 1.0, random.Random(1)), (round(3 * CRIT_TIMES), True))
        self.assertEqual(critical(3, 0.0, random.Random(1)), (3, False))
        self.assertEqual(critical(3, 1.0, None), (3, False), "no random: no roll")
        rolls = [critical(1, 0.25, rng)[1] for rng in [random.Random(7)] for _ in range(400)]
        self.assertAlmostEqual(sum(rolls) / len(rolls), 0.25, delta=0.06)
        again = [critical(1, 0.25, rng)[1] for rng in [random.Random(7)] for _ in range(400)]
        self.assertEqual(rolls, again, "the same seed, the same crits")

    def test_a_swing_crits_and_says_whom(self) -> None:
        target = fighter(health=10, at=Vec(6, 5))
        arc = Arc.swung(Vec(1, 0), reach=1.3, degrees=90, seconds=0.1, damage=2, push=0,
                        crit_chance=1.0)  # fmt: skip
        self.assertEqual(arc.strike(MIDDLE, [target], rng=random.Random(1)), [target])
        self.assertEqual(target.health, 10 - round(2 * CRIT_TIMES))
        self.assertEqual(arc.crits, {id(target)})


class BurnTests(unittest.TestCase):
    def test_it_burns_a_hurt_each_wait_past_guard_and_armour_then_goes_out(self) -> None:
        target = fighter(health=10)
        target.armour = 5
        self.assertTrue(hurt(target, 1, burn=2.0, guard=10.0))
        self.assertTrue(target.burning)
        hurts = 0
        for _ in range(steps(3.0)):
            hurts += smoulder(target)
            target.effects.tick()
        self.assertEqual(hurts, round(2.0 / BURN_EVERY))
        self.assertEqual(target.health, 10 - 1 - hurts)
        self.assertFalse(target.burning)

    def test_the_first_hurt_comes_after_one_wait_and_the_fallen_stop_burning(self) -> None:
        target = fighter(health=1)
        target.effects.start(Status.BURNING, steps(2.0))
        for _ in range(steps(BURN_EVERY) - 1):
            self.assertFalse(smoulder(target))
            target.effects.tick()
        self.assertTrue(smoulder(target))
        self.assertFalse(target.alive)
        self.assertFalse(target.burning)
        self.assertFalse(smoulder(target))

    def test_a_swing_can_set_alight(self) -> None:
        target = fighter(health=5, at=Vec(6, 5))
        Arc.swung(Vec(1, 0), reach=1.3, degrees=90, seconds=0.1, damage=1, push=0,
                  burn=1.0).strike(MIDDLE, [target])  # fmt: skip
        self.assertTrue(target.burning)
