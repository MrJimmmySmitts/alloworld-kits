"""Tests for playing hands out quickly: by the same rules as a real one, and with some sense."""

from __future__ import annotations

import random
import unittest
from collections.abc import Sequence
from typing import cast

from test_tricks import cards, name

from arcadekit.seats import SeatedTurns
from cardkit.bidding import PutDown, led
from cardkit.bids import Contract
from cardkit.cards import joker
from cardkit.five_hundred import LADDER, MISERE, PAIRS, auction
from cardkit.habits import SUITS, Habit, Lying
from cardkit.playout import Playout
from cardkit.putting import likely_sets, put_down
from cardkit.stages import Stage
from cardkit.tricks import Play, Tricks


class Noted:
    """A habit that notes each card it plays, and what had been led."""

    def __init__(self, habit: Habit) -> None:
        """Play as ``habit`` does."""
        self.habit, self.size, self.power = habit, habit.size, habit.power
        self.notes: list[tuple[int, int, int]] = []

    def choose(self, hand: Sequence[int], seat: int, trick: Lying) -> int:
        """Return the card, noted."""
        card = self.habit.choose(hand, seat, trick)
        self.notes.append((seat, card, trick.led))
        return card


def hand_for(bid: str, number: int, bidder: int = 0) -> Tricks:
    """Return deal ``number`` about to be played for ``bid``."""
    contract = Contract(bidder, LADDER[bid])
    return led(auction(number).table, PAIRS, contract)


def habit_plays(bid: str, hand: str, trick: str = "", seat: int = 1) -> str:
    """Return what ``seat`` plays by habit, seat 0 having bid and led ``trick``."""
    playout = Playout(Contract(0, LADDER[bid]), PAIRS)
    lying = Lying()
    for who, card in enumerate(cards(trick), seat - len(trick.split())):
        code = playout.code(card)
        lying.led = code // 32 if not lying.down else lying.led
        if (power := playout.habit.power(code, lying.led)) > lying.best:
            lying.best, lying.winner = power, who % 4
        lying.down += 1
    held = {playout.code(card): name(card) for card in cards(hand)}
    return held[playout.habit.choose(list(held), seat, lying)]


class RulesTests(unittest.TestCase):
    def test_it_plays_by_the_rules_and_the_tricks_come_out_the_same(self) -> None:
        """Every card it plays, played again on a real table, is allowed and wins the same."""
        bids = ("7 Hearts", "7 No Trumps", "8 Clubs", "Misère", "6 Spades", "Open Misère")
        for number in range(120):
            stage = hand_for(bids[number % len(bids)], number, number % 4)
            assert stage.contract is not None
            game, rolls = SeatedTurns[Stage](stage), random.Random(number)
            for _ in range(rolls.randrange(20)):
                if game.now.turn is not None:
                    game.by(game.now.turn, rolls.choice(game.now.choices()))
            now = cast(Tricks, game.now)
            if now.turn is None:
                continue
            playout = Playout(stage.contract, PAIRS, stage.out)
            noted = Noted(playout.habit)
            playout.habit = cast(Habit, noted)
            won = playout.won(playout.from_stage(now))
            for place, (seat, code, _led) in enumerate(noted.notes):
                now = cast(Tricks, game.now)
                may = [each for each in cast(tuple[Play, ...], now.choices())
                       if playout.code(each.card) == code]  # fmt: skip
                if len(may) > 1:  # (a joker led: what it named is what's followed next)
                    suit = SUITS[noted.notes[place + 1][2]]
                    may = [each for each in may if each.named is suit]
                self.assertTrue(may and game.by(seat, may[0]))
            now = cast(Tricks, game.now)
            self.assertIsNone(now.turn)
            self.assertEqual(won, (now.won(0), now.won(1)))

    def test_a_suit_named_for_a_joker_led_is_the_one_followed(self) -> None:
        stage = hand_for("7 No Trumps", 2)
        for suit in SUITS:
            playout = Playout(Contract(0, LADDER["7 No Trumps"]), PAIRS)
            hands = {seat: stage.hand(seat) for seat in range(4)}
            noted = Noted(playout.habit)
            playout.habit = cast(Habit, noted)
            playout.won(playout.start({**hands, 0: cards("* 5C 6C")}), Play(joker(), suit))
            self.assertEqual(noted.notes[0][2], SUITS.index(suit))

    def test_what_is_played_first_can_be_said(self) -> None:
        stage = hand_for("7 No Trumps", 5)
        assert stage.contract is not None
        playout = Playout(stage.contract, PAIRS)
        position = playout.from_stage(stage)
        self.assertEqual(playout.start({seat: stage.hand(seat) for seat in range(4)}), position)
        for play in cast(tuple[Play, ...], stage.choices()):
            self.assertEqual(sum(playout.won(position, play)), 10)
        self.assertEqual(position, playout.from_stage(stage), "it's left as it was")


class HabitTests(unittest.TestCase):
    def test_they_win_as_cheaply_as_they_can(self) -> None:
        self.assertEqual(habit_plays("7 Hearts", "9S KS AS", "10S 5S QS", seat=3), "KS")
        self.assertEqual(
            habit_plays("7 Hearts", "4H JH AC", "10S"), "4H", "a trump, but the least"
        )
        self.assertEqual(habit_plays("7 Hearts", "9S KS AS", "10S"), "AS", "others are to come")

    def test_they_leave_their_partners_trick_alone(self) -> None:
        self.assertEqual(habit_plays("7 Hearts", "5S AS", "KS 6S", seat=2), "5S")
        self.assertEqual(habit_plays("7 Hearts", "5S AS", "8S KS 6S", seat=3), "5S")

    def test_they_dont_waste_a_trump_on_it(self) -> None:
        self.assertEqual(habit_plays("7 Hearts", "10C 4H", "AS 5S", seat=2), "10C")

    def test_with_nothing_that_wins_they_throw_the_least(self) -> None:
        self.assertEqual(habit_plays("7 Hearts", "10C 5D 4H", "AH KH QH", seat=3), "4H")
        self.assertEqual(habit_plays("7 Hearts", "10C 5D KC", "AS 5S 6S", seat=0), "5D")

    def test_the_bidder_draws_trumps_and_the_rest_lead_what_wins(self) -> None:
        self.assertEqual(habit_plays("7 Hearts", "JH 9H 8H AS", seat=0), "JH")
        self.assertEqual(habit_plays("7 Hearts", "JH 9H 8H 5C AS"), "AS")
        self.assertEqual(habit_plays("7 Hearts", "9H 8S 6C"), "6C")

    def test_ducking_the_bidder_gets_rid_of_what_is_safe(self) -> None:
        self.assertEqual(habit_plays("Misère", "5S 9S KS", "10S 6S", seat=0), "9S")
        self.assertEqual(habit_plays("Misère", "9S KS", "7S 6S", seat=0), "9S")
        self.assertEqual(habit_plays("Misère", "* AC 5D", "7S", seat=0), "AC", "not the joker")

    def test_the_others_go_under_the_bidder(self) -> None:
        self.assertEqual(habit_plays("Misère", "5S 9S KS", "8S"), "5S")
        self.assertEqual(habit_plays("Misère", "5S 9S KS", "8S 10S 7S", seat=3), "KS")
        self.assertEqual(habit_plays("Misère", "* 5S 9C"), "5S")


class PuttingTests(unittest.TestCase):
    hand = cards("* JH JD AH KH AS KS 9C 8C 5D 6D 7D QS")

    def test_for_tricks_trumps_and_aces_stay(self) -> None:
        left = put_down(self.hand, 3, LADDER["7 Hearts"])
        self.assertEqual(set(self.hand) - set(left), set(cards("5D 6D 7D")))

    def test_an_ace_is_kept_over_a_king_with_company(self) -> None:
        self.assertEqual(put_down(cards("KS QS AC"), 2, LADDER["7 Hearts"]), list(cards("AC")))

    def test_the_least_trump_is_kept_over_anothers_queen(self) -> None:
        held = cards("4H 5H 6H QS QC QD 10S 10C 10D 9S 9C 9D KS")
        for count in (3, 9):
            self.assertLessEqual(
                set(cards("4H 5H 6H")), set(put_down(held, count, LADDER["7 Hearts"]))
            )

    def test_the_sets_thought_of_try_to_be_rid_of_a_suit(self) -> None:
        sets = likely_sets(self.hand, 3, LADDER["7 Hearts"], 8)
        self.assertEqual((len(sets), len(set(map(PutDown, sets)))), (8, 8))
        self.assertEqual(set(sets[0]), set(cards("5D 6D 7D")))
        two = likely_sets(
            cards("* JH JD AH AS KS QS 9C 8C 4D 5D 6D 10D"), 2, LADDER["7 Hearts"], 1
        )
        self.assertEqual(set(two[0]), set(cards("9C 8C")), "clubs, though diamonds are lower")

    def test_to_win_none_the_highest_go_and_the_joker_first(self) -> None:
        left = put_down(self.hand, 3, MISERE)
        gone = set(self.hand) - set(left)
        self.assertIn(cards("*")[0], gone)
        self.assertLessEqual({card.rank for card in gone} - {20}, {1, 13})

    def test_no_kitty_no_cards_down(self) -> None:
        self.assertEqual(put_down(self.hand, 0, MISERE), list(self.hand))


if __name__ == "__main__":
    unittest.main()
