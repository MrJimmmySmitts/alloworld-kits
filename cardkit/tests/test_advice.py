"""Tests for advice: hints, where a tap sends a card, when it's stuck, and when it's nearly won."""

from __future__ import annotations

import unittest
from dataclasses import replace

from test_solitaire import FREECELL, KLONDIKE, STOCK, WASTE, begun, column, home, pile
from test_tabletop import LAYOUT

from arcadekit.vector import Vec
from cardkit.advice import (
    CELLS,
    USUAL,
    Advice,
    Fills,
    Homeward,
    Joins,
    OffTheWaste,
    OutOf,
    Tip,
    TurnsUp,
    ending,
    stuck,
)
from cardkit.guided import FINISH_EVERY, Guided
from cardkit.piles import Pile
from cardkit.solitaire import TURN, Move, Solitaire, Stock
from cardkit.table import Spot, Table
from cardkit.tabletop import DOUBLE, HINT, Light

ONE = replace(KLONDIKE, stock=Stock(draw=1))
WITH_CELLS = Advice((*USUAL, *CELLS))
SUITS = "HSDC"  # as the homes stand


def cell(number: int) -> Spot:
    """Return a cell's spot."""
    return Spot("cell", number)


def homes(*heights: int) -> dict[Spot, Pile]:
    """Return the homes built so high: hearts, spades, diamonds, clubs."""
    letters = ["A", *map(str, range(2, 11)), "J", "Q", "K"]
    return {
        home(n): pile(" ".join(f"{rank}{SUITS[n]}" for rank in letters[:height]))
        for n, height in enumerate(heights)
    }


def laid(game: Solitaire, piles: dict[Spot, Pile]) -> Table:
    """Return a table of ``game`` with only ``piles``."""
    return begun(game, piles).now


class TipTests(unittest.TestCase):
    table = laid(FREECELL, {
        column(0): pile("2C 9H 8S", 1), column(1): pile("3C 9D", 1), column(2): pile("9S 8H 7C"),
        column(3): pile("KD"), column(4): pile("10C AH"), cell(0): pile("8C"),
    })  # fmt: skip

    def worth(
        self, tip: Tip, source: Spot, size: int, to: Spot, game: Solitaire = FREECELL
    ) -> int:
        """Return what ``tip`` thinks of a move."""
        return tip.worth(game, self.table, Move(source, size, to))

    def test_going_home_and_better_if_it_turns_one_up(self) -> None:
        self.assertEqual(self.worth(Homeward(), column(4), 1, home(0)), 80)
        self.assertEqual(self.worth(Homeward(), column(1), 1, home(0)), 90)
        self.assertEqual(self.worth(Homeward(), column(4), 1, column(5)), 0)

    def test_turning_a_card_up_the_deepest_first(self) -> None:
        self.assertEqual(self.worth(TurnsUp(), column(0), 2, column(5)), 71)
        self.assertEqual(self.worth(TurnsUp(), column(0), 1, column(5)), 0)
        self.assertEqual(self.worth(TurnsUp(), column(3), 1, column(5)), 0, "it's emptied")

    def test_off_the_waste(self) -> None:
        self.assertEqual(self.worth(OffTheWaste(), WASTE, 1, column(0), KLONDIKE), 50)
        self.assertEqual(self.worth(OffTheWaste(), column(0), 1, column(1), KLONDIKE), 0)
        self.assertEqual(self.worth(OffTheWaste(), WASTE, 1, column(0)), 0, "there's no stock")

    def test_joining_a_pile_from_where_it_was_not_in_order(self) -> None:
        self.assertEqual(self.worth(Joins(), column(3), 1, column(0)), 45, "it empties one")
        self.assertEqual(self.worth(Joins(), column(4), 1, column(0)), 45)
        self.assertEqual(self.worth(Joins(), column(0), 1, column(1)), 0, "it's on a red nine now")
        self.assertEqual(self.worth(Joins(), column(3), 1, column(6)), 0, "nothing's there")
        red = laid(FREECELL, {column(0): pile("9H 8D"), column(1): pile("9C")})
        self.assertEqual(Joins().worth(FREECELL, red, Move(column(0), 1, column(1))), 30)

    def test_out_of_a_cell_and_into_empty_ones(self) -> None:
        self.assertEqual(self.worth(OutOf("cell"), cell(0), 1, column(1)), 60)
        self.assertEqual(self.worth(OutOf("cell"), cell(0), 1, column(6)), 20)
        self.assertEqual(self.worth(OutOf("cell"), cell(0), 1, cell(1)), 0)
        self.assertEqual(self.worth(OutOf("cell"), column(0), 1, column(1)), 0)
        self.assertEqual(self.worth(Fills("column", 15), column(2), 1, column(6)), 15)
        self.assertEqual(self.worth(Fills("column", 15), column(2), 1, column(0)), 0)
        self.assertEqual(self.worth(Fills("column", 15), column(2), 1, cell(1)), 0)

    def test_a_move_is_worth_the_most_any_thinks(self) -> None:
        move = Move(column(1), 1, home(0))
        self.assertEqual(WITH_CELLS.worth(FREECELL, self.table, move), 90)
        self.assertEqual(Advice(()).worth(FREECELL, self.table, move), 0)
        self.assertEqual(Tip().worth(FREECELL, self.table, move), 0)


class HintTests(unittest.TestCase):
    def test_a_card_home_comes_before_turning_the_deepest_up(self) -> None:
        piles = {column(0): pile("2C 7H", 1), column(1): pile("2D 3D 9C 7D", 3),
                 column(2): pile("8S")}  # fmt: skip
        self.assertEqual(Advice().hint(ONE, laid(ONE, piles)), Move(column(1), 1, column(2)))
        piles[column(3)] = pile("AH")
        self.assertEqual(Advice().hint(ONE, laid(ONE, piles)), Move(column(3), 1, home(0)))

    def test_the_stock_only_if_turning_it_leads_somewhere(self) -> None:
        useful = laid(ONE, {column(0): pile("8S"), STOCK: pile("7H 2C 2S", 3)})
        self.assertIs(Advice().hint(ONE, useful), TURN)
        self.assertFalse(stuck(ONE, useful))
        self.assertIsNone(Advice().hint(KLONDIKE, laid(KLONDIKE, {
            column(0): pile("8S"), STOCK: pile("2C 7H 2S", 3)})), "it's never on top")  # fmt: skip
        useless = laid(ONE, {column(0): pile("8S"), STOCK: pile("4H 2C 2S", 3)})
        self.assertIsNone(Advice().hint(ONE, useless))
        self.assertTrue(stuck(ONE, useless))

    def test_a_card_face_down_is_never_given_away(self) -> None:
        for under in ("AH", "KD"):
            piles = {column(0): pile(f"{under} 7H", 1), column(1): pile("8S"),
                     column(2): pile("3C 5D", 1), column(3): pile("6C")}  # fmt: skip
            self.assertEqual(Advice().hint(ONE, laid(ONE, piles)), Move(column(0), 1, column(1)))

    def test_a_useless_move_is_no_hint_but_it_is_not_stuck(self) -> None:
        table = laid(ONE, {column(0): pile("8S 7H"), column(1): pile("8C")})
        self.assertIsNone(Advice().hint(ONE, table))
        self.assertFalse(stuck(ONE, table))
        turning = table.put({STOCK: pile("2C", 1)})
        self.assertIsNone(Advice().hint(ONE, turning), "nor is a card that goes nowhere")


class BestPlaceTests(unittest.TestCase):
    def test_home_then_a_column_with_cards_then_an_empty_one_then_a_cell(self) -> None:
        table = laid(FREECELL, {**homes(1), column(0): pile("9S 2H"), column(2): pile("3C")})
        wanted = [home(0), column(2), column(1), cell(0), None]
        changes: list[dict[Spot, Pile]] = [
            {home(0): Pile()},
            {column(2): pile("9C")},
            {column(n): pile("KC") for n in range(1, 8)},
            {cell(n): pile("KD") for n in range(4)},
            {},
        ]
        for spot, change in zip(wanted, changes, strict=True):
            move = Advice().best_place(FREECELL, table, column(0), 1)
            self.assertEqual(move and move.to, spot)
            table = table.put(change)

    def test_a_whole_pile_stays_rather_than_go_to_an_empty_one(self) -> None:
        self.assertIsNone(
            Advice().best_place(ONE, laid(ONE, {column(0): pile("KS")}), column(0), 1)
        )
        two = laid(ONE, {column(0): pile("QH KS")})
        self.assertEqual(
            Advice().best_place(ONE, two, column(0), 1), Move(column(0), 1, column(1))
        )


class EndingTests(unittest.TestCase):
    def test_nothing_is_finished_while_a_card_lies_face_down(self) -> None:
        nearly = homes(13, 13, 13, 11)
        self.assertIsNone(ending(ONE, laid(ONE, {**nearly, column(0): pile("KC QC", 1)})))
        moves = ending(ONE, laid(ONE, {**nearly, column(0): pile("KC QC")}))
        self.assertEqual(moves, [Move(column(0), 1, home(3))] * 2)

    def test_the_stock_is_turned_for_the_last_cards(self) -> None:
        piles = {**homes(13, 13, 13, 10), STOCK: pile("QC KC", 2), WASTE: pile("JC")}
        moves = ending(ONE, laid(ONE, piles))
        assert moves is not None
        self.assertEqual((moves.count(TURN), len(moves)), (2, 5))

    def test_one_in_the_way_or_never_on_top_means_there_is_still_a_game(self) -> None:
        nearly = homes(13, 13, 13, 11)
        self.assertIsNone(ending(FREECELL, laid(FREECELL, {**nearly, column(0): pile("QC KC")})))
        three = {**homes(13, 13, 13, 10), STOCK: pile("KC JC QC", 3)}
        self.assertIsNone(ending(KLONDIKE, laid(KLONDIKE, three)))

    def test_one_already_won_takes_no_moves(self) -> None:
        self.assertEqual(ending(ONE, laid(ONE, homes(13, 13, 13, 13))), [])


class GuidedTests(unittest.TestCase):
    """A Klondike laid out as test_tabletop's: cards 10 by 15, 11 apart, the columns at 17."""

    def top(self, piles: dict[Spot, Pile]) -> Guided:
        """Return it with only ``piles``."""
        return Guided(begun(ONE, piles), LAYOUT)

    def on(self, spot: Spot) -> Vec:
        """Return a point on the card at the foot of the pile at ``spot``."""
        return LAYOUT.spots[spot] + Vec(1, 1)

    def test_a_tap_sends_a_card_where_it_is_best(self) -> None:
        top = self.top({column(0): pile("9H"), column(1): pile("10S")})
        self.assertTrue(top.tap(self.on(column(0))))
        self.assertEqual(top.table[column(1)], pile("10S 9H"))
        self.assertFalse(top.tap(Vec(75, 79)), "the bare table")
        self.assertFalse(top.tap(self.on(column(0))), "nothing's there")
        self.assertEqual(top.play.made, 1)

    def test_a_tap_meant_for_home_goes_nowhere_else(self) -> None:
        top = self.top({column(0): pile("9H"), column(1): pile("10S"), column(2): pile("AS")})
        self.assertFalse(top.tap(self.on(column(0)), home=True))
        self.assertIn(Light.REFUSED, top.lit()[0].values())
        self.assertTrue(top.tap(self.on(column(2)), home=True))
        top = self.top({**homes(2), column(0): pile("3S")})
        self.assertFalse(top.tap(self.on(home(0))), "a card home stays")

    def test_a_double_tap_sends_one_card(self) -> None:
        top = self.top({column(0): pile("2S AS")})
        self.assertTrue(top.tap(self.on(column(0)) + Vec(0, 6)))
        self.assertFalse(top.tap(self.on(column(0))))
        for _ in range(DOUBLE):
            top.step()
        self.assertTrue(top.tap(self.on(column(0))))

    def test_a_tap_on_the_stock_turns_it(self) -> None:
        top = self.top({STOCK: pile("2C 3C", 2)})
        for _ in range(2):
            self.assertTrue(top.tap(self.on(STOCK)), "as fast as they like")
        self.assertEqual(top.table[WASTE], pile("3C 2C"))
        self.assertTrue(top.turn())

    def test_a_hint_is_lit_or_said_to_be_missing_for_a_while(self) -> None:
        top = self.top({column(0): pile("9H"), column(1): pile("10S")})
        self.assertEqual(top.ask(), Move(column(0), 1, column(1)))
        self.assertEqual((len(top.lit()[0]), top.no_hint), (2, False))
        top = self.top({column(0): pile("9H")})
        self.assertFalse(top.no_hint)
        self.assertIsNone(top.ask())
        self.assertTrue(top.no_hint and top.stuck)
        for _ in range(HINT):
            top.step()
        self.assertFalse(top.no_hint)

    def test_it_finishes_one_card_after_another_and_cannot_be_stopped(self) -> None:
        top = self.top({**homes(13, 13, 13, 10), column(0): pile("QC JC"), STOCK: pile("KC", 1)})
        self.assertTrue(top.pick_up(self.on(column(0)) + Vec(0, 6)))
        self.assertTrue(top.finish())
        self.assertIsNone(top.carried)
        self.assertFalse(top.finish())
        for sent in range(1, 5):
            for _ in range(FINISH_EVERY):
                self.assertEqual(top.play.made, sent - 1)
                top.step()
            self.assertEqual(top.play.made, sent)
            stops = (top.undo, top.restart, top.turn, lambda: top.tap(self.on(column(0))),
                     lambda: top.pick_up(self.on(column(0))))  # fmt: skip
            self.assertFalse(any(stop() for stop in stops))
            self.assertIsNone(top.ask())
        self.assertTrue(ONE.won(top.table))
        for _ in range(FINISH_EVERY):
            top.step()

    def test_it_only_finishes_when_the_rest_is_tidying_up(self) -> None:
        top = self.top({column(0): pile("9H"), column(1): pile("10S")})
        self.assertFalse(top.finish())
        self.assertIsNone(top.ending)

    def test_what_it_knows_is_worked_out_again_after_a_move(self) -> None:
        top = self.top({**homes(13, 13, 13, 12), STOCK: pile("KC", 1), column(0): pile("KD")})
        self.assertIsNone(top.ending)
        top = self.top({**homes(13, 13, 13, 11), column(0): pile("KC", 0), column(1): pile("QC")})
        top.do(Move(column(1), 1, home(3)))
        self.assertEqual(top.ending, [Move(column(0), 1, home(3))])
        top.undo()
        self.assertEqual(len(top.ending or ()), 2)


if __name__ == "__main__":
    unittest.main()
