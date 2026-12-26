"""Tests for solitaires described by their rules: Klondike, FreeCell, and ones with two packs."""

from __future__ import annotations

import unittest

from arcadekit.turns import Turns
from cardkit.cards import ACE, KING, LETTERS, Card, Suit, deck
from cardkit.dealing import shuffled
from cardkit.piles import Pile
from cardkit.placing import (
    Builds,
    Closed,
    Holds,
    Lifts,
    LiftsRun,
    OneByOne,
    OwnSuit,
    Starts,
    Takes,
)
from cardkit.runs import alternates, next_in_suit
from cardkit.solitaire import TURN, Dealt, Kind, Move, Round, Solitaire, Stock
from cardkit.table import Spot, Table

SUITS = (Suit.HEARTS, Suit.SPADES, Suit.DIAMONDS, Suit.CLUBS)
HOME = Kind(
    "home",
    4,
    home=True,
    rules=(Takes(1), OwnSuit(SUITS), Builds(next_in_suit), Starts(ACE), Lifts(1)),
)
KLONDIKE = Solitaire(
    kinds=(
        Kind("stock", rules=(Closed(), Lifts(0))),
        Kind("waste", rules=(Closed(), Lifts(1))),
        HOME,
        Kind(
            "column",
            7,
            turns_up=True,
            rules=(Builds(alternates), Starts(KING), LiftsRun(alternates)),
        ),
    ),
    dealt=Dealt("column", up=(1,) * 7, down=range(7)),
    stock=Stock(draw=3),
)
FREECELL = Solitaire(
    kinds=(
        Kind("cell", 4, rules=(Holds(1), Lifts(1))),
        HOME,
        Kind("column", 8, rules=(Builds(alternates), OneByOne(), LiftsRun(alternates))),
    ),
    dealt=Dealt("column", up=(7,) * 4 + (6,) * 4, across=True),
)
STOCK, WASTE = Spot("stock"), Spot("waste")
RANKS = {letter: rank for rank, letter in LETTERS.items()}
BY_LETTER = {suit.value[0].upper(): suit for suit in Suit}


def pile(names: str = "", down: int = 0) -> Pile:
    """Return the cards ``names`` (``QH``, ``10S``), bottom up, the first ``down`` face down."""
    cards = [Card(RANKS.get(n[:-1]) or int(n[:-1]), BY_LETTER[n[-1]]) for n in names.split()]
    return Pile(tuple(cards), down)


def column(number: int) -> Spot:
    """Return a column's spot."""
    return Spot("column", number)


def home(number: int) -> Spot:
    """Return a home's spot (0: the hearts')."""
    return Spot("home", number)


def begun(game: Solitaire, piles: dict[Spot, Pile]) -> Round:
    """Return a round of ``game`` with only ``piles`` on the table."""
    empty = {Spot(kind.name, n): Pile() for kind in game.kinds for n in range(kind.count)}
    return Round(game, Table({**empty, **piles}))


class DealTests(unittest.TestCase):
    def test_klondikes_columns_each_have_one_more_face_down(self) -> None:
        table = KLONDIKE.deal(1)
        columns = [table[spot] for spot in table.spots("column")]
        self.assertEqual([(len(p), p.down) for p in columns], [(n + 1, n) for n in range(7)])
        self.assertEqual((len(table[STOCK]), table[STOCK].down), (24, 24))
        self.assertEqual(columns[1].cards, tuple(shuffled(1)[1:3]), "a whole pile at a time")

    def test_freecells_are_dealt_across(self) -> None:
        table = FREECELL.deal(1)
        self.assertEqual(table[column(2)].cards, tuple(shuffled(1)[2::8]))
        self.assertEqual(len(table.empty("cell")), 4)

    def test_every_card_is_on_the_table_once(self) -> None:
        for game in (KLONDIKE, FREECELL):
            cards = [card for pile in game.deal(5).piles.values() for card in pile.cards]
            self.assertEqual((len(cards), set(cards)), (52, set(deck())))

    def test_a_deal_that_does_not_fit_the_pack_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "wanted"):
            KLONDIKE.lay(deck()[:20])
        with self.assertRaisesRegex(ValueError, "no stock"):
            FREECELL.lay(deck(packs=2))

    def test_two_packs_cards_are_all_different(self) -> None:
        game = Solitaire((Kind("stock"), Kind("column", 2)), Dealt("column", (3, 3)), Stock(), 2)
        cards = [card for pile in game.deal(1).piles.values() for card in pile.cards]
        self.assertEqual((len(cards), len(set(cards))), (104, 104))
        self.assertEqual(shuffled(1), shuffled(1, packs=1), "one pack's shuffle is as it was")


class MoveTests(unittest.TestCase):
    def test_a_run_moves_and_what_it_uncovers_turns_up(self) -> None:
        game = begun(KLONDIKE, {column(0): pile("2C 9H 8S", 1), column(1): pile("10C")})
        self.assertTrue(game.do(Move(column(0), 2, column(1))))
        self.assertEqual(game.now[column(1)], pile("10C 9H 8S"))
        self.assertEqual(game.now[column(0)], pile("2C"), "face up")
        self.assertTrue(game.undo())
        self.assertEqual(game.now[column(0)], pile("2C 9H 8S", 1))

    def test_what_columns_refuse(self) -> None:
        piles = {column(0): pile("9H 8H"), column(1): pile("9C 7D"), column(2): pile("9D")}
        game = begun(KLONDIKE, piles)
        self.assertFalse(Move(column(0), 1, column(0)).ready(game), "where it is")
        self.assertFalse(Move(column(0), 1, column(2)).ready(game), "red on red")
        self.assertFalse(Move(column(0), 2, column(1)).ready(game), "not a run")
        self.assertFalse(Move(column(0), 0, column(1)).ready(game), "no cards")
        self.assertFalse(Move(column(0), 1, column(3)).ready(game), "only a king starts one")
        self.assertFalse(Move(column(0), 1, column(9)).ready(game), "no such pile")
        self.assertFalse(Move(column(9), 1, column(0)).ready(game), "no such pile")
        self.assertEqual(game.made, 0)

    def test_a_home_takes_its_suit_from_the_ace_and_gives_it_back(self) -> None:
        piles = {column(0): pile("2H AH"), column(1): pile("AS"), column(2): pile("3S")}
        game = begun(KLONDIKE, piles)
        self.assertFalse(Move(column(1), 1, home(0)).ready(game), "the hearts' home")
        self.assertTrue(game.do(Move(column(0), 1, home(0))))
        self.assertTrue(game.do(Move(column(0), 1, home(0))))
        self.assertEqual(game.solitaire.home(game.now), 2)
        self.assertTrue(game.do(Move(home(0), 1, column(2))))

    def test_the_stock_turns_and_goes_round(self) -> None:
        game = begun(KLONDIKE, {STOCK: pile("AS 2S 3S 4S", 4)})
        self.assertTrue(game.do(TURN))
        self.assertEqual(game.now[WASTE], pile("4S 3S 2S"))
        self.assertFalse(Move(WASTE, 2, column(0)).ready(game), "one at a time")
        self.assertFalse(Move(STOCK, 1, WASTE).ready(game), "it's turned, not moved")
        game.do(TURN)
        self.assertEqual(game.now[WASTE], pile("4S 3S 2S AS"))
        game.do(TURN)
        self.assertEqual((game.now[STOCK], game.now[WASTE]), (pile("AS 2S 3S 4S", 4), Pile()))

    def test_with_nothing_to_turn_the_stock_does_not(self) -> None:
        for game in (begun(KLONDIKE, {}), begun(FREECELL, {})):
            self.assertFalse(game.do(TURN))
            TURN.land(game)
            self.assertFalse(game.moved)

    def test_freecell_moves_as_many_as_there_is_room_for(self) -> None:
        run = pile("5H 4S 3H 2S")
        cells = {Spot("cell", n): pile("KC") for n in range(3)}
        full = {column(n): pile("KD") for n in range(2, 8)}
        piles = {**cells, **full, column(0): run, column(1): pile("6S")}
        self.assertFalse(Move(column(0), 4, column(1)).ready(begun(FREECELL, piles)))
        piles[column(7)] = Pile()
        game = begun(FREECELL, piles)
        self.assertTrue(Move(column(0), 4, column(1)).ready(game), "an empty column doubles it")
        self.assertFalse(
            Move(column(0), 4, column(7)).ready(game), "but not the one it's going to"
        )
        self.assertFalse(Move(column(0), 1, Spot("cell", 0)).ready(game), "it's full")
        self.assertFalse(Move(column(0), 2, Spot("cell", 3)).ready(game), "room for one")

    def test_every_move_there_is_but_no_pointless_ones(self) -> None:
        piles = {
            Spot("cell", 0): pile("AH"),
            column(0): pile("KS"),
            column(1): pile("QH"),
            home(1): pile("AS"),
        }
        found = begun(FREECELL, piles)
        moves = set(found.solitaire.moves(found.now))
        self.assertIn(Move(Spot("cell", 0), 1, home(0)), moves)
        self.assertIn(Move(column(1), 1, column(0)), moves)
        self.assertNotIn(Move(column(0), 1, column(2)), moves, "a whole column to an empty one")
        self.assertNotIn(Move(Spot("cell", 0), 1, Spot("cell", 1)), moves, "cell to cell")
        self.assertFalse([move for move in moves if move.source.kind == "home"])
        self.assertTrue(all(move.ready(found) for move in moves))

    def test_a_pile_with_no_rules_takes_and_lifts_anything_face_up(self) -> None:
        loose = Solitaire((Kind("heap", 2, turns_up=True),), Dealt("heap", (3, 49), (1, 0)))
        game = begun(loose, {Spot("heap", 0): pile("2C 9H 4H", 1), Spot("heap", 1): pile("AS")})
        self.assertFalse(game.do(Move(Spot("heap", 0), 3, Spot("heap", 1))), "one's face down")
        self.assertTrue(game.do(Move(Spot("heap", 0), 2, Spot("heap", 1))))


class WonTests(unittest.TestCase):
    def test_it_is_won_with_every_card_home(self) -> None:
        suit = {
            n: Pile(tuple(Card(rank, s) for rank in range(1, 14))) for n, s in enumerate(SUITS)
        }
        done = {home(n): cards for n, cards in suit.items()}
        self.assertTrue(KLONDIKE.won(begun(KLONDIKE, done).now))
        last = {**done, home(0): suit[0].without(1), column(0): pile("KH")}
        game = begun(KLONDIKE, last)
        self.assertFalse(KLONDIKE.won(game.now))
        game.do(Move(column(0), 1, home(0)))
        self.assertTrue(KLONDIKE.won(game.now))

    def test_a_round_is_turns(self) -> None:
        game = Round(KLONDIKE, KLONDIKE.deal(3))
        self.assertIsInstance(game, Turns)
        for _ in range(4):
            game.do(TURN)
        self.assertTrue(game.restart())
        self.assertEqual(game.now, KLONDIKE.deal(3))
        self.assertEqual(hash(game.now), hash(KLONDIKE.deal(3)))


if __name__ == "__main__":
    unittest.main()
