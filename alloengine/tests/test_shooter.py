"""A shooter: it does any action that shoots, with its own launcher, when its wait is over."""

from __future__ import annotations

import unittest
from typing import Any

from alloengine.fight import Launcher, Load, Shoot, advance
from alloengine.play import Vec, steps
from alloengine.shooter import Shooter

SPIT: Shoot[Any, str] = Shoot(key="spit", name="Spit")
HEAVY: Shoot[Any, str] = Shoot(key="heavy", name="Heavy", load=Load(damage=3, wait=2))


UP = Vec(0, -1)


def shooter(way: Vec = UP, team: str = "us") -> Shooter:
    return Shooter(
        Vec(5, 5), 0.5, 3, team=team, launcher=Launcher(12, damage=2, wait=0.5), way=way
    )


class ShooterTests(unittest.TestCase):
    def test_it_shoots_its_way_for_its_team_then_waits(self) -> None:
        one = shooter()
        (shot,) = one.does(SPIT)
        self.assertEqual((shot.position, shot.way, shot.team), (Vec(5, 5), Vec(0, -1), "us"))
        self.assertEqual(shot.damage, 2)
        self.assertEqual(list(one.does(SPIT)), [])
        for _ in range(steps(0.5)):
            one.tick()
        self.assertEqual(len(one.does(SPIT)), 1)

    def test_an_action_loads_its_launcher_and_leaves_its_own_as_it_was(self) -> None:
        one = shooter()
        (shot,) = one.does(HEAVY)
        self.assertEqual((shot.damage, one.weapon.waiting), (6, steps(1.0)))
        self.assertEqual(one.own.damage, 2)

    def test_aiming_nowhere_it_doesnt_shoot(self) -> None:
        self.assertEqual(list(shooter(Vec()).does(SPIT)), [])

    def test_stronger_ones_hit_harder(self) -> None:
        class Strong(Shooter):
            def power(self, tags: tuple[Any, ...]) -> float:
                return 2.0

        (shot,) = Strong(
            Vec(), 1, 1, team="us", launcher=Launcher(1, damage=2), way=Vec(1, 0)
        ).does(SPIT)
        self.assertEqual(shot.damage, 4)

    def test_what_it_shoots_lands_on_the_other_side(self) -> None:
        us, them = shooter(Vec(1, 0)), shooter(team="them")
        them.position = Vec(7, 5)
        flying = list(us.does(SPIT))
        for _ in range(steps(0.3)):
            flying, landed = advance(flying, lambda _spot: False, [us.fighter, them.fighter])
            if landed:
                break
        self.assertEqual((us.fighter.health, them.fighter.health), (3, 1))


if __name__ == "__main__":
    unittest.main()
