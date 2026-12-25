"""Tests for the rules on a pile, one at a time."""

from __future__ import annotations

import unittest

from cardkit.cards import KING, Card, Suit
from cardkit.piles import Pile
from cardkit.placing import (
    Builds,
    Closed,
    Holds,
    Lifts,
    LiftsRun,
    OneByOne,
    OwnSuit,
    PileRule,
    Starts,
    Takes,
)
from cardkit.runs import next_in_suit
from cardkit.solitaire import Dealt, Kind, Solitaire
from cardkit.table import Spot, Table

HERE, NEXT = Spot("pile", 0), Spot("pile", 1)
TWO, THREE, FOUR = (Card(rank, Suit.CLUBS) for rank in (2, 3, 4))
RED = Card(2, Suit.HEARTS)


def table(*cards: Card, down: int = 0, cells: int = 0) -> Table:
    """Return a table with ``cards`` here, the next pile empty, and ``cells`` empty cells."""
    piles = {HERE: Pile(cards, down), NEXT: Pile()}
    return Table(piles | {Spot("cell", number): Pile() for number in range(cells)})


class TakingTests(unittest.TestCase):
    def test_a_plain_rule_takes_anything(self) -> None:
        self.assertTrue(PileRule().takes(table(TWO), HERE, (FOUR, FOUR)))

    def test_builds(self) -> None:
        up = Builds(next_in_suit)
        self.assertTrue(up.takes(table(TWO), HERE, (THREE, RED)), "the lowest of them counts")
        self.assertFalse(up.takes(table(TWO), HERE, (FOUR,)))
        self.assertTrue(up.takes(table(), HERE, (FOUR,)), "an empty one takes any")

    def test_starts(self) -> None:
        king = Card(KING, Suit.CLUBS)
        self.assertTrue(Starts(KING).takes(table(), HERE, (king, TWO)))
        self.assertFalse(Starts(KING).takes(table(), HERE, (TWO, king)))
        self.assertFalse(Starts(2).takes(table(), HERE, (THREE,)), "nor a higher one")
        self.assertTrue(Starts(KING).takes(table(TWO), HERE, (TWO,)), "it's started")

    def test_own_suit_goes_round_again(self) -> None:
        suits = OwnSuit((Suit.CLUBS, Suit.HEARTS))
        for number, card in ((0, TWO), (1, RED), (2, TWO), (3, RED)):
            self.assertTrue(suits.takes(table(), Spot("home", number), (card,)))
            self.assertFalse(suits.takes(table(), Spot("home", number + 1), (card,)))

    def test_takes_and_holds(self) -> None:
        self.assertTrue(Takes(2).takes(table(TWO, TWO), HERE, (TWO, THREE)))
        self.assertFalse(Takes(1).takes(table(), HERE, (TWO, THREE)))
        self.assertTrue(Holds(3).takes(table(TWO), HERE, (TWO, THREE)))
        self.assertFalse(Holds(2).takes(table(TWO), HERE, (TWO, THREE)))

    def test_one_by_one_needs_the_room(self) -> None:
        cards = (FOUR, THREE, TWO, RED)
        for cells, onto, most in ((0, HERE, 2), (1, HERE, 4), (1, NEXT, 2), (0, NEXT, 1)):
            there = table(FOUR, cells=cells)
            fits = [n for n in range(1, 5) if OneByOne().takes(there, onto, cards[:n])]
            self.assertEqual(max(fits), most, f"{cells} cells, onto {onto}")

    def test_closed(self) -> None:
        self.assertFalse(Closed().takes(table(), HERE, (TWO,)))


class LiftingTests(unittest.TestCase):
    def test_a_plain_rule_lifts_all_that_are_face_up(self) -> None:
        self.assertEqual(PileRule().most(table(FOUR, TWO, THREE, down=1), HERE), 2)

    def test_a_run(self) -> None:
        run = LiftsRun(next_in_suit)
        self.assertEqual(run.most(table(RED, THREE, FOUR), HERE), 2)
        self.assertEqual(run.most(table(TWO, THREE, FOUR, down=2), HERE), 1, "face up only")

    def test_the_fewest_any_rule_allows_and_none_off_nothing(self) -> None:
        kind = Kind("pile", rules=(Lifts(2), LiftsRun(next_in_suit)))
        self.assertEqual(kind.most(table(TWO, THREE, FOUR), HERE), 2)
        self.assertEqual(kind.most(table(THREE, RED), HERE), 1)
        self.assertEqual(Kind("pile", rules=(Lifts(1),)).most(table(), HERE), 0)
        self.assertEqual(kind.most(table(TWO, down=1), HERE), 0, "it's face down")


class DescribedTests(unittest.TestCase):
    """What a solitaire makes of loose piles: these move freely, but for one being shut."""

    game = Solitaire((Kind("pile", 2), Kind("shut", rules=(Closed(),))), Dealt("pile", (1, 1)))

    def test_cards_go_to_another_pile_that_is_there_and_open(self) -> None:
        laid = Table({HERE: Pile((TWO, THREE), 1), NEXT: Pile((FOUR,)), Spot("shut"): Pile()})
        self.assertTrue(self.game.allows(laid, HERE, 1, NEXT))
        for to in (HERE, Spot("shut"), Spot("pile", 7)):
            self.assertFalse(self.game.allows(laid, HERE, 1, to))
        made = self.game.made(laid, HERE, 1, NEXT)
        self.assertEqual(made[HERE], Pile((TWO,), 1), "what's under stays face down")

    def test_part_of_a_pile_to_an_empty_one_is_a_move_and_all_of_it_is_not(self) -> None:
        found = [move.size for move in self.game.moves(table(TWO, THREE, FOUR))]
        self.assertEqual(found, [1, 2])

    def test_uneven_piles_dealt_across_get_no_more_than_theirs(self) -> None:
        piles, left = Dealt("pile", (1, 3), across=True).laid((TWO, THREE, FOUR, RED, TWO))
        self.assertEqual([pile.cards for pile in piles], [(TWO,), (THREE, FOUR, RED)])
        self.assertEqual(left, (TWO,))


if __name__ == "__main__":
    unittest.main()
