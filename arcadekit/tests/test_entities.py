"""Tests for what's there in a game: places, sizes, and who's within reach."""

from __future__ import annotations

import unittest

from arcadekit.collide import Ball
from arcadekit.combat import Fighter
from arcadekit.combatants import Combatant
from arcadekit.conditions import Stun
from arcadekit.element import Element
from arcadekit.entities import Entity, in_reach, nearest
from arcadekit.interactables import CHEST, Device
from arcadekit.loot import Pickup
from arcadekit.projectiles import Shot
from arcadekit.vector import Vec

HERE = Vec(2, 2)


class Knight(Combatant):
    """Something with a fighter for its body."""

    def __init__(self, spot: Vec, radius: float) -> None:
        self.fighter = Fighter(Ball(spot, Vec(), radius), 3)


class EntityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.knight = Knight(Vec(5, 2), 0.5)
        self.fighter = Fighter(Ball(Vec(2, 4), Vec(), 0.5), 3)
        self.gem = Pickup(Vec(2, 1), "gem")
        self.shot = Shot(Vec(0, 2), Vec(1, 0), 0.1, 1, 0.0, radius=0.25)
        self.chest = Device("a", CHEST, Vec(9, 9))
        self.all: list[Entity] = [
            self.knight, self.fighter, self.gem, self.shot, self.chest,
        ]  # fmt: skip

    def test_one_question_does_for_them_all_each_by_its_own_size(self) -> None:
        self.assertEqual(in_reach(self.all, HERE, 0.99), [])
        self.assertEqual(in_reach(self.all, HERE, 1.0), [self.gem])
        self.assertEqual(in_reach(self.all, HERE, 1.5), [self.fighter, self.gem])
        self.assertEqual(in_reach(self.all, HERE, 1.75), [self.fighter, self.gem, self.shot])
        self.assertEqual(in_reach(self.all, HERE, 2.5), self.all[:4])

    def test_the_nearest_is_the_one_whose_middle_is_and_the_first_of_two(self) -> None:
        self.assertIs(nearest(self.all, HERE), self.gem)
        self.assertIs(nearest([self.shot, self.fighter], HERE), self.shot)
        self.assertIs(nearest([self.fighter, self.shot], HERE), self.fighter)
        self.assertIsNone(nearest([], HERE))

    def test_the_way_to_one_is_a_length_of_one_or_what_was_asked_right_on_it(self) -> None:
        self.assertEqual(self.knight.way_from(HERE, Vec(0, 1)), Vec(1, 0))
        self.assertEqual(self.gem.way_from(Vec(2, 1), Vec(0, 1)), Vec(0, 1))

    def test_a_combatant_is_where_its_fighter_is_and_as_big(self) -> None:
        self.knight.position, self.knight.radius = Vec(1, 1), 2.0
        self.assertEqual(self.knight.fighter.body.position, Vec(1, 1))
        self.assertEqual(self.knight.fighter.body.radius, 2.0)
        self.knight.fighter.body.position = Vec(7, 7)
        self.assertEqual(self.knight.position, Vec(7, 7))

    def test_effects_and_entities_have_one_root(self) -> None:
        self.assertIsInstance(Stun(1), Element)
        for entity in self.all:
            self.assertIsInstance(entity, Element)


if __name__ == "__main__":
    unittest.main()
