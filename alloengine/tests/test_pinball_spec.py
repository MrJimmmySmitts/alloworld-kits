"""Tests for a game of pinball's spec: what the screens are told of the game."""

from __future__ import annotations

import unittest
from typing import Any
from unittest import mock

from alloengine.pinball import KEYS, pinball_spec
from arcadekit.core import Control
from arcadeshell.spec import GameSpec
from ballkit.tablelook import TableLook


class PinballSpecTests(unittest.TestCase):
    def test_both_sides_of_the_keyboard_and_the_table_flip(self) -> None:
        make, look = mock.Mock(), mock.Mock(spec=TableLook)
        spec: GameSpec[Any] = pinball_spec("p", "P", make, look)
        self.assertEqual((spec.key, spec.name, spec.make), ("p", "P", make))
        self.assertTrue(spec.halves)
        flips = {control: [key for key in KEYS if KEYS[key] is control] for control in Control}
        self.assertEqual(flips[Control.LEFT], ["Left", "A", "Z"])
        self.assertEqual(flips[Control.RIGHT], ["Right", "D", "Slash"])
        self.assertEqual(flips[Control.ACTION], ["Down", "S", "Return", "Enter"])
        self.assertEqual(flips[Control.UP], ["Up", "W"])
        self.assertIs(spec.keys, KEYS)
        sketch, game = mock.Mock(), mock.Mock()
        spec.draw(sketch, game)
        look.draw.assert_called_once_with(sketch, game)

    def test_a_finger_holds_the_plunger_and_taps_to_nudge(self) -> None:
        spec: GameSpec[Any] = pinball_spec("p", "P", mock.Mock(), TableLook())
        said = [(button.label, button.control, button.hold) for button in spec.buttons]
        self.assertEqual(said, [("Launch", Control.ACTION, True), ("Nudge", Control.UP, False)])

    def test_it_says_how_to_launch_until_the_plunger_is_pulled(self) -> None:
        spec: GameSpec[Any] = pinball_spec("p", "P", mock.Mock(), TableLook())
        cases = (
            (True, 0.0, False, True),
            (True, 0.1, False, False),
            (False, 0.0, False, False),
            (True, 0.0, True, False),
        )
        for serving, pull, over, says in cases:
            game: Any = mock.Mock(serving=serving, pull=pull, over=over)
            self.assertIs(spec.waiting(game), says)

    def test_the_game_has_the_last_word(self) -> None:
        spec: GameSpec[Any] = pinball_spec("p", "P", mock.Mock(), TableLook(), ready="Go")
        self.assertEqual(spec.ready, "Go")


if __name__ == "__main__":
    unittest.main()
