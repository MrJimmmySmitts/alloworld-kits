"""Tests for arcadekit.conditions, and the effects a game makes of its own."""

from __future__ import annotations

import unittest
from collections.abc import Iterable
from dataclasses import dataclass, field

from arcadekit.collide import Ball
from arcadekit.combat import Fighter, hurt
from arcadekit.conditions import Burn, Shield, Slow, Status, Stun, effects, pace
from arcadekit.core import steps
from arcadekit.effects import Effect, Host, Wearing, Worn
from arcadekit.projectiles import Launcher, advance
from arcadekit.vector import Vec


def someone(health: int = 10, burns: int = 1) -> Fighter:
    return Fighter(Ball(Vec(), Vec(), 0.5), health, "foes", burns=burns)


@dataclass
class Rot(Wearing):
    """A game's own: every step, each of its doses takes 2."""

    key = "rot"
    turn = 1
    doses: list[str] = field(default_factory=list)

    def due(self) -> bool:
        return True

    def harms(self, host: Host) -> Iterable[tuple[int, object]]:
        return [(2, dose) for dose in self.doses]


class MeetingTests(unittest.TestCase):
    def test_nothing_is_an_effect_without_a_kind(self) -> None:
        with self.assertRaises(TypeError):
            Effect(3)  # type: ignore[abstract]

    def test_the_longer_stun_stays(self) -> None:
        on = effects()
        for length, left in ((5, 5), (3, 5), (8, 8), (0, 8)):
            on.put(Stun(length))
            self.assertEqual(on.left[Status.STUNNED], left)

    def test_one_with_no_steps_isnt_put_on(self) -> None:
        on = effects()
        on.put(Stun(0))
        self.assertFalse(on.on(Status.STUNNED))

    def test_the_stronger_slow_stays_whatever_its_length(self) -> None:
        on = effects()
        self.assertEqual(pace(on), 1.0)
        for share, length, stays in ((0.5, 10, (0.5, 10)), (0.8, 90, (0.5, 10)),
                                     (0.5, 20, (0.5, 20)), (0.2, 3, (0.2, 3))):  # fmt: skip
            on.put(Slow(length, share))
            self.assertEqual((pace(on), on.left[Status.SLOWED]), stays)

    def test_a_slow_is_a_share(self) -> None:
        self.assertEqual((Slow(1, -3).share, Slow(1, 7).share), (0.0, 1.0))

    def test_an_endless_one_outlasts_any_other(self) -> None:
        on, shield = effects(), Shield.until_hit()
        on.put(Shield(50, charges=1))
        on.put(shield)
        on.put(Shield(999, charges=1))
        for _ in range(1000):
            on.tick()
        self.assertIs(on.get(Status.SHIELDED), shield)

    def test_a_copy_goes_its_own_way(self) -> None:
        one = effects()
        one.put(Stun(5))
        other = one.copied()
        one.tick()
        self.assertEqual((one.left[Status.STUNNED], other.left[Status.STUNNED]), (4, 5))

    def test_only_some_can_be_counted_down(self) -> None:
        on = effects()
        on.put(Stun(5))
        on.put(Slow(5))
        on.tick(Status.STUNNED)
        self.assertEqual(dict(on.left), {Status.STUNNED: 4, Status.SLOWED: 5})


class WearingTests(unittest.TestCase):
    def test_a_burn_takes_what_the_fighter_says_and_credits_whose_it_is(self) -> None:
        target = someone(100, burns=7)
        hurt(target, 0, burn=1.0, by="a torch")
        worn = [each for _ in range(steps(1.0)) for each in target.effects.step(target)]
        self.assertEqual(worn, [Worn(Status.BURNING, 7, "a torch")] * 2)
        self.assertEqual((target.health, target.burning), (86, False))

    def test_a_burn_goes_out_with_who_its_on(self) -> None:
        target = someone(3, burns=7)
        target.effects.put(Burn(steps(1.0)))
        worn = [each for _ in range(steps(0.6)) for each in target.effects.step(target)]
        self.assertEqual([each.lost for each in worn], [3], "no more than they had")
        self.assertFalse(target.alive or target.burning)

    def test_a_games_own_acts_in_its_turn(self) -> None:
        target = someone(5, burns=4)
        target.effects.put(Rot(9, doses=["a", "b"]))
        target.effects.put(Burn(1))
        self.assertEqual(
            target.effects.step(target), [Worn(Status.BURNING, 4), Worn("rot", 1, "a"),
                                          Worn("rot", 0, "b")],
        )  # fmt: skip
        self.assertFalse(target.effects.on("rot"))


class ShieldTests(unittest.TestCase):
    def test_a_shield_takes_a_hit_and_leaves_only_the_guard(self) -> None:
        target = someone()
        target.effects.put(Shield.until_hit())
        self.assertTrue(hurt(target, 5, Vec(1, 0), guard=0.1, stun=1.0, burn=1.0))
        self.assertEqual((target.health, target.push), (10, Vec()))
        self.assertEqual((target.stunned, target.burning, target.guarded), (False, False, True))
        self.assertFalse(target.shielded)

    def test_a_guard_spares_the_shield(self) -> None:
        target = someone()
        target.effects.put(Shield.until_hit())
        target.effects.start(Status.GUARD, 5)
        self.assertFalse(hurt(target, 5))
        self.assertTrue(target.shielded)

    def test_a_shield_can_take_several(self) -> None:
        target = someone()
        target.effects.put(Shield.until_hit(2))
        for left in (10, 10, 5):
            hurt(target, 5)
            self.assertEqual(target.health, left)

    def test_a_shot_says_what_it_took_and_whether_a_shield_did(self) -> None:
        target = someone(3)
        target.effects.put(Shield.until_hit())
        for took in ((0, True), (3, False)):
            shots = Launcher(speed=1.0, damage=5).shots(Vec(), Vec(1, 0), "ours")
            _, (hit,) = advance(shots, lambda _: False, [target])
            self.assertEqual((hit.lost, hit.blocked), took)


if __name__ == "__main__":
    unittest.main()
