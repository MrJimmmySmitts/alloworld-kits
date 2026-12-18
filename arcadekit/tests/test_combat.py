"""Fights: hits and guarding, healing, knockback through walls, and the melee arc."""

from __future__ import annotations

import unittest

from arcadekit.collide import Ball, Box
from arcadekit.combat import Arc, Fighter, Status, heal, hurt, moved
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
