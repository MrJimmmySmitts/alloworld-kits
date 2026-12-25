"""Tests for packs that aren't all fifty-two cards, jokers, and hands dealt from them."""

from __future__ import annotations

import unittest

from cardkit.cards import ACE, JOKER, KING, Card, Suit, deck, joker
from cardkit.dealing import Shares, mixed, shuffled
from cardkit.packs import Pack, down_to
from cardkit.runs import alternates, next_in_suit

FIVE_HUNDRED = Pack(reds=down_to(4), blacks=down_to(5), jokers=1)
HANDS = Shares(4, rounds=(3, 4, 3), aside=(1, 1, 1))


def names(cards: tuple[Card, ...]) -> str:
    """Return ``cards`` in short, such as ``9s Jh Joker``."""
    return " ".join(card.letter + (card.suit.value[0] if card.suit else "") for card in cards)


class JokerTests(unittest.TestCase):
    def test_it_has_no_suit_and_no_colour_and_isnt_a_court_card(self) -> None:
        self.assertIsNone(joker().suit)
        self.assertEqual((joker().letter, joker().red, joker().court), ("Joker", False, False))
        self.assertNotEqual(joker(), joker(1), "two in a pack are told apart")

    def test_no_run_takes_it_and_it_takes_none(self) -> None:
        for goes in (alternates, next_in_suit):
            for card in (*deck(), joker(1)):
                self.assertFalse(goes(card, joker()), card)
                self.assertFalse(goes(joker(), card), card)
        self.assertFalse(next_in_suit(None, joker()))


class PackTests(unittest.TestCase):
    def test_five_hundreds_has_forty_three_cards(self) -> None:
        cards = FIVE_HUNDRED.cards
        self.assertEqual((len(FIVE_HUNDRED), len(set(cards))), (43, 43))
        reds, blacks = {4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 1}, {5, 6, 7, 8, 9, 10, 11, 12, 13, 1}
        for suit in Suit:
            self.assertEqual({card.rank for card in cards if card.suit is suit},
                             reds if suit.red else blacks)  # fmt: skip
        self.assertEqual([card for card in cards if card.rank == JOKER], [joker()])

    def test_a_whole_pack_is_the_deck_and_its_jokers_come_last(self) -> None:
        self.assertEqual(list(Pack().cards), deck())
        self.assertEqual(Pack(jokers=2).cards[-2:], (joker(0), joker(1)))
        self.assertEqual(len(Pack(down_to(7), down_to(7), jokers=1)), 33, "three-handed 500's")

    def test_down_to_the_ace_or_the_two_is_a_whole_suit(self) -> None:
        for lowest in (0, 1, 2):
            self.assertEqual(sorted(down_to(lowest)), list(range(ACE, KING + 1)))
        self.assertEqual(down_to(KING), (ACE, KING))

    def test_a_pack_there_couldnt_be_is_refused(self) -> None:
        for reds in ((0, 1), (14,), (JOKER,), (3, 3)):
            with self.assertRaises(ValueError):
                Pack(reds=reds)
            with self.assertRaises(ValueError):
                Pack(blacks=reds)
        with self.assertRaises(ValueError):
            Pack(jokers=-1)


class DealTests(unittest.TestCase):
    def test_every_deal_of_500_is_ten_each_and_a_kitty_of_three(self) -> None:
        self.assertEqual(HANDS.needs, len(FIVE_HUNDRED))
        for number in range(300):
            hands, kitty, left = HANDS.deal(mixed(FIVE_HUNDRED.cards, number))
            self.assertEqual(([len(hand) for hand in hands], len(kitty), left), ([10] * 4, 3, ()))
            every = [card for hand in (*hands, kitty) for card in hand]
            self.assertEqual((len(every), set(every)), (43, set(FIVE_HUNDRED.cards)))

    def test_a_number_is_always_the_same_deal(self) -> None:
        """Pinned by value, so a deal can be played again on any device or version."""
        hands, kitty, _ = HANDS.deal(mixed(FIVE_HUNDRED.cards, 1))
        self.assertEqual((names(hands[0]), names(kitty)), PINNED)

    def test_they_go_round_so_many_at_a_time(self) -> None:
        cards = deck()[:12]
        hands, aside, left = Shares(2, rounds=(2, 1), aside=(1,)).deal(cards)
        self.assertEqual(hands[0], (cards[0], cards[1], cards[5]))
        self.assertEqual(hands[1], (cards[2], cards[3], cards[6]))
        self.assertEqual((aside, left), ((cards[4],), tuple(cards[7:])))

    def test_every_card_goes_everywhere_about_as_often(self) -> None:
        kitties = [HANDS.deal(mixed(FIVE_HUNDRED.cards, number)).aside for number in range(4300)]
        for card in FIVE_HUNDRED.cards:
            self.assertTrue(220 <= sum(card in kitty for kitty in kitties) <= 380, card)

    def test_shuffling_any_cards_keeps_them_all_and_leaves_the_old_order(self) -> None:
        cards = [Card(3, Suit.CLUBS), joker(), Card(9, Suit.HEARTS)]
        kept = list(cards)
        self.assertEqual(set(mixed(cards, 5)), set(kept))
        self.assertEqual(cards, kept)
        self.assertEqual(mixed(deck(2), 9), shuffled(9, 2))
        self.assertEqual(mixed([], 1), [])

    def test_a_deal_that_cant_be_made_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "takes 43"):
            HANDS.deal(FIVE_HUNDRED.cards[:42])
        for wrong in ((0, (1,), ()), (2, (-1,), ()), (2, (1,), (-1,)), (2, (1,), (1, 1))):
            with self.assertRaises(ValueError):
                Shares(*wrong)


PINNED = ("Kc 5c Qc 7d 8h 6s 7h 5h 6d 9h", "8d 5s 9c")

if __name__ == "__main__":
    unittest.main()
