"""Tests for a solitaire's spec: what the screens are told of the game."""

from __future__ import annotations

import unittest
from typing import Any, cast
from unittest import mock

from alloengine.cards import card_spec, trick_spec
from cardkit.frame import UPRIGHT, WIDE
from cardkit.game import KEYS, Setup, SolitaireGame
from cardkit.placing import Closed, Lifts
from cardkit.solitaire import Dealt, Kind, Solitaire, Stock, homes
from cardkit.trickgame import KEYS as TRICK_KEYS

TURNING = Solitaire(
    (Kind("stock", rules=(Closed(), Lifts(0))), Kind("waste", rules=(Closed(), Lifts(1))), homes(),
     Kind("column", 7, turns_up=True)),
    Dealt("column", up=(1,) * 7, down=range(7)),
    Stock(draw=1),
)  # fmt: skip
SETUP = Setup(TURNING, ("stock waste . " + "home " * 4, "column " * 7))


def make(seed: int, variant: str, player: Any) -> SolitaireGame:
    """Return a deal."""
    del variant, player
    return SolitaireGame(seed, SETUP)


class CardSpecTests(unittest.TestCase):
    def test_it_is_dragged_tapped_and_timed_and_says_what_it_counts(self) -> None:
        spec = card_spec("table", "Table", make)
        game = spec.make(1, "", None)
        self.assertTrue(spec.drags and spec.taps and spec.timed)
        self.assertEqual(spec.counter, "MOVES")
        game.turn()
        assert spec.shown is not None and spec.status is not None
        self.assertEqual((spec.shown(game), spec.status(game)), (1, "0"))
        assert spec.says is not None
        self.assertEqual(spec.says(game), game.note)
        self.assertIs(spec.keys, KEYS)

    def test_it_looks_and_draws_as_the_game_does(self) -> None:
        spec = card_spec("table", "Table", make)
        game = spec.make(1, "", None)
        assert spec.look is not None
        self.assertEqual(spec.look(game), game.seen)
        drawn: list[object] = []
        with mock.patch.object(game, "draw", drawn.append):
            spec.draw(cast(Any, "sketch"), game)
        self.assertEqual(drawn, ["sketch"])

    def test_the_frame_places_the_notes_and_the_game_has_the_last_word(self) -> None:
        self.assertEqual(card_spec("t", "T", make).banner_at, WIDE.banner_at)
        self.assertEqual(card_spec("t", "T", make, UPRIGHT).banner_at, UPRIGHT.banner_at)
        spec = card_spec("t", "T", make, counter="TAPS", icon="*")
        self.assertEqual((spec.counter, spec.icon), ("TAPS", "*"))

    def test_a_match_is_tapped_and_counts_points(self) -> None:
        make_match = mock.Mock()
        spec = trick_spec("match", "Match", make_match, icon="*")
        self.assertTrue(spec.taps and not spec.drags and not spec.timed and not spec.over_banner)
        self.assertEqual((spec.counter, spec.icon, spec.keys), ("POINTS", "*", TRICK_KEYS))
        game = mock.Mock(seen=7)
        assert spec.look is not None
        self.assertEqual(spec.look(game), 7)


if __name__ == "__main__":
    unittest.main()
