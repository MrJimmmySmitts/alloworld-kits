"""Tests for tricks: following suit, trumps, both bowers and the joker, by hand and at random."""

from __future__ import annotations

import random
import unittest
from itertools import pairwise

from arcadekit.seats import SeatedTurns, Seats
from cardkit.cards import LETTERS, Card, Suit, joker
from cardkit.dealing import Shares, mixed
from cardkit.packs import Pack, down_to
from cardkit.piles import Pile
from cardkit.seeing import Secrets, Seen
from cardkit.table import Spot, Table
from cardkit.tricks import Play, Trick, Tricks
from cardkit.trumps import Trumps

S, H, C, D = Suit.SPADES, Suit.HEARTS, Suit.CLUBS, Suit.DIAMONDS
BY_LETTER = {"S": S, "H": H, "C": C, "D": D}
RANKS = {letter: rank for rank, letter in LETTERS.items()}
PAIRS = Seats(4, sides=2)
PACK = Pack(reds=down_to(4), blacks=down_to(5), jokers=1)
HANDS = Shares(4, rounds=(3, 4, 3), aside=(1, 1, 1))
HEARTS, NONE = Trumps(H, bowers=True), Trumps(bowers=True)


def card_of(name: str) -> Card:
    """Return the card called ``name``."""
    if name == "*":
        return joker()
    return Card(RANKS.get(name[:-1]) or int(name[:-1]), BY_LETTER[name[-1]])


def cards(names: str) -> tuple[Card, ...]:
    """Return the cards ``names`` says, such as ``"10S JH *"`` (``*``: the joker)."""
    return tuple(card_of(name) for name in names.split())


def name(card: Card) -> str:
    """Return ``card``'s short name."""
    return "*" if card.suit is None else card.letter + card.suit.value[0].upper()


def winner(trumps: Trumps, names: str, named: Suit | None = None) -> str:
    """Return which of the cards ``names`` says, played in that order, wins."""
    played = cards(names)
    seat = Trick(tuple(enumerate(played)), named).winner(trumps)
    return "" if seat is None else name(played[seat])


def may_play(trumps: Trumps, hand: str, led: str, named: Suit | None = None) -> str:
    """Return which cards of ``hand`` may be played once ``led`` has been."""
    trick = Trick(((0, cards(led)[0]),), named)
    return " ".join(name(play.card) for play in trick.choices(cards(hand), trumps))


def hand_of(hands: tuple[str, ...], trumps: Trumps, leader: int = 0, out: int = -1) -> Tricks:
    """Return a hand about to be played, each seat holding what ``hands`` says."""
    table = Table({Spot("hand", seat): Pile(cards(held)) for seat, held in enumerate(hands)})
    return Tricks(table, PAIRS, trumps, leader, frozenset({out} - {-1}))


class WinningTests(unittest.TestCase):
    def test_the_highest_of_the_suit_led_wins_with_the_ace_high(self) -> None:
        self.assertEqual(winner(HEARTS, "10S KS AS QS"), "AS")
        self.assertEqual(winner(HEARTS, "5S AC AD KC"), "5S", "nobody followed")
        self.assertEqual(winner(HEARTS, "9C 10C JC QC"), "QC", "a jack's under a queen")

    def test_any_trump_beats_any_other_suit(self) -> None:
        self.assertEqual(winner(HEARTS, "AS 4H KS QS"), "4H")
        self.assertEqual(winner(HEARTS, "AS 4H 5H QS"), "5H")

    def test_the_trumps_from_the_top(self) -> None:
        order = ["*", "JH", "JD", "AH", "KH", "QH", "10H", "9H", "8H", "7H", "6H", "5H", "4H"]
        for higher, lower in pairwise(order):
            self.assertEqual(winner(HEARTS, f"{lower} {higher}"), higher)
            self.assertEqual(winner(HEARTS, f"{higher} {lower}"), higher)
            self.assertEqual(winner(HEARTS, f"AS {higher} {lower}"), higher)

    def test_the_bowers_of_every_suit(self) -> None:
        for trump, left, others in ((S, "JC", "JH JD"), (C, "JS", "JH JD"),
                                    (H, "JD", "JS JC"), (D, "JH", "JS JC")):  # fmt: skip
            trumps, ace = Trumps(trump, bowers=True), f"A{trump.value[0].upper()}"
            self.assertEqual(winner(trumps, f"{ace} {left}"), left)
            self.assertIs(trumps.suit_of(cards(left)[0]), trump)
            for other in others.split():
                self.assertEqual(winner(trumps, f"4{ace[1]} {other}"), f"4{ace[1]}")

    def test_with_no_trumps_a_jack_is_a_jack_and_only_the_joker_beats_the_suit_led(self) -> None:
        self.assertEqual(winner(NONE, "JD QD AH KD"), "KD")
        self.assertEqual(winner(NONE, "5D AH AS AC"), "5D")
        self.assertEqual(winner(NONE, "AD KD * QD"), "*")
        self.assertEqual(winner(NONE, "* AS KS QS", named=S), "*")

    def test_without_bowers_the_jacks_are_where_they_were(self) -> None:
        plain = Trumps(H)
        self.assertEqual(winner(plain, "JH QH JD AD"), "QH")
        self.assertIs(plain.suit_of(cards("JD")[0]), D)

    def test_an_empty_trick_has_no_winner(self) -> None:
        self.assertEqual((winner(HEARTS, ""), Trick().led(HEARTS)), ("", None))


class FollowingTests(unittest.TestCase):
    def test_a_suit_must_be_followed_and_with_none_anything_goes(self) -> None:
        self.assertEqual(may_play(HEARTS, "5S AS 4H *", "KS"), "5S AS")
        self.assertEqual(may_play(HEARTS, "5C 4H * AD", "KS"), "5C 4H * AD")

    def test_the_left_bower_follows_trumps_and_not_its_own_suit(self) -> None:
        self.assertEqual(may_play(HEARTS, "JD 5S AD", "4H"), "JD")
        self.assertEqual(may_play(HEARTS, "JD 5S AD", "KD"), "AD")
        self.assertEqual(may_play(HEARTS, "JD 5S", "KD"), "JD 5S", "it's no diamond")

    def test_the_left_bower_led_asks_for_trumps(self) -> None:
        self.assertEqual(may_play(HEARTS, "4H AD KD", "JD"), "4H")

    def test_the_joker_is_a_trump_when_there_are_any(self) -> None:
        self.assertEqual(may_play(HEARTS, "* AS KS", "4H"), "*", "their only trump")
        self.assertEqual(may_play(HEARTS, "4H AS JD", "*"), "4H JD")

    def test_with_no_trumps_the_joker_waits_until_they_cant_follow(self) -> None:
        self.assertEqual(may_play(NONE, "* 5S AH", "KS"), "5S")
        self.assertEqual(may_play(NONE, "* 5C AH", "KS"), "* 5C AH", "nor do they have to")

    def test_a_suit_named_for_the_joker_must_be_followed(self) -> None:
        self.assertEqual(may_play(NONE, "5S AH 9H", "*", named=H), "AH 9H")
        self.assertEqual(may_play(NONE, "5S AH 9H", "*", named=D), "5S AH 9H")

    def test_only_the_joker_led_with_no_trumps_names_a_suit(self) -> None:
        held = cards("* 5S")
        self.assertEqual(
            Trick().choices(held, NONE),
            (*(Play(joker(), suit) for suit in Suit), Play(cards("5S")[0])),
        )
        self.assertEqual(Trick().choices(held, HEARTS), (Play(held[0]), Play(held[1])))
        following = Trick(((3, cards("9D")[0]),))
        self.assertEqual(following.choices(held, NONE), (Play(held[0]), Play(held[1])))


class PlayingTests(unittest.TestCase):
    def test_a_hand_worked_out_card_by_card(self) -> None:
        """Hearts are trumps, and seat 0 leads."""
        hands = ("AS JD 4D", "5S KD 5C", "KS 4H AH", "6S * QD")
        hand = SeatedTurns(hand_of(hands, HEARTS))
        for seat, card, wins in (
            (0, "AS", 0), (1, "5S", 0), (2, "KS", 0), (3, "6S", 0),
            (0, "JD", 0), (1, "KD", 0), (2, "AH", 0), (3, "*", 3),
            (3, "QD", 3), (0, "4D", 3), (1, "5C", 3), (2, "4H", 2),
        ):  # fmt: skip
            self.assertEqual(hand.now.turn, seat)
            self.assertTrue(hand.by(seat, Play(cards(card)[0])), card)
            self.assertEqual(hand.now.tricks[-1].winner(HEARTS), wins, card)
        self.assertEqual((hand.now.turn, hand.now.choices()), (None, ()))
        self.assertEqual((hand.now.won(0), hand.now.won(1)), (2, 1))

    def test_what_isnt_allowed_changes_nothing(self) -> None:
        hand = SeatedTurns(hand_of(("AS 4D", "5S KD", "KS 4H", "6S *"), NONE))
        self.assertFalse(hand.by(1, Play(cards("5S")[0])), "it isn't their turn")
        self.assertFalse(hand.by(0, Play(cards("5S")[0])), "it isn't their card")
        self.assertFalse(hand.by(0, Play(cards("AS")[0], named=H)), "it isn't a joker")
        hand.by(0, Play(cards("AS")[0]))
        self.assertFalse(hand.by(1, Play(cards("KD")[0])), "they have a spade")
        self.assertEqual((hand.made, hand.now.turn), (1, 1))
        with self.assertRaises(ValueError):
            hand.now.after(Play(cards("KD")[0]))

    def test_a_joker_led_with_no_trumps_must_name_a_suit(self) -> None:
        hand = SeatedTurns(hand_of(("* 4D", "5S KD", "KS 4H", "6S 9D"), NONE))
        self.assertFalse(hand.by(0, Play(joker())))
        self.assertTrue(hand.by(0, Play(joker(), D)))
        self.assertEqual([play.card for play in hand.now.choices()], list(cards("KD")))
        for seat, card in ((1, "KD"), (2, "KS"), (3, "9D")):
            self.assertTrue(hand.by(seat, Play(cards(card)[0])))
        self.assertEqual((hand.now.turn, hand.now.won(0)), (0, 1))

    def test_a_trick_stays_to_be_seen_until_the_next_is_led(self) -> None:
        hand = SeatedTurns(hand_of(("AS 4D", "5S KD", "KS 4H", "6S 9D"), NONE))
        for seat, card in enumerate(cards("AS 5S KS 6S")):
            hand.by(seat, Play(card))
        self.assertEqual(hand.now.table[Spot("trick", 2)].cards, cards("KS"))
        self.assertFalse(hand.now.table[Spot("won", 0)])
        hand.by(0, Play(cards("4D")[0]))
        self.assertEqual(hand.now.table[Spot("trick", 0)].cards, cards("4D"))
        self.assertFalse(hand.now.table[Spot("trick", 2)])
        self.assertEqual(hand.now.table[Spot("won", 0)].cards, cards("AS 5S KS 6S"))

    def test_the_suit_named_is_followed_by_everyone(self) -> None:
        hand = SeatedTurns(hand_of(("* 4D", "5S KS", "KS 9D", "6S 10D"), NONE))
        hand.by(0, Play(joker(), D))
        hand.by(1, Play(cards("5S")[0]))
        for seat, card in ((2, "9D"), (3, "10D")):
            self.assertEqual(hand.now.choices(), (Play(cards(card)[0]),))
            hand.by(seat, hand.now.choices()[0])

    def test_a_trick_counts_once_its_done_and_goes_to_whoever_won_it(self) -> None:
        hand = SeatedTurns(hand_of(("5S 4D", "AS KD", "KS 4H", "6S 9D"), NONE))
        for seat, card in enumerate(cards("5S AS KS 6S")):
            self.assertEqual((hand.now.won(0), hand.now.won(1)), (0, 0))
            hand.by(seat, Play(card))
        self.assertEqual((hand.now.won(0), hand.now.won(1)), (0, 1))
        hand.by(1, Play(cards("KD")[0]))
        self.assertEqual(hand.now.table[Spot("won", 1)].cards, cards("5S AS KS 6S"))
        self.assertFalse(hand.now.table[Spot("won", 0)])

    def test_one_sitting_out_is_passed_over_and_keeps_their_cards(self) -> None:
        hand = SeatedTurns(hand_of(("AS", "5S", "KS", "6S"), NONE, leader=3, out=1))
        order = []
        while (seat := hand.now.turn) is not None:
            order.append(seat)
            hand.by(seat, hand.now.choices()[0])
        self.assertEqual((order, hand.now.won(0)), ([3, 0, 2], 1))
        self.assertEqual(hand.now.hand(1), cards("5S"))

    def test_nobody_sitting_out_can_lead(self) -> None:
        for leader, out in ((1, 1), (4, -1), (-1, -1)):
            with self.assertRaises(ValueError):
                hand_of(("AS",) * 4, NONE, leader=leader, out=out)

    def test_playing_back_a_card_puts_it_in_the_hand_again(self) -> None:
        start = hand_of(("AS", "5S", "KS", "6S"), NONE)
        hand = SeatedTurns(start)
        hand.by(0, hand.now.choices()[0])
        self.assertTrue(hand.undo())
        self.assertEqual(hand.now, start)


def referee(trump: str, played: list[str], named: str) -> int:
    """Return which card ``played`` wins, reckoned apart from the engine: from lists of names."""
    pairs = {"H": "D", "D": "H", "S": "C", "C": "S"}
    ranks = ["A", "K", "Q", "J", *map(str, range(10, 3, -1))]
    best = ["*"]
    if trump:
        best += [f"J{trump}", f"J{pairs[trump]}", *(rank + trump for rank in ranks if rank != "J")]
    lead = named or played[0][-1]
    best += [rank + lead for rank in ranks if rank + lead not in best]
    return min((best.index(each), at) for at, each in enumerate(played) if each in best)[1]


class WholeHandTests(unittest.TestCase):
    secrets = Secrets({"hand": Seen.OWNER, "kitty": Seen.NOBODY, "trick": Seen.EVERYONE,
                       "won": Seen.EVERYONE})  # fmt: skip

    def test_hands_played_at_random_keep_every_rule(self) -> None:
        """Each checked by a referee of its own: who won, who led, and whether they followed."""
        rolls = random.Random(7)
        for number in range(300):
            trump = (None, *Suit)[number % 5]
            out = frozenset({2}) if number % 7 == 0 else frozenset[int]()
            table = HANDS.deal(mixed(PACK.cards, number)).laid()
            hand = SeatedTurns(Tricks(table, PAIRS, Trumps(trump, bowers=True), 0, out))
            while (seat := hand.now.turn) is not None:
                view = self.secrets.view(hand.now.table, seat)
                seen = hand.now.trick.choices(view.seen(Spot("hand", seat)), hand.now.trumps)
                self.assertEqual(seen, hand.now.choices(), "what they can see is all they need")
                self.assertTrue(hand.by(seat, rolls.choice(seen)))
            self._check(hand.now, "" if trump is None else trump.value[0].upper())

    def _check(self, hand: Tricks, trump: str) -> None:
        """Check a hand that's been played right through."""
        self.assertEqual(len(hand.tricks), 10)
        leader, wins = 0, [0, 0]
        for trick in hand.tricks:
            seats = [seat for seat, _card in trick.plays]
            self.assertEqual(seats, list(PAIRS.round(leader, hand.out)))
            named = trick.named.value[0].upper() if trick.named else ""
            leader = seats[referee(trump, [name(card) for _seat, card in trick.plays], named)]
            wins[leader % 2] += 1
        self.assertEqual([hand.won(0), hand.won(1)], wins)
        self.assertEqual(sum(wins), 10)
        left = [card for pile in hand.table.piles.values() for card in pile.cards]
        self.assertEqual((len(left), set(left)), (43, set(PACK.cards)), "every card's somewhere")


if __name__ == "__main__":
    unittest.main()
