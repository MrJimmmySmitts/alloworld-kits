"""Tests for bidding: what beats what, who's still in it, both misères, and the kitty."""

from __future__ import annotations

import random
import unittest
from typing import cast

from likely import likely

from arcadekit.seats import SeatedTurns, Seats
from cardkit.bidding import KITTY, PASS, Auction, Call, Exchange, PutDown
from cardkit.bids import Bid, Contract, Ladder, row
from cardkit.cards import Suit, joker
from cardkit.five_hundred import LADDER, MISERE, OPEN, ORDER, PACK, SECRETS, auction
from cardkit.packs import Pack
from cardkit.piles import Pile
from cardkit.stages import Stage
from cardkit.table import Spot, Table
from cardkit.tricks import Tricks
from cardkit.trumps import Trumps

NAMES = """6 Spades, 6 Clubs, 6 Diamonds, 6 Hearts, 6 No Trumps, 7 Spades, 7 Clubs, 7 Diamonds,
7 Hearts, 7 No Trumps, Misère, 8 Spades, 8 Clubs, 8 Diamonds, 8 Hearts, 8 No Trumps, 9 Spades,
9 Clubs, 9 Diamonds, 9 Hearts, 9 No Trumps, 10 Spades, 10 Clubs, 10 Diamonds, Open Misère,
10 Hearts, 10 No Trumps"""


def hand(seat: int) -> Spot:
    """Return where ``seat``'s hand is."""
    return Spot("hand", seat)


def bidding(calls: str, first: int = 0) -> SeatedTurns[Stage]:
    """Return a hand once ``calls`` are made, such as ``"6 Spades, -, 7 Hearts"`` (-: a pass)."""
    game = SeatedTurns[Stage](auction(1, first))
    for name in filter(None, calls.split(", ")):
        call = PASS if name == "-" else Call(LADDER[name])
        if game.now.turn is None or not game.by(game.now.turn, call):
            raise AssertionError(f"{name} can't be called")
    return game


def offered(calls: str) -> list[str]:
    """Return the names of the bids that may be made after ``calls``."""
    stage = bidding(calls).now
    assert isinstance(stage, Auction)
    return [call.bid.name for call in stage.choices() if call.bid is not None]


def playing(stage: Stage) -> Tricks:
    """Return ``stage``, which is the tricks."""
    assert isinstance(stage, Tricks)
    return stage


class LadderTests(unittest.TestCase):
    def test_every_bid_of_500_in_order(self) -> None:
        self.assertEqual([bid.name for bid in LADDER.bids],
                         [" ".join(name.split()) for name in NAMES.split(",")])  # fmt: skip

    def test_a_bid_must_beat_the_last(self) -> None:
        self.assertEqual(offered("6 Hearts")[:2], ["6 No Trumps", "7 Spades"])
        self.assertEqual(offered("10 Diamonds"), ["Open Misère", "10 Hearts", "10 No Trumps"])
        self.assertEqual(offered("6 Spades, 9 Clubs, -")[0], "9 Diamonds")

    def test_neither_misere_may_be_bid_until_the_bidding_reaches_seven(self) -> None:
        for calls in ("", "-, -", "6 Spades", "6 Spades, 6 No Trumps, -"):
            self.assertFalse({"Misère", "Open Misère"} & set(offered(calls)), calls)
        for calls in ("7 Spades", "6 Clubs, -, 7 No Trumps"):
            self.assertLessEqual({"Misère", "Open Misère"}, set(offered(calls)), calls)

    def test_any_eight_beats_misere_which_waits_no_longer(self) -> None:
        self.assertEqual(offered("7 Hearts, Misère")[0], "8 Spades")
        self.assertIn("Open Misère", offered("7 Hearts, Misère"))
        self.assertNotIn("Misère", offered("8 Spades"))
        self.assertIn("Open Misère", offered("8 Spades"), "it's gone past seven")

    def test_only_ten_hearts_and_ten_no_trumps_beat_open_misere(self) -> None:
        self.assertEqual(offered("7 Spades, Open Misère"), ["10 Hearts", "10 No Trumps"])

    def test_a_ladder_with_a_rung_twice_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            Ladder((*row(6, ORDER), *row(6, ORDER[:1])))


class AuctionTests(unittest.TestCase):
    def test_it_goes_round_from_the_first_and_past_those_who_have_passed(self) -> None:
        game = bidding("", first=2)
        order = []
        for name in ("6 Spades", "", "6 Hearts", "", "7 Clubs", "8 Clubs"):
            order.append(game.now.turn)
            game.by(game.now.turn or 0, Call(LADDER[name]) if name else PASS)
        self.assertEqual(order, [2, 3, 0, 1, 2, 0])
        self.assertEqual(cast(Auction, game.now).passed, {1, 3})

    def test_one_who_has_passed_is_out_of_it(self) -> None:
        game = bidding("-, 6 Spades")
        self.assertFalse(game.by(0, Call(LADDER["7 Spades"])))
        game.by(2, PASS)
        self.assertEqual(game.now.turn, 3)
        game.by(3, Call(LADDER["6 Clubs"]))
        self.assertEqual(game.now.turn, 1, "past the first, who passed")

    def test_what_isnt_a_bid_now_is_refused(self) -> None:
        game = bidding("6 Hearts")
        for bid in (LADDER["6 Hearts"], LADDER["6 Spades"], MISERE, OPEN, Bid("11 Hearts", 11)):
            self.assertFalse(game.by(1, Call(bid)), bid.name)
        self.assertFalse(game.by(2, PASS), "it isn't their turn")
        self.assertEqual(game.made, 1)

    def test_the_last_one_in_has_won_it(self) -> None:
        game = bidding("6 Spades, 6 Hearts, -, -, -")
        stage = game.now
        assert isinstance(stage, Exchange)
        self.assertEqual((stage.turn, stage.contract), (1, Contract(1, LADDER["6 Hearts"])))

    def test_after_three_passes_the_last_may_still_bid_or_not(self) -> None:
        game = bidding("-, -, -")
        self.assertEqual(game.now.turn, 3)
        game.by(3, Call(LADDER["6 Spades"]))
        self.assertIsInstance(game.now, Exchange)
        game.undo()
        game.by(3, PASS)
        stage = game.now
        assert isinstance(stage, Auction)
        self.assertEqual((stage.passed_in, stage.turn, stage.choices()), (True, None, ()))
        self.assertIsNone(stage.highest)

    def test_nobody_can_beat_the_top_bid_so_it_ends_at_once(self) -> None:
        stage = bidding("6 Spades, 10 No Trumps").now
        assert isinstance(stage, Exchange)
        self.assertEqual(stage.turn, 1)


class KittyTests(unittest.TestCase):
    def test_the_winner_takes_it_and_puts_any_three_down(self) -> None:
        dealt = auction(1).table
        game = bidding("-, 7 Hearts, -, -")
        held = dealt[hand(1)].cards + dealt[KITTY].cards
        self.assertEqual(game.now.table[hand(1)].cards, held)
        self.assertFalse(game.now.table[KITTY])
        self.assertEqual(len(game.now.choices()), 286, "every three of thirteen")
        down = (held[12], held[0], held[5])
        self.assertTrue(game.by(1, PutDown(down)), "in whatever order they're named")
        now = playing(game.now)
        self.assertEqual(set(now.table[Spot("down", 1)].cards), set(down))
        self.assertEqual(now.hand(1), tuple(card for card in held if card not in down))
        self.assertEqual((now.turn, now.leader), (1, 1))
        self.assertEqual(now.trumps, Trumps(Suit.HEARTS, bowers=True))
        self.assertEqual(now.out, frozenset())

    def test_no_other_cards_may_be_put_down(self) -> None:
        game = bidding("-, 7 Hearts, -, -")
        held = game.now.table[hand(1)].cards
        other = game.now.table[hand(2)].cards[0]
        for cards in (held[:2], held[:4], (*held[:2], other), (held[0], held[0], held[1])):
            self.assertFalse(game.by(1, PutDown(cards)))
        with self.assertRaises(ValueError):
            game.now.after(PutDown(held[:2]))

    def test_only_the_winner_sees_the_kitty_and_what_they_put_down(self) -> None:
        game = bidding("-, 7 Hearts, -, -")
        kitty = set(auction(1).table[KITTY].cards)
        for seat in (0, 2, 3):
            self.assertLessEqual(kitty, set(SECRETS.view(game.now.table, seat).unseen))
        game.by(1, game.now.choices()[0])
        down = Spot("down", 1)
        self.assertEqual(len(SECRETS.view(game.now.table, 1).seen(down)), 3)
        self.assertEqual(SECRETS.view(game.now.table, 3)[down], (None,) * 3)

    def test_with_no_kitty_the_tricks_begin_at_once(self) -> None:
        cards = Pack().cards
        table = Table({hand(seat): Pile((cards[seat],)) for seat in range(2)})
        game = SeatedTurns[Stage](Auction(table, Seats(2), Ladder(row(1, ORDER)), 0))
        game.by(0, Call(row(1, ORDER)[2]))
        game.by(1, PASS)
        self.assertEqual((playing(game.now).turn, playing(game.now).trumps.bowers), (0, False))


class MisereTests(unittest.TestCase):
    def played(self, calls: str) -> SeatedTurns[Stage]:
        """Return the hand bid for by ``calls``, the first three cards put down."""
        game = bidding(calls)
        game.by(game.now.turn or 0, game.now.choices()[0])
        return game

    def duck(self, game: SeatedTurns[Stage]) -> None:
        """Play seat 1's lowest card, or anyone else's highest."""
        now = playing(game.now)
        low_first = sorted(now.choices(), key=lambda play: now.trumps.rank(play.card))
        game.by(now.turn or 0, low_first[0 if now.turn == 1 else -1])

    def test_the_bidders_partner_sits_it_out_and_there_are_no_trumps(self) -> None:
        for name in ("Misère", "Open Misère"):
            now = playing(self.played(f"7 Spades, {name}, -, -, -").now)
            self.assertEqual((now.leader, now.out, now.trumps.suit), (1, {3}, None))

    def test_an_open_hand_is_seen_by_all_once_the_first_trick_is_done(self) -> None:
        for name, opens in (("Misère", False), ("Open Misère", True)):
            game = self.played(f"7 Spades, {name}, -, -, -")
            for _ in range(3):
                self.assertFalse(game.now.laid_open)
                self.duck(game)
            self.assertEqual(game.now.laid_open, {hand(1)} if opens else frozenset())
            view = SECRETS.view(game.now.table, 0, game.now.laid_open)
            self.assertEqual(len(view.seen(hand(1))), 9 if opens else 0)
            self.duck(game)
            self.assertEqual(bool(game.now.laid_open), opens, "and it stays so")

    def test_nothing_is_laid_open_before_the_tricks(self) -> None:
        self.assertFalse(bidding("7 Spades, Open Misère").now.laid_open)


class WholeHandTests(unittest.TestCase):
    def test_hands_bid_and_played_at_random_all_end_properly(self) -> None:
        rolls = random.Random(11)
        ended = {"passed in": 0, "played": 0, "alone": 0}
        for number in range(400):
            game = SeatedTurns[Stage](auction(number, number % 4))
            names: list[str] = []
            while (seat := game.now.turn) is not None:
                stage, choice = game.now, rolls.choice(game.now.choices())
                if isinstance(stage, Auction):
                    choice = PASS if rolls.random() < 0.4 else rolls.choice(likely(stage))
                if isinstance(choice, Call) and choice.bid is not None:
                    names.append(choice.bid.name)
                self.assertTrue(game.by(seat, choice))
                cards = [card for pile in game.now.table.piles.values() for card in pile.cards]
                self.assertEqual((len(cards), set(cards)), (43, set(PACK.cards)))
            order = [LADDER.bids.index(LADDER[name]) for name in names]
            self.assertEqual(order, sorted(set(order)), "each beat the last")
            if isinstance(game.now, Auction):
                self.assertFalse(names)
                ended["passed in"] += 1
                continue
            now = playing(game.now)
            assert now.contract is not None
            self.assertEqual(now.contract.bid.name, names[-1])
            self.assertEqual(len(now.tricks), now.won(0) + now.won(1))
            self.assertTrue(len(now.tricks) == 10 or now.settled)
            ended["alone" if now.out else "played"] += 1
        self.assertGreater(min(ended.values()), 5, ended)


class PutDownTests(unittest.TestCase):
    def test_the_same_cards_are_the_same_choice(self) -> None:
        cards = (joker(), *Pack().cards[:2])
        self.assertEqual(PutDown(cards), PutDown(cards[::-1]))
        self.assertEqual(PutDown(cards).cards[-1], joker())


if __name__ == "__main__":
    unittest.main()
