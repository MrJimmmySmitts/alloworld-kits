"""Tests for a tower defence's spec: what the screens are told of the game."""

from __future__ import annotations

import unittest
from typing import Any
from unittest import mock

from alloengine.defence import defence_spec
from defensekit.frame import Shows, upright, wide
from defensekit.playing import KEYS


class DefenceSpecTests(unittest.TestCase):
    def test_it_is_tapped_follows_the_mouse_and_counts_lives(self) -> None:
        make = mock.Mock()
        spec = defence_spec("t", "T", make, wide(24, 16, Shows(2)))
        self.assertTrue(spec.taps and spec.follows_mouse and not spec.over_banner)
        self.assertEqual((spec.make, spec.keys, spec.status_caption), (make, KEYS, "LIVES"))
        game: Any = mock.Mock(lives=7, note="One got through.")
        assert spec.status is not None and spec.says is not None
        self.assertEqual((spec.status(game), spec.says(game)), ("7", "One got through."))
        sketch: Any = object()
        spec.draw(sketch, game)
        game.draw.assert_called_once_with(sketch)

    def test_the_frame_places_the_notes_and_the_game_has_the_last_word(self) -> None:
        frame = upright(24, 16, Shows(2))
        spec = defence_spec("t", "T", mock.Mock(), frame, icon="*", status_caption="PATIENCE")
        self.assertEqual(
            (spec.banner_at, spec.icon, spec.status_caption), (frame.banner_at, "*", "PATIENCE")
        )


if __name__ == "__main__":
    unittest.main()
