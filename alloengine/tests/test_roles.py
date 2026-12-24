"""The roles: one root, and what each says must be written."""

from __future__ import annotations

import random
import unittest

from alloengine import roles
from alloengine.play import Vec, open_world


class RoleTests(unittest.TestCase):
    def test_every_role_is_an_element(self) -> None:
        found = (
            roles.Entity,
            roles.Behaviour,
            roles.Action,
            roles.Effect,
            roles.Rule,
            roles.Piece,
        )
        for role in found:
            self.assertTrue(issubclass(role, roles.Element))

    def test_a_behaviour_steers_an_entity_where_there_are_no_walls(self) -> None:
        class Down(roles.Behaviour):
            def aim(self, here: Vec, world: object) -> Vec:
                return here + Vec(0, 5)

        class Drop(roles.Entity):
            position = Vec(3, 3)

        world = open_world(9.5, 9.5, random.Random(1))
        self.assertEqual(Down().steer(Drop(), world, 0.5), Vec(0, 0.5))
        self.assertTrue(world.grid.open((9, 9)))


if __name__ == "__main__":
    unittest.main()
