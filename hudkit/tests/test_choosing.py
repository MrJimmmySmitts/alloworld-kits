"""Tests for the button that turns to the next thing opened."""

from __future__ import annotations

import unittest

from arcadekit.unlocks import Unlock, Unlocks
from hudkit.choosing import Chooser

CAP = Unlock("cap", "Cap")
HATS = Unlocks("hat", (CAP, Unlock("bowler", "Bowler", 3), Unlock("crown", "Crown", 5)))


class Player:
    """Someone with a hat on."""

    def __init__(self, level: int, hat: str = "cap") -> None:
        """Start at ``level``."""
        self.level, self.hat, self.busy = level, hat, False
        self.put_on: list[str] = []

    def wear(self, hat: str) -> None:
        """Put ``hat`` on."""
        self.hat = hat
        self.put_on.append(hat)


BUTTON = Chooser[Player](
    "hat", None, "Hat", HATS, level=lambda who: who.level, picked=lambda who: who.hat,
    pick=Player.wear, live=lambda who: not who.busy,
)  # fmt: skip


class ChooserTests(unittest.TestCase):
    def test_it_waits_and_says_when_the_next_opens(self) -> None:
        for level in (1, 2):
            self.assertEqual(BUTTON.under(Player(level)), "New at level 3")
            self.assertFalse(BUTTON.live(Player(level)))

    def test_it_names_the_one_in_play_once_there_is_a_choice(self) -> None:
        who = Player(3)
        self.assertEqual(BUTTON.under(who), "Cap")
        self.assertTrue(BUTTON.live(who))
        who.busy = True
        self.assertFalse(BUTTON.live(who))

    def test_each_tap_turns_to_the_next_open_and_round(self) -> None:
        who = Player(5)
        for _ in range(3):
            BUTTON.tapped(who)
        self.assertEqual(who.put_on, ["bowler", "crown", "cap"])
        who = Player(4)
        BUTTON.tapped(who)
        BUTTON.tapped(who)
        self.assertEqual(who.put_on, ["bowler", "cap"], "never one that's not open")

    def test_with_nothing_else_nothing_is_picked(self) -> None:
        who = Player(1)
        BUTTON.tapped(who)
        self.assertEqual(who.put_on, [])
        only = Chooser[Player]("hat", None, "Hat", Unlocks("hat", (Unlock("cap", "Cap"),)),
                               level=lambda who: who.level, picked=lambda who: who.hat,
                               pick=Player.wear)  # fmt: skip
        self.assertEqual(only.under(who), "Cap", "there's none to wait for")
        self.assertTrue(only.live(who))


if __name__ == "__main__":
    unittest.main()
