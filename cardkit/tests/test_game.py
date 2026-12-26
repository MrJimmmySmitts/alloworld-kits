"""Tests for a whole solitaire game: its buttons, keys, clock, notes, frames and ending."""

from __future__ import annotations

import unittest
from typing import Any, cast

from test_solitaire import FREECELL, KLONDIKE, STOCK, SUITS, WASTE, begun, column, home, pile

from arcadekit.core import Control, Phase
from cardkit.advice import ending, stuck
from cardkit.cards import ACE, KING, Card, Suit
from cardkit.frame import UPRIGHT, WIDE
from cardkit.game import KEYS, Setup, SolitaireGame
from cardkit.piles import Pile
from cardkit.proven import Proven
from cardkit.solitaire import homes
from cardkit.table import Spot, Table
from hudkit.buttons import Button
from sketchkit.palette import Palette
from sketchkit.sketch import Sketch

TOPS = "home " * 4
SETUP = Setup(KLONDIKE, ("stock waste . " + TOPS, "column " * 7))
CELLS = Setup(FREECELL, ("cell " * 4 + TOPS, "column " * 8), lambda: Proven((7, 9, 12)))


class Colours:
    """Each colour is a grey, so that they mix."""

    def __getattr__(self, name: str) -> str:
        """Return a grey of its own for the colour asked for."""
        return f"#{sum(map(ord, name)) % 256:02X}8080"


class Notes:
    """A sketch that keeps the words written on it, and counts the rest."""

    def __init__(self) -> None:
        """Note nothing yet."""
        self.colours = cast(Palette, Colours())
        self.words: list[str] = []
        self.shapes: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def text(self, x: float, y: float, words: str, **how: Any) -> None:
        """Note words."""
        del x, y, how
        self.words.append(words)

    def points(self, units: float) -> float:
        """Return ``units`` as they are."""
        return units

    def __getattr__(self, name: str) -> Any:
        """Note any other shape."""

        def shape(*sides: Any, **how: Any) -> None:
            self.shapes.append((name, sides, how))

        return shape


def drawn(game: SolitaireGame) -> Notes:
    """Return ``game``'s drawing."""
    notes = Notes()
    game.draw(cast(Sketch, notes))
    return notes


def laid(game: SolitaireGame, piles: dict[Spot, Pile]) -> SolitaireGame:
    """Return ``game`` with only ``piles`` on its table."""
    top = game.top
    top.play = begun(top.play.solitaire, piles)
    top.ending = ending(top.play.solitaire, top.table)
    top.stuck = stuck(top.play.solitaire, top.table)
    return game


def push(game: SolitaireGame, key: str) -> None:
    """Tap the button ``key``."""
    at = game.page.box_of(key, game.frame.whole).centre
    game.point(at.x, at.y)


def on(game: SolitaireGame, spot: Spot) -> tuple[float, float]:
    """Return a point on the last card at ``spot``."""
    corners = game.top.layout.corners(game.top.table, spot) or [game.top.layout.spots[spot]]
    return corners[-1].x + 1, corners[-1].y + 1


def run(game: SolitaireGame, steps: int) -> None:
    """Play on for ``steps``."""
    for _ in range(steps):
        game.step()


def nearly() -> dict[Spot, Pile]:
    """Return every suit home up to its queen, and the kings in columns."""
    piles = {}
    for n, suit in enumerate(SUITS):
        piles[home(n)] = Pile(tuple(Card(rank, suit) for rank in range(ACE, KING)))
        piles[column(n)] = Pile((Card(KING, suit),))
    return piles


class SetupTests(unittest.TestCase):
    def test_a_seed_picks_a_listed_deal_or_is_its_own(self) -> None:
        self.assertEqual([CELLS.number(seed) for seed in range(4)], [7, 9, 12, 7])
        self.assertEqual(SETUP.number(1234), 1234)
        self.assertEqual(SolitaireGame(1, CELLS).deal, 9)
        self.assertEqual(SolitaireGame(1, CELLS).top.table, FREECELL.deal(9))

    def test_the_usual_homes_go_up_in_suit_in_the_order_given(self) -> None:
        kind = homes((Suit.CLUBS, Suit.HEARTS))
        self.assertEqual((kind.name, kind.count, kind.home), ("home", 2, True))
        empty = Table({Spot("home", n): Pile() for n in range(2)})
        ace = (Card(ACE, Suit.CLUBS),)
        self.assertTrue(kind.takes(empty, Spot("home", 0), ace))
        self.assertFalse(kind.takes(empty, Spot("home", 1), ace))
        self.assertFalse(kind.takes(empty, Spot("home", 0), (Card(2, Suit.CLUBS),)))


class FrameTests(unittest.TestCase):
    def test_everything_is_on_the_table_and_apart_both_ways_up(self) -> None:
        for frame in (WIDE, UPRIGHT):
            for setup in (SETUP, CELLS):
                game = SolitaireGame(1, setup, frame=frame)
                self.assertEqual((game.width, game.height), (frame.width, frame.height))
                layout = game.top.layout
                boxes = [*map(layout.box, layout.spots.values()), *frame.buttons(4)]
                for n, box in enumerate(boxes):
                    self.assertAlmostEqual(box.shared(frame.whole), box.width * box.height)
                    self.assertEqual([box.shared(other) for other in boxes[n + 1 :]],
                                     [0] * (len(boxes) - n - 1))  # fmt: skip

    def test_few_columns_dont_make_giant_cards(self) -> None:
        layout = WIDE.seated(("home", "column column"), {})
        self.assertEqual(layout.card.x, WIDE.widest)

    def test_a_solitaire_can_ask_for_smaller_cards_but_not_bigger(self) -> None:
        rows = ("home", "column column")
        self.assertEqual(WIDE.seated(rows, {}, 12).card.x, 12)
        self.assertEqual(WIDE.seated(rows, {}, 99).card.x, WIDE.widest)
        small = SolitaireGame(1, Setup(KLONDIKE, SETUP.rows, widest=9))
        self.assertEqual(small.top.layout.card.x, 9)

    def test_buttons_go_down_the_side_or_along_the_foot(self) -> None:
        side, foot = WIDE.buttons(3), UPRIGHT.buttons(3)
        self.assertEqual([(box.x, box.y) for box in side], [(150, 26), (150, 37), (150, 48)])
        self.assertEqual({box.y for box in foot}, {137})
        self.assertEqual((foot[0].x, foot[-1].x + foot[-1].width), (2, 98))


class PlayTests(unittest.TestCase):
    def test_the_clock_starts_with_the_first_thing_that_happens(self) -> None:
        game = SolitaireGame(1, SETUP)
        for ask in (game.undo, game.restart, game.finish):
            ask()
        game.point(0.5, 90)  # the bare table
        self.assertIs(game.phase, Phase.READY)
        game.point(*on(game, STOCK))
        self.assertIs(game.phase, Phase.PLAYING)
        self.assertEqual((game.moves, len(game.top.table[WASTE])), (1, 3))

    def test_the_keys(self) -> None:
        game = SolitaireGame(1, SETUP)
        game.press(KEYS["Return"])
        game.press(KEYS["D"])
        self.assertEqual(len(game.top.table[WASTE]), 6)
        game.press(KEYS["Z"])
        self.assertEqual(len(game.top.table[WASTE]), 3)
        game.press(KEYS["H"])
        self.assertTrue(any(game.top.lit()))
        game = laid(SolitaireGame(1, SETUP), nearly())
        game.press(KEYS["F"])
        self.assertTrue(game.top.finishing)
        self.assertIs(KEYS["F"], Control.BOOST)

    def test_the_buttons_undo_restart_and_hint(self) -> None:
        game = SolitaireGame(1, SETUP)
        dealt = game.top.table
        for _ in range(3):
            game.turn()
        push(game, "undo")
        self.assertEqual(len(game.top.table[WASTE]), 6)
        push(game, "restart")
        self.assertEqual(game.top.table, dealt)
        push(game, "hint")
        self.assertTrue(any(game.top.lit()))

    def test_a_button_with_nothing_to_do_takes_the_press_and_does_nothing(self) -> None:
        game = SolitaireGame(1, SETUP)
        push(game, "undo")
        self.assertIs(game.phase, Phase.READY)
        undo, _hint, restart = game.buttons()
        self.assertFalse(undo.live(game) or restart.live(game))
        game.turn()
        self.assertTrue(undo.live(game) and restart.live(game))

    def test_dragging(self) -> None:
        piles = {column(0): pile("7H"), column(1): pile("8S"), column(2): pile("8C")}
        game = laid(SolitaireGame(1, SETUP), piles)
        game.grab(*on(game, column(0)))
        self.assertIsNotNone(game.top.carried)
        game.aim(*on(game, column(2)))
        game.drop(*on(game, column(2)))
        self.assertEqual(game.top.table[column(2)], pile("8C 7H"))
        game.grab(*on(game, column(2)))
        game.lost()
        self.assertIsNone(game.top.carried)
        self.assertEqual(game.moves, 1)

    def test_a_second_button_only_sends_home(self) -> None:
        piles = {column(0): pile("7H"), column(1): pile("8S")}
        game = laid(SolitaireGame(1, SETUP), piles)
        game.point(*on(game, column(0)), alt=True)
        self.assertEqual(game.moves, 0)
        game.point(*on(game, column(0)))
        self.assertEqual(game.moves, 1)


class EndingTests(unittest.TestCase):
    def test_hint_turns_into_finish_which_wins_once_the_last_card_is_home(self) -> None:
        game = laid(SolitaireGame(1, SETUP), nearly())
        self.assertIn("Finish", drawn(game).words)
        push(game, "hint")
        self.assertFalse(game.playable, "it's doing it")
        for _ in range(600):
            if game.over:
                break
            self.assertFalse(game.won)
            game.step()
        self.assertTrue(game.over and game.won)
        self.assertEqual((game.score, game.home, game.top.gliding), (52, 52, set()))
        self.assertIn("Hint", drawn(game).words)
        self.assertFalse(any(button.live(game) for button in game.buttons()))

    def test_once_its_over_nothing_is_offered_even_with_moves_left(self) -> None:
        game = laid(SolitaireGame(1, SETUP), nearly())
        game.point(*on(game, column(0)))
        self.assertIn("Finish", drawn(game).words)
        game.end()
        self.assertFalse(game.playable)
        self.assertNotIn("Finish", drawn(game).words)
        self.assertFalse(any(button.live(game) for button in game.buttons()))

    def test_empty_columns_go_once_its_over_to_make_room(self) -> None:
        game = laid(SolitaireGame(1, SETUP), {})
        before = len(drawn(game).shapes)
        game.start()
        game.end()
        self.assertEqual(before - len(drawn(game).shapes), 7)

    def test_the_score_is_the_cards_home_as_they_go(self) -> None:
        game = laid(SolitaireGame(1, SETUP), {column(0): pile("9S AH"), column(1): pile("8C")})
        game.point(*on(game, column(0)))
        self.assertEqual((game.score, game.home), (1, 1))

    def test_it_says_when_theres_nothing_left_to_do(self) -> None:
        self.assertEqual(SolitaireGame(1, SETUP).note, "")
        game = laid(SolitaireGame(1, SETUP), {column(n): pile("9H", 0) for n in range(7)})
        game.top.stuck = True
        self.assertEqual(game.note, "No moves left: Undo, or Restart")
        game.end()
        self.assertEqual(game.note, "")


class SeenTests(unittest.TestCase):
    def test_it_looks_different_just_when_its_drawn_differently(self) -> None:
        game = SolitaireGame(3, SETUP)
        game.start()
        was, look = drawn(game), game.seen
        acts = [game.turn, game.ask, game.turn, game.undo, game.restart, game.redraw]
        for n in range(600):
            if n % 100 == 50:
                acts[n // 100]()
            game.step()
            now = drawn(game)
            if (now.shapes, now.words) != (was.shapes, was.words):
                self.assertNotEqual(game.seen, look, n)
            was, look = now, game.seen
        run(game, 1)
        self.assertEqual(game.seen, look, "and at rest it's the same")

    def test_a_game_can_say_it_looks_different(self) -> None:
        game = SolitaireGame(1, SETUP)
        look = game.seen
        game.redraw()
        self.assertNotEqual(game.seen, look)

    def test_the_deal_is_written_and_lets_a_press_through(self) -> None:
        game = SolitaireGame(41, SETUP)
        self.assertIn("Deal 41", drawn(game).words)
        found = game.page.find(game.frame.caption, game.frame.whole, game)
        self.assertTrue(found is None or found[0].key != "caption")

    def test_a_game_adds_buttons_of_its_own(self) -> None:
        game = Ringing(1, SETUP)
        self.assertEqual(game.page.box_of("bell", game.frame.whole), WIDE.buttons(4)[3])
        push(game, "bell")
        self.assertEqual(game.rung, 1)
        self.assertIn("Bell", drawn(game).words)


class Ringing(SolitaireGame):
    """A solitaire with a bell."""

    rung = 0

    def buttons(self) -> list[Button[Any]]:
        """Return the usual buttons, and the bell."""
        return [
            *super().buttons(),
            Button("bell", None, "Bell", Ringing.ring, **self.button_looks),
        ]

    def ring(self) -> None:
        """Ring it."""
        self.rung += 1


if __name__ == "__main__":
    unittest.main()
