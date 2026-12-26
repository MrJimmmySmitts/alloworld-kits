"""Tests for a power that takes time to come back."""

from __future__ import annotations

import unittest

from arcadekit.actions import Action
from arcadekit.powers import Power


class Shout(Action[list[str], str]):
    """Say it, to anyone who'll listen."""

    def ready(self, by: list[str]) -> bool:
        """Return whether there's room to."""
        return len(by) < 2

    def land(self, by: list[str]) -> None:
        """Say it."""
        by.append(self.name)


SHOUT = Shout(key="shout", name="Oi")


class PowerTests(unittest.TestCase):
    def test_it_recharges_does_it_and_starts_again(self) -> None:
        power, said = Power(SHOUT, seconds=4 / 120), list[str]()
        self.assertFalse(power.use(said))
        for share in (0.25, 0.5, 0.75):
            power.step()
            self.assertEqual((power.share, power.ready), (share, False))
        for _ in range(3):
            power.step()
        self.assertEqual((power.held, power.ready), (4, True))
        self.assertTrue(power.use(said))
        self.assertEqual((said, power.share), (["Oi"], 0.0))
        self.assertFalse(power.use(said))

    def test_its_not_wasted_when_theres_no_point(self) -> None:
        power, said = Power(SHOUT, seconds=1.0, charged=True), ["a", "b"]
        self.assertFalse(power.use(said))
        self.assertTrue(power.ready)

    def test_one_that_takes_no_time_is_always_ready(self) -> None:
        power, said = Power(SHOUT, seconds=0.0), list[str]()
        self.assertEqual((power.share, power.use(said), power.use(said)), (1.0, True, True))


if __name__ == "__main__":
    unittest.main()
