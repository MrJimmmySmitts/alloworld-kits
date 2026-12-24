"""Tests for rules: those in force, told of a game's moments in turn."""

from __future__ import annotations

import unittest

from arcadekit.element import Element
from arcadekit.rules import Rule, Rules


class Curse(Rule):
    """A game's own: its moments, at which it does nothing."""

    def entered(self, told: list[str], room: str) -> None:
        """The hero's come into ``room``."""

    def harm(self, *, by: int = 1) -> int:
        """Return how much harm it does."""
        del by
        return 0

    def stops(self, told: list[str]) -> bool:
        """Return whether it stops the rest."""
        del told
        return False


class Cold(Curse):
    """Tells who's come in, and hurts."""

    def entered(self, told: list[str], room: str) -> None:
        """Note it."""
        told.append(f"cold {room}")

    def harm(self, *, by: int = 1) -> int:
        """Return twice as much."""
        return 2 * by


class Dark(Curse):
    """Tells who's come in, and stops the rest."""

    def entered(self, told: list[str], room: str) -> None:
        """Note it."""
        told.append(f"dark {room}")

    def stops(self, told: list[str]) -> bool:
        """Note it was asked, and say so."""
        told.append("asked")
        return True


class RuleTests(unittest.TestCase):
    """Those in force, told and asked."""

    def test_a_rule_is_an_element(self) -> None:
        self.assertTrue(issubclass(Rule, Element))

    def test_each_is_told_in_order_and_does_its_own(self) -> None:
        told: list[str] = []
        rules: Rules[Curse] = Rules([Cold(), Curse(), Dark()])
        rules.tell(Curse.entered, told, "hall")
        self.assertEqual(told, ["cold hall", "dark hall"])
        self.assertEqual((len(rules), [type(rule) for rule in rules]), (3, [Cold, Curse, Dark]))

    def test_one_in_force_twice_counts_twice(self) -> None:
        cold = Cold()
        rules: Rules[Curse] = Rules([cold, cold, Dark()])
        self.assertEqual(list(rules.ask(Curse.harm, by=3)), [6, 6, 0])
        self.assertEqual(sum(Rules[Curse]().ask(Curse.harm)), 0, "none in force")

    def test_no_more_are_asked_once_one_has_said_yes(self) -> None:
        told: list[str] = []
        rules: Rules[Curse] = Rules([Cold(), Dark(), Dark()])
        self.assertTrue(any(rules.ask(Curse.stops, told)))
        self.assertEqual(told, ["asked"])


if __name__ == "__main__":
    unittest.main()
