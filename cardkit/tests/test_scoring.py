"""Tests for scoring: bids made and missed, misères, and winning or losing the match."""

from __future__ import annotations

import random
import unittest
from dataclasses import replace

from likely import likely

from arcadekit.seats import SeatedTurns, Seats
from cardkit.bidding import PASS, Auction, Call
from cardkit.bids import Bid, Contract
from cardkit.cards import ACE, Card, Suit
from cardkit.five_hundred import LADDER, MISERE, OPEN, PAIRS, SCORING, auction
from cardkit.scoring import Match, Scoring
from cardkit.stages import Stage
from cardkit.table import Spot, Table
from cardkit.tricks import Trick, Tricks
from cardkit.trumps import Trumps

VALUES = {
    "Spades": (40, 140, 240, 340, 440),
    "Clubs": (60, 160, 260, 360, 460),
    "Diamonds": (80, 180, 280, 380, 480),
    "Hearts": (100, 200, 300, 400, 500),
    "No Trumps": (120, 220, 320, 420, 520),
}


def played(bid: Bid | str, bidder: int, winners: str, seats: Seats = PAIRS) -> Tricks:
    """Return a hand that's over, ``bid`` for by ``bidder``: ``winners`` won each trick."""
    bid = LADDER[bid] if isinstance(bid, str) else bid
    out = frozenset(seats.mates(bidder) if bid.alone else ())
    tricks = tuple(
        Trick(tuple((seat, Card(ACE if seat == int(winner) else 5 + seat, Suit.SPADES))
                    for seat in seats.round(int(winner), out)))
        for winner in winners
    )  # fmt: skip
    contract = Contract(bidder, bid)
    return Tricks(Table({}), seats, Trumps(), bidder, out, tricks, contract)


def points(bid: str, bidder: int, winners: str) -> tuple[int, ...]:
    """Return what each side scores for it."""
    return SCORING.result(played(bid, bidder, winners)).points


def after(*hands: Tricks) -> Match:
    """Return a match once ``hands`` are played."""
    match = Match(PAIRS, SCORING)
    for hand in hands:
        match = match.after(hand)
    return match


class HandTests(unittest.TestCase):
    def test_what_every_bid_is_worth(self) -> None:
        for suit, values in VALUES.items():
            for tricks, value in zip(range(6, 11), values, strict=True):
                self.assertEqual(LADDER[f"{tricks} {suit}"].value, value)
        self.assertEqual((MISERE.value, OPEN.value), (250, 500))

    def test_a_bid_made_scores_its_value_and_no_more_for_extra_tricks(self) -> None:
        self.assertEqual(points("7 Hearts", 0, "0202020111"), (200, 30))
        self.assertEqual(points("7 Hearts", 0, "0202020201"), (200, 10))

    def test_a_bid_missed_loses_as_much(self) -> None:
        self.assertEqual(points("7 Hearts", 1, "1313130202"), (40, -200))
        self.assertEqual(points("10 No Trumps", 2, "2222222223"), (-520, 10))

    def test_every_trick_is_a_hundred_more(self) -> None:
        self.assertEqual(points("6 Spades", 0, "0202020202"), (140, 0))
        self.assertEqual(points("9 Hearts", 3, "3131313131"), (0, 500))
        self.assertEqual(points("6 Spades", 0, "0202020201"), (40, 10), "nine isn't all")

    def test_a_bid_of_ten_has_no_more_for_making_it(self) -> None:
        self.assertEqual(points("10 Clubs", 0, "0202020202"), (460, 0))
        self.assertEqual(points("10 No Trumps", 1, "1313131313"), (0, 520))

    def test_the_other_side_has_only_its_tens_for_every_trick(self) -> None:
        self.assertEqual(points("6 Spades", 0, "1313131313"), (-40, 100))

    def test_misere_is_all_or_nothing_and_no_tens(self) -> None:
        self.assertEqual(points("Misère", 0, "1311131113"), (250, 0))
        self.assertEqual(points("Misère", 0, "130"), (-250, 0))
        self.assertEqual(points("Open Misère", 1, "2020202020"), (0, 500))
        self.assertEqual(points("Open Misère", 1, "1"), (0, -500))

    def test_it_says_how_it_went(self) -> None:
        result = SCORING.result(played("7 Hearts", 1, "1313130202"))
        self.assertEqual((result.made, result.won, result.contract.seat), (False, (4, 6), 1))

    def test_each_for_themselves_score_their_own_tens(self) -> None:
        hand = played("6 Spades", 1, "1111110022", Seats(3))
        self.assertEqual(SCORING.result(hand).points, (20, 40, 20))

    def test_a_hand_that_isnt_over_or_wasnt_bid_for_isnt_scored(self) -> None:
        table = auction(1).table
        contract = Contract(0, LADDER["6 Spades"])
        with self.assertRaises(ValueError):
            SCORING.result(Tricks(table, PAIRS, Trumps(), 0, contract=contract))
        with self.assertRaises(ValueError):
            SCORING.result(Tricks(Table({}), PAIRS, Trumps(), 0))


class SettledTests(unittest.TestCase):
    def test_misere_stops_as_soon_as_its_lost(self) -> None:
        for bid, stops in ((MISERE, True), (OPEN, True), (LADDER["6 No Trumps"], False)):
            for bidder, winners in ((0, "10"), (1, "21")):
                hand = replace(played(bid, bidder, winners), table=auction(1).table)
                self.assertEqual((hand.turn is None, hand.settled), (stops, stops), bid.name)
                self.assertEqual(hand.choices() == (), stops)

    def test_it_goes_on_while_the_others_win(self) -> None:
        for bidder, winners in ((0, "13"), (1, "20")):
            hand = replace(played(MISERE, bidder, winners), table=auction(1).table)
            self.assertEqual((hand.turn, hand.settled), (int(winners[-1]), False))


class MatchTests(unittest.TestCase):
    ten = played("10 Hearts", 0, "2222222220")
    tens = played("6 Spades", 0, "1313131313")  # 100 to the others

    def test_points_add_up_and_the_first_to_bid_moves_round(self) -> None:
        match = after(played("7 Hearts", 0, "0202020111"), played("6 Clubs", 1, "1313120202"))
        self.assertEqual((match.scores, match.winner), ((250, -30), None))
        self.assertEqual((match.first, len(match.results)), (2, 2))

    def test_a_side_wins_by_making_its_bid(self) -> None:
        match = after(played("8 Hearts", 0, "0202020211"), played("7 Hearts", 2, "2222222111"))
        self.assertEqual((match.scores, match.winner), ((500, 50), 0))

    def test_not_by_tens_however_many(self) -> None:
        match = after(played("9 No Trumps", 1, "1313131310"))
        self.assertEqual(match.scores, (10, 420))
        match = match.after(self.tens)
        self.assertEqual((match.scores, match.winner), ((-30, 520), None), "past it, but on tens")
        missed = match.after(played("6 Spades", 1, "1313100000"))
        self.assertEqual((missed.scores, missed.winner), ((20, 480), None))
        made = match.after(played("6 Spades", 1, "1313130000"))
        self.assertEqual((made.scores, made.winner), ((10, 560), 1))

    def test_a_missed_bid_never_wins_even_from_far_ahead(self) -> None:
        match = after(played("9 No Trumps", 1, "1313131310"), self.tens, self.tens)
        self.assertEqual(match.scores, (-70, 620))
        match = match.after(played("6 Spades", 1, "1313100000"))
        self.assertEqual((match.scores[1], match.winner), (580, None))

    def test_a_side_that_falls_as_far_has_lost(self) -> None:
        match = after(played("Open Misère", 1, "1"))
        self.assertEqual((match.scores, match.winner), ((0, -500), 0))
        self.assertIsNone(after(played("10 Diamonds", 1, "0000000000")).winner, "-480 isn't")

    def test_of_several_others_the_highest_wins(self) -> None:
        match = Match(Seats(3), SCORING).after(played("10 No Trumps", 0, "1111222222", Seats(3)))
        self.assertEqual((match.scores, match.winner), ((-520, 40, 60), 2))

    def test_a_hand_nobody_bids_for_is_dealt_again_to_the_same_first_bidder(self) -> None:
        game = SeatedTurns[Stage](auction(1, first=3))
        for seat in (3, 0, 1, 2):
            game.by(seat, PASS)
        match = Match(PAIRS, SCORING, starter=3).after(game.now)
        self.assertEqual((match.first, match.dealt, match.scores), (3, 1, (0, 0)))
        match = match.after(self.tens)
        self.assertEqual((match.first, match.dealt), (0, 2), "it moves on once it's played")

    def test_nothing_counts_before_its_over_or_after_its_won(self) -> None:
        game = SeatedTurns[Stage](auction(1))
        with self.assertRaises(ValueError):
            Match(PAIRS).after(game.now)
        game.by(0, Call(LADDER["10 No Trumps"]))
        with self.assertRaises(ValueError):
            Match(PAIRS).after(game.now)
        self.assertEqual(after(self.ten).winner, 0)
        with self.assertRaises(ValueError):
            after(self.ten, self.tens)

    def test_a_match_can_be_to_another_score(self) -> None:
        match = Match(PAIRS, Scoring(target=200)).after(played("7 Hearts", 0, "0202020111"))
        self.assertEqual(match.winner, 0)


class WholeMatchTests(unittest.TestCase):
    def test_matches_at_random_all_end_with_the_scores_a_scorer_makes_them(self) -> None:
        """Each checked by a scorer of its own, from the tricks as they lie."""
        rolls = random.Random(3)
        ways: set[str] = set()
        for number in range(25):
            match, tally = Match(PAIRS, SCORING, number % 4), [0, 0]
            while match.winner is None:
                self.assertLess(match.dealt, 400, "it does end")
                hand = self._played(rolls, number * 1000 + match.dealt, match.first)
                match = match.after(hand)
                if isinstance(hand, Tricks):
                    self._tallied(hand, tally)
                self.assertEqual(match.scores, tuple(tally))
            last = match.results[-1]
            bidders = last.contract.seat % 2
            self.assertEqual(match.winner, bidders if last.made else 1 - bidders)
            self.assertTrue(tally[bidders] >= 500 if last.made else tally[bidders] <= -500)
            ways.add("won" if last.made else "lost")
        self.assertEqual(ways, {"won", "lost"})

    def _played(self, rolls: random.Random, number: int, first: int) -> Stage:
        """Return deal ``number``, bid for and played at random."""
        game = SeatedTurns[Stage](auction(number, first))
        while (seat := game.now.turn) is not None:
            stage, choice = game.now, rolls.choice(game.now.choices())
            if isinstance(stage, Auction):
                choice = PASS if rolls.random() < 0.6 else rolls.choice(likely(stage))
            game.by(seat, choice)
        return game.now

    def _tallied(self, hand: Tricks, tally: list[int]) -> None:
        """Add what ``hand`` scores to ``tally``, reckoned from the cards each side has won."""
        assert hand.contract is not None
        bid, bidders = hand.contract.bid, hand.contract.seat % 2
        size = 3 if bid.alone else 4
        won = [len(hand.table[Spot("won", side)]) // size for side in (0, 1)]
        lying = [seat for seat, _card in hand.tricks[-1].plays]
        self.assertEqual(len(lying), size)
        last = hand.tricks[-1].winner(hand.trumps)
        won[(last or 0) % 2] += 1
        if bid.alone:
            tally[bidders] += -bid.value if won[bidders] else bid.value
            return
        tally[1 - bidders] += 10 * won[1 - bidders]
        self.assertEqual(sum(won), 10)
        bonus = 100 if won[bidders] == 10 and bid.tricks < 10 else 0
        tally[bidders] += bid.value + bonus if won[bidders] >= bid.tricks else -bid.value


if __name__ == "__main__":
    unittest.main()
