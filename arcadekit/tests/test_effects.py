"""Tests for arcadekit.effects: timed effects counted in steps, with charges."""

from __future__ import annotations

import unittest
from enum import Enum

from arcadekit.core import STEPS_A_SECOND
from arcadekit.effects import Effects


class Boon(Enum):
    HASTE = "haste"
    SHIELD = "shield"
    STUN = "stun"


class EffectsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.effects: Effects[Boon] = Effects()

    def test_an_effect_lasts_its_steps_then_ends(self) -> None:
        self.effects.start(Boon.HASTE, 3)
        for _ in range(2):
            self.effects.tick()
            self.assertTrue(self.effects.on(Boon.HASTE))
        self.effects.tick()
        self.assertFalse(self.effects.on(Boon.HASTE))

    def test_starting_again_starts_afresh(self) -> None:
        self.effects.start(Boon.HASTE, 2)
        self.effects.tick()
        self.effects.start(Boon.HASTE, 2)
        self.effects.tick()
        self.assertTrue(self.effects.on(Boon.HASTE))

    def test_no_steps_starts_nothing(self) -> None:
        self.effects.start(Boon.HASTE, 0)
        self.assertFalse(self.effects.on(Boon.HASTE))

    def test_charges_are_spent_and_the_last_ends_it(self) -> None:
        self.effects.start(Boon.SHIELD, 100, charges=2)
        self.assertTrue(self.effects.use(Boon.SHIELD))
        self.assertEqual(self.effects.charges_left(Boon.SHIELD), 1)
        self.assertTrue(self.effects.use(Boon.SHIELD))
        self.assertFalse(self.effects.on(Boon.SHIELD))
        self.assertFalse(self.effects.use(Boon.SHIELD), "nothing left to use")
        self.assertEqual(self.effects.charges_left(Boon.SHIELD), 0)

    def test_running_out_of_time_drops_the_charges(self) -> None:
        self.effects.start(Boon.SHIELD, 1, charges=3)
        self.effects.tick()
        self.assertEqual(self.effects.charges_left(Boon.SHIELD), 0)

    def test_an_effect_without_charges_is_only_checked(self) -> None:
        self.effects.start(Boon.STUN, 5)
        self.assertTrue(self.effects.use(Boon.STUN))
        self.assertTrue(self.effects.on(Boon.STUN))

    def test_restarting_without_charges_clears_old_ones(self) -> None:
        self.effects.start(Boon.SHIELD, 10, charges=2)
        self.effects.start(Boon.SHIELD, 10)
        self.assertEqual(self.effects.charges_left(Boon.SHIELD), 0)

    def test_shown_in_order_with_seconds_rounded_up(self) -> None:
        self.effects.start(Boon.STUN, 1)
        self.effects.start(Boon.HASTE, STEPS_A_SECOND + 1)
        self.assertEqual(self.effects.shown(Boon), [(Boon.HASTE, 2), (Boon.STUN, 1)])
        self.assertEqual(self.effects.seconds_left(Boon.SHIELD), 0)

    def test_end_stops_one_at_once(self) -> None:
        self.effects.start(Boon.HASTE, 10)
        self.effects.end(Boon.HASTE)
        self.effects.end(Boon.SHIELD)  # off already: nothing
        self.assertFalse(self.effects.on(Boon.HASTE))


if __name__ == "__main__":
    unittest.main()
