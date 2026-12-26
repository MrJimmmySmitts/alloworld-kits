"""Tests for cardkit: cards, deals by number, piles, runs and fans."""

from __future__ import annotations

import unittest

from cardkit.cards import KING, Card, Suit, deck
from cardkit.dealing import shuffled
from cardkit.fan import fan
from cardkit.piles import Pile
from cardkit.runs import alternates, next_in_suit, run_length

SPADE, HEART, CLUB, DIAMOND = Suit.SPADES, Suit.HEARTS, Suit.CLUBS, Suit.DIAMONDS


class CardTests(unittest.TestCase):
    def test_a_deck_is_fifty_two_different_cards_half_of_them_red(self) -> None:
        cards = deck()
        self.assertEqual((len(cards), len(set(cards))), (52, 52))
        self.assertEqual(sum(card.red for card in cards), 26)
        self.assertEqual(sum(card.court for card in cards), 12)

    def test_a_card_is_printed_with_its_letter_or_number(self) -> None:
        letters = [Card(rank, HEART).letter for rank in (1, 2, 10, 11, 12, 13)]
        self.assertEqual(letters, ["A", "2", "10", "J", "Q", "K"])


class DealingTests(unittest.TestCase):
    def test_a_number_is_always_the_same_deal(self) -> None:
        """Pinned by value: games ship lists of deals by number, so this may never change."""
        self.assertEqual(
            [f"{card.letter}{card.suit.value[0]}" for card in shuffled(1)[:8] if card.suit], PINNED
        )
        self.assertEqual(shuffled(7), shuffled(7))
        self.assertNotEqual(shuffled(7), shuffled(8))

    def test_a_shuffle_keeps_every_card(self) -> None:
        for number in range(20):
            self.assertEqual(set(shuffled(number)), set(deck()))


PINNED = ["9s", "9h", "2h", "4c", "3d", "8c", "7d", "2s"]


class PileTests(unittest.TestCase):
    pile = Pile((Card(9, CLUB), Card(4, HEART), Card(3, SPADE)), down=1)

    def test_what_it_shows(self) -> None:
        self.assertEqual(self.pile.top, Card(3, SPADE))
        self.assertEqual(self.pile.up, (Card(4, HEART), Card(3, SPADE)))
        self.assertEqual(self.pile.last(2), self.pile.up)
        self.assertEqual(self.pile.last(0), ())
        self.assertFalse(Pile())
        self.assertIsNone(Pile().top)

    def test_a_move_makes_new_piles_and_leaves_the_old(self) -> None:
        left = self.pile.without(2)
        self.assertEqual(left, Pile((Card(9, CLUB),), down=1))
        self.assertEqual(left.turned_up().down, 0)
        self.assertEqual(left.with_cards((Card(8, HEART),)).up, (Card(8, HEART),))
        self.assertEqual(len(self.pile), 3)
        self.assertEqual(Pile().turned_up(), Pile())
        self.assertEqual(self.pile.without(3), Pile())

    def test_more_face_down_than_there_are_is_refused(self) -> None:
        for down in (-1, 1):
            with self.assertRaises(ValueError):
                Pile((), down)


class RunTests(unittest.TestCase):
    def test_a_suit_builds_up_from_its_ace(self) -> None:
        self.assertTrue(next_in_suit(None, Card(1, CLUB)))
        self.assertFalse(next_in_suit(None, Card(KING, CLUB)))
        self.assertTrue(next_in_suit(Card(1, CLUB), Card(2, CLUB)))
        self.assertFalse(next_in_suit(Card(1, CLUB), Card(2, SPADE)))
        self.assertFalse(next_in_suit(Card(1, CLUB), Card(3, CLUB)))

    def test_a_column_builds_down_in_turns_of_red_and_black(self) -> None:
        self.assertTrue(alternates(Card(5, HEART), Card(4, CLUB)))
        self.assertFalse(alternates(Card(5, HEART), Card(4, DIAMOND)))
        self.assertFalse(alternates(Card(5, HEART), Card(6, CLUB)))

    def test_a_run_ends_where_a_card_does_not_go_on_the_last(self) -> None:
        cards = [Card(9, HEART), Card(6, HEART), Card(5, CLUB), Card(4, DIAMOND)]
        self.assertEqual(run_length(cards), 3)
        self.assertEqual(run_length(cards[:1]), 1)
        self.assertEqual(run_length([]), 0)
        self.assertEqual(run_length([Card(1, CLUB), Card(2, CLUB)], next_in_suit), 2)


class FanTests(unittest.TestCase):
    def test_cards_face_down_show_less(self) -> None:
        self.assertEqual(fan(2, 2, 100, down_step=1, up_step=3), [0, 1, 2, 5])
        self.assertEqual(fan(0, 0, 100, down_step=1, up_step=3), [])

    def test_a_long_column_is_squeezed_to_its_room(self) -> None:
        starts = fan(1, 4, 5, down_step=1, up_step=3)
        self.assertAlmostEqual(starts[-1], 5)
        self.assertEqual(starts, sorted(starts))


if __name__ == "__main__":
    unittest.main()
