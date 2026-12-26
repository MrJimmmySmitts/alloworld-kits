"""Tests for a trek's spec: what the screens are told of the game."""

from __future__ import annotations

import unittest
from typing import Any
from unittest import mock

from alloengine.trek import trek_spec
from arcadeshell.spec import GameSpec


class TrekSpecTests(unittest.TestCase):
    def test_arrows_lead_it_on_either_screen(self) -> None:
        make, draw = mock.Mock(), mock.Mock()
        spec: GameSpec[Any] = trek_spec("t", "T", make, draw)
        self.assertEqual((spec.key, spec.name, spec.make, spec.draw), ("t", "T", make, draw))
        self.assertTrue(spec.pad and spec.taps and spec.restarts)
        self.assertFalse(spec.slides or spec.drags)
        self.assertIn("arrow", spec.ready)

    def test_the_game_has_the_last_word(self) -> None:
        spec: GameSpec[Any] = trek_spec("t", "T", mock.Mock(), mock.Mock(), ready="Go")
        self.assertEqual(spec.ready, "Go")


if __name__ == "__main__":
    unittest.main()
