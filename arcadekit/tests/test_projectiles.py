"""Shots: firing (wait, cost, spread), flying (walls, range), and landing (teams, pierce)."""

from __future__ import annotations

import math
import random
import unittest

from arcadekit.collide import Ball
from arcadekit.combat import Fighter, Status
from arcadekit.core import per_step, steps
from arcadekit.projectiles import Ammo, Launcher, Shot, Weapon, advance, free
from arcadekit.vector import Vec

OPEN = lambda _spot: False


def fighter(at: Vec, team: str = "foe", health: int = 3) -> Fighter:
    return Fighter(Ball(at, Vec(), 0.3), health, team)


class BounceTests(unittest.TestCase):
    @staticmethod
    def walls(spot: Vec) -> bool:
        return not (0 < spot.x < 10 and 0 < spot.y < 10)

    def test_a_bounce_turns_it_off_the_wall(self) -> None:
        way = Vec(1, 1).normalised()
        shot = Shot(Vec(9.95, 5), way, speed=0.1, damage=1, push=0.0, bounces=1)
        flying, _landed = advance([shot], self.walls, [])
        self.assertEqual(flying, [shot])
        self.assertAlmostEqual(shot.way.x, -math.sqrt(0.5))
        self.assertAlmostEqual(shot.way.y, math.sqrt(0.5), msg="only across turns")
        self.assertEqual((shot.bounces, shot.bounced), (0, 1))
        self.assertEqual(shot.position, Vec(9.95, 5), "it stays this step, then flies back")

    def test_into_a_corner_it_comes_straight_back(self) -> None:
        way = Vec(1, 1).normalised()
        shot = Shot(Vec(9.95, 9.95), way, speed=0.1, damage=1, push=0.0, bounces=1)
        advance([shot], self.walls, [])
        self.assertAlmostEqual(shot.way.x, -math.sqrt(0.5))
        self.assertAlmostEqual(shot.way.y, -math.sqrt(0.5))

    def test_with_no_bounce_left_a_wall_stops_it(self) -> None:
        shot = Shot(Vec(9.95, 5), Vec(1, 0), speed=0.1, damage=1, push=0.0, bounces=1)
        advance([shot], self.walls, [])
        for _ in range(110):
            flying, _landed = advance([shot], self.walls, [])
            if not flying:
                break
        self.assertEqual((flying, shot.bounced), ([], 1), "across the room and stopped")


class HomingTests(unittest.TestCase):
    def shot(self) -> Shot:
        return Shot(Vec(0, 0), Vec(1, 0), speed=0.1, damage=1, push=0.0)

    def test_it_turns_at_most_its_turn(self) -> None:
        shot = self.shot()
        shot.home(Vec(0, 5), 30)
        self.assertAlmostEqual(math.degrees(math.atan2(shot.way.y, shot.way.x)), 30)
        self.assertAlmostEqual(shot.way.length, 1)
        shot.home(Vec(0, -5), 10)
        self.assertAlmostEqual(math.degrees(math.atan2(shot.way.y, shot.way.x)), 20)

    def test_near_enough_it_points_straight_at_it(self) -> None:
        shot = self.shot()
        shot.home(Vec(5, 1), 45)
        wanted = Vec(5, 1).normalised()
        self.assertAlmostEqual(shot.way.x, wanted.x)
        self.assertAlmostEqual(shot.way.y, wanted.y)

    def test_on_its_target_or_with_no_turn_it_keeps_its_way(self) -> None:
        shot = self.shot()
        shot.home(Vec(0, 0), 45)
        shot.home(Vec(0, 5), 0)
        self.assertEqual(shot.way, Vec(1, 0))

    def test_homing_each_step_it_comes_round_to_hit(self) -> None:
        shot = Shot(Vec(0, 0), Vec(-1, 0), speed=0.1, damage=1, push=0.0, team="them")
        target = fighter(Vec(3, 0))
        for _ in range(200):
            shot.home(target.body.position, 6)
            _shots, landed = advance([shot], OPEN, [target])
            if landed:
                break
        self.assertEqual(target.health, 2, "it turned round and landed")


class FiringTests(unittest.TestCase):
    def test_it_fires_then_waits(self) -> None:
        weapon = Weapon(Launcher(speed=10, damage=2, push=3, wait=0.25, kind="glob"))
        shots = weapon.fire(Vec(1, 1), Vec(0, -5), team="hero")
        self.assertEqual(len(shots), 1)
        shot = shots[0]
        self.assertEqual(
            (shot.position, shot.way, shot.team, shot.kind),
            (Vec(1, 1), Vec(0, -1), "hero", "glob"),
        )
        self.assertAlmostEqual(shot.speed, per_step(10))
        self.assertEqual(shot.knock(), Vec(0, -per_step(3)))
        self.assertEqual(weapon.fire(Vec(1, 1), Vec(0, -1)), [], "waiting")
        for _ in range(steps(0.25)):
            self.assertFalse(weapon.ready)
            weapon.tick()
        self.assertTrue(weapon.ready)
        self.assertEqual(weapon.fire(Vec(1, 1), Vec()), [], "aimed nowhere")

    def test_the_cost_is_paid_or_nothing_fires(self) -> None:
        ammo = Ammo(count=3, most=5)
        weapon = Weapon(Launcher(speed=10, cost=2, wait=0))
        self.assertTrue(weapon.fire(Vec(), Vec(1, 0), pay=ammo.take))
        self.assertEqual(ammo.count, 1)
        self.assertEqual(weapon.fire(Vec(), Vec(1, 0), pay=ammo.take), [], "not enough")
        self.assertEqual(ammo.count, 1)
        self.assertEqual(ammo.refill(10), 4)
        self.assertEqual(ammo.count, 5)
        self.assertTrue(free(99))

    def test_a_spread_fans_out_evenly(self) -> None:
        shots = Launcher(speed=10, count=3, spread=90).shots(Vec(), Vec(1, 0), "")
        angles = [round(math.degrees(math.atan2(s.way.y, s.way.x))) for s in shots]
        self.assertEqual(angles, [-45, 0, 45])


class FlightTests(unittest.TestCase):
    def test_a_wall_stops_it(self) -> None:
        shot = Launcher(speed=per_step_inverse(0.5)).shots(Vec(1, 1), Vec(1, 0), "")
        wall = lambda spot: spot.x > 2
        flying, _ = advance(shot, wall, [])
        flying, _ = advance(flying, wall, [])
        self.assertEqual(len(flying), 1)
        flying, _ = advance(flying, wall, [])
        self.assertEqual(flying, [])

    def test_its_range_ends_it(self) -> None:
        flying = Launcher(speed=12, range=1.0).shots(Vec(), Vec(1, 0), "")
        count = 0
        while flying:
            flying, _ = advance(flying, OPEN, [])
            count += 1
        self.assertEqual(count, steps(1.0 / 12))
        endless = Shot(Vec(), Vec(1, 0), 0.1, 1, 0)
        for _ in range(1000):
            flying, _ = advance([endless], OPEN, [])
        self.assertEqual(flying, [endless], "no range: on until it hits")


class LandingTests(unittest.TestCase):
    def test_it_lands_on_another_team_not_its_own_and_stops(self) -> None:
        friend, foe = fighter(Vec(1.1, 0), team="hero"), fighter(Vec(1.1, 0))
        shots = Launcher(speed=per_step_inverse(1.0), damage=2, push=6, guard=0.2, stun=0.1).shots(
            Vec(), Vec(1, 0), "hero"
        )
        flying, landed = advance(shots, OPEN, [friend, foe])
        self.assertEqual(flying, [])
        self.assertEqual([hit.fighter for hit in landed], [foe])
        self.assertEqual((friend.health, foe.health), (3, 1))
        self.assertTrue(foe.guarded and foe.stunned)
        self.assertAlmostEqual(foe.push.x, per_step(6))

    def test_it_pierces_as_many_as_it_says_once_each(self) -> None:
        line = [fighter(Vec(x, 0)) for x in (1.0, 1.05, 1.1)]
        shots = Launcher(speed=per_step_inverse(1.0), pierce=1).shots(Vec(), Vec(1, 0), "")
        flying, landed = advance(shots, OPEN, line)
        self.assertEqual(len(landed), 2)
        self.assertEqual(flying, [], "spent after two")
        self.assertEqual([f.health for f in line], [2, 2, 3])

    def test_it_penetrates_crits_and_burns_as_its_launcher_says(self) -> None:
        armoured = fighter(Vec(1, 0), health=10)
        armoured.armour = 2
        launcher = Launcher(speed=per_step_inverse(1.0), damage=3, penetration=1,
                            crit_chance=1.0, burn=1.0)  # fmt: skip
        _flying, landed = advance(
            launcher.shots(Vec(), Vec(1, 0), ""), OPEN, [armoured], random.Random(3)
        )
        self.assertEqual(len(landed), 1)
        self.assertTrue(landed[0].crit)
        self.assertEqual(armoured.health, 10 - (6 - 1), "a crit of 6, less armour 2 - 1")
        self.assertTrue(armoured.burning)
        plain = fighter(Vec(1, 0))
        _flying, landed = advance(launcher.shots(Vec(), Vec(1, 0), ""), OPEN, [plain])
        self.assertFalse(landed[0].crit, "no random: no crit")

    def test_a_guarded_fighter_stops_it_unhurt_and_the_fallen_are_passed(self) -> None:
        guarded, fallen = fighter(Vec(1, 0)), fighter(Vec(1, 0), health=0)
        guarded.effects.start(Status.GUARD, 100)
        flying, landed = advance(
            Launcher(speed=per_step_inverse(1.0)).shots(Vec(), Vec(1, 0), ""),
            OPEN,
            [fallen, guarded],
        )
        self.assertEqual((flying, landed), ([], []))
        self.assertEqual(guarded.health, 3)


def per_step_inverse(units_a_step: float) -> float:
    """The speed a second that moves ``units_a_step`` a step."""
    return units_a_step / per_step(1.0)


if __name__ == "__main__":
    unittest.main()
