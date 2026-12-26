"""Tests for a game of bricks' spec: what the screens are told of the game."""

from __future__ import annotations

import unittest
from typing import Any
from unittest import mock

from alloengine.bricks import brick_spec
from arcadeshell.spec import GameSpec
from ballkit.look import BrickLook


class BrickSpecTests(unittest.TestCase):
    def test_the_mouse_and_a_finger_steer_and_a_click_serves(self) -> None:
        make, look = mock.Mock(), mock.Mock(spec=BrickLook)
        spec: GameSpec[Any] = brick_spec("b", "B", make, look)
        self.assertEqual((spec.key, spec.name, spec.make), ("b", "B", make))
        self.assertTrue(spec.follows_mouse and spec.taps and spec.slides and spec.restarts)
        self.assertIn("click", spec.ready)
        self.assertEqual(spec.touch_ready, "Tap to serve")
        self.assertIn("Arrow keys", spec.controls)
        sketch, game = mock.Mock(), mock.Mock()
        spec.draw(sketch, game)
        look.draw.assert_called_once_with(sketch, game)

    def test_it_says_how_to_serve_whenever_a_ball_waits(self) -> None:
        spec: GameSpec[Any] = brick_spec("b", "B", mock.Mock(), BrickLook())
        cases = ((True, False, True), (False, False, False), (True, True, False))
        for serving, over, says in cases:
            game: Any = mock.Mock(serving=serving, over=over)
            self.assertIs(spec.waiting(game), says)

    def test_the_game_has_the_last_word(self) -> None:
        spec: GameSpec[Any] = brick_spec("b", "B", mock.Mock(), BrickLook(), ready="Go", icon="*")
        self.assertEqual((spec.ready, spec.icon), ("Go", "*"))


if __name__ == "__main__":
    unittest.main()
