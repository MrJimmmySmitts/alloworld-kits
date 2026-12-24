"""Tests for actions: one, done by anyone, as hard as they're strong."""

from __future__ import annotations

import unittest
from dataclasses import FrozenInstanceError, dataclass, field
from typing import Any

from arcadekit.actions import Action, Doer, Load, Shoot
from arcadekit.element import Element
from arcadekit.projectiles import Launcher
from arcadekit.vector import Vec

PLAIN = Launcher(speed=10.0, damage=10, wait=0.5, cost=4, range=8.0, guard=1.0, stun=0.5, kind="x")


@dataclass
class Someone:
    """Whoever's doing it: twice as strong at what's hot."""

    aimed: bool = True
    position: Vec = field(default_factory=Vec)
    way: Vec = field(default_factory=lambda: Vec(1.0, 0.0))
    shot: list[Launcher] = field(default_factory=list)

    def power(self, tags: tuple[str, ...]) -> float:
        """Return its power."""
        return 2.0 if "hot" in tags else 1.0

    def armed(self, load: Load, tags: tuple[str, ...]) -> Launcher:
        """Return its launcher, loaded."""
        return load.on(PLAIN, self.power(tags), seeker="curver")

    def loose(self, action: Action[Any, Any]) -> None:
        """Note what's shot."""
        self.shot.append(action.launcher(self))


@dataclass
class Lamp:
    """Someone who can't aim or shoot, only be lit."""

    oil: int = 1
    lit: bool = False


class Light(Action[Lamp, str]):
    """Lights a lamp."""

    def ready(self, by: Lamp) -> bool:
        """Return whether it has oil."""
        return by.oil > 0

    def land(self, by: Lamp) -> None:
        """Light it."""
        by.oil, by.lit = by.oil - 1, True


class ActionTests(unittest.TestCase):
    """What an action is, and doing one."""

    def test_an_action_is_an_element_that_must_say_what_it_does_and_never_changes(self) -> None:
        self.assertTrue(issubclass(Action, Element))
        with self.assertRaises(TypeError):
            Action(key="none", name="None")  # type: ignore[abstract]
        shoot: Shoot[Doer[str], str] = Shoot(key="shoot", name="Shoot")
        with self.assertRaises(FrozenInstanceError):
            shoot.key = "other"  # type: ignore[misc]

    def test_anyone_can_do_one_that_asks_only_what_they_can_do(self) -> None:
        light, lamp = Light(key="light", name="Light"), Lamp()
        self.assertTrue(light.ready(lamp))
        light.land(lamp)
        self.assertEqual((lamp, light.ready(lamp)), (Lamp(oil=0, lit=True), False))

    def test_shooting_needs_something_to_aim_at_and_goes_as_its_doer_is_strong(self) -> None:
        by = Someone()
        plain: Shoot[Doer[str], str] = Shoot(key="plain", name="Plain")
        hot: Shoot[Doer[str], str] = Shoot(key="hot", name="Hot", tags=("hot",))
        self.assertFalse(plain.ready(Someone(aimed=False)))
        self.assertTrue(plain.ready(by))
        plain.land(by)
        hot.land(by)
        self.assertEqual([each.damage for each in by.shot], [10, 20])
        self.assertEqual(by.shot[0], PLAIN, "an empty load changes nothing")


class LoadTests(unittest.TestCase):
    """What a load makes of a launcher."""

    def test_each_part_of_a_load_is_times_the_launchers(self) -> None:
        load = Load(damage=2.5, wait=2.0, cost=0.6, radius=3.0, speed=0.5, far=3.0, hold=0.5)
        made = load.on(PLAIN)
        self.assertEqual((made.damage, made.wait, made.cost, made.speed), (25, 1.0, 2, 5.0))
        self.assertEqual((made.range, made.guard, made.stun, made.kind), (3.0, 0.5, 0.25, "x"))
        self.assertAlmostEqual(made.radius, 0.3)

    def test_the_weakest_still_does_one_and_one_that_seeks_is_of_the_curving_kind(self) -> None:
        self.assertEqual(Load(damage=0.001).on(PLAIN).damage, 1)
        self.assertEqual(Load(seeks=True).on(PLAIN, seeker="curver").kind, "curver")


if __name__ == "__main__":
    unittest.main()
