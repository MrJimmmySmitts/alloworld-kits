"""Tests for what a player knows of a hand, and how they imagine the rest."""

from __future__ import annotations

import random
import unittest
from typing import cast

from likely import likely

from arcadekit.seats import SeatedTurns
from cardkit.bidding import PASS, Auction, Call, Exchange, led
from cardkit.bids import Contract
from cardkit.cards import Card, Suit, joker
from cardkit.five_hundred import LADDER, PACK, PAIRS, SECRETS, auction
from cardkit.piles import Pile
from cardkit.sight import Sight
from cardkit.stages import Stage
from cardkit.table import Spot, Table
from cardkit.tricks import Play, Tricks
from cardkit.trumps import Trumps


def stages(number: int) -> list[Stage]:
    """Return every stage of deal ``number``, bid for and played at random."""
    game, rolls, found = SeatedTurns[Stage](auction(number)), random.Random(number), []
    while (seat := game.now.turn) is not None:
        found.append(game.now)
        stage, choice = game.now, rolls.choice(game.now.choices())
        if isinstance(stage, Auction):
            choice = PASS if rolls.random() < 0.5 else rolls.choice(likely(stage))
        game.by(seat, choice)
    return found


def swapped(stage: Stage, seat: int, rolls: random.Random) -> Stage:
    """Return ``stage`` with the cards ``seat`` can't see swapped about."""
    view = SECRETS.view(stage.table, seat, stage.laid_open)
    cards = list(view.unseen)
    rolls.shuffle(cards)
    piles = {
        spot: Pile(tuple(cards.pop() if card is None else card for card in seen))
        for spot, seen in view.piles
    }
    return stage.on(Table(piles))


class SightTests(unittest.TestCase):
    def test_what_they_may_do_can_be_told_from_what_they_see(self) -> None:
        for number in range(12):
            for stage in stages(number):
                for seat in range(4):
                    sight = Sight.of(stage, seat, SECRETS)
                    may = stage.choices() if seat == stage.turn else ()
                    self.assertEqual(sight.choices(), may)

    def test_it_is_the_same_however_the_cards_they_cant_see_lie(self) -> None:
        rolls = random.Random(1)
        for number in range(12):
            for stage in stages(number):
                for seat in range(4):
                    other = Sight.of(swapped(stage, seat, rolls), seat, SECRETS)
                    self.assertEqual(other, Sight.of(stage, seat, SECRETS))

    def test_a_hand_laid_open_is_seen(self) -> None:
        contract = Contract(1, LADDER["Open Misère"])
        game = SeatedTurns[Stage](led(auction(2).table, PAIRS, contract))
        for left in (0, 0, 0, 9):
            self.assertEqual(
                len(Sight.of(game.now, 0, SECRETS).stage.table[Spot("hand", 1)]), left
            )
            stage = cast(Tricks, game.now)
            low = sorted(stage.choices(), key=lambda play: stage.trumps.rank(play.card))
            game.by(stage.turn or 0, low[0 if stage.turn == 1 else -1])

    def test_there_are_no_cards_in_it_but_those_they_see(self) -> None:
        for stage in stages(3):
            sight = Sight.of(stage, 0, SECRETS)
            held = {card for pile in sight.stage.table.piles.values() for card in pile.cards}
            self.assertFalse(held & set(sight.view.unseen))
            self.assertEqual(len(held) + len(sight.view.unseen), 43)


class ImaginedTests(unittest.TestCase):
    def test_everything_they_see_is_as_it_is_and_every_card_is_somewhere(self) -> None:
        rolls = random.Random(2)
        for number in range(12):
            for stage in stages(number):
                sight = Sight.of(stage, stage.turn or 0, SECRETS)
                world = sight.imagined(rolls)
                self.assertIs(type(world), type(stage))
                self.assertEqual(Sight.of(world, sight.seat, SECRETS), sight)
                cards = [card for pile in world.table.piles.values() for card in pile.cards]
                self.assertEqual((len(cards), set(cards)), (43, set(PACK.cards)))

    def test_nobody_is_given_a_suit_they_have_shown_they_lack(self) -> None:
        rolls, shown = random.Random(3), 0
        for number in range(20):
            for stage in stages(number):
                if not isinstance(stage, Tricks) or stage.turn is None:
                    continue
                world = Sight.of(stage, stage.turn, SECRETS).imagined(rolls)
                assert isinstance(world, Tricks)
                for trick in stage.tricks:
                    led = trick.led(stage.trumps)
                    for seat, card in trick.plays[1:]:
                        if stage.trumps.suit_of(card) is not led and seat != stage.turn:
                            shown += 1
                            suits = [stage.trumps.suit_of(each) for each in world.hand(seat)]
                            self.assertNotIn(led, suits)
        self.assertGreater(shown, 500)

    def test_a_card_turns_up_everywhere_it_could_be(self) -> None:
        sight, rolls = Sight.of(auction(1), 0, SECRETS), random.Random(4)
        card = sight.view.unseen[0]
        found = [
            next(spot for spot, pile in sight.imagined(rolls).table.piles.items()
                 if card in pile.cards)
            for _ in range(660)
        ]  # fmt: skip
        for seat in (1, 2, 3):
            self.assertTrue(150 < found.count(Spot("hand", seat)) < 250)
        self.assertTrue(30 < found.count(Spot("kitty")) < 95)

    def test_a_deal_that_cant_be_told_still_comes_of_what_cant_be(self) -> None:
        """Nobody could be as everyone's shown; it deals the cards out all the same."""
        hearts = tuple(Card(rank, Suit.HEARTS) for rank in range(2, 6))
        table = Table({Spot("hand", seat): Pile((card,)) for seat, card in enumerate(hearts)})
        stage = Tricks(table, PAIRS, Trumps(), 0)
        shown = [(0, Card(9, Suit.HEARTS)), *((n, Card(n, Suit.CLUBS)) for n in (1, 2, 3))]
        stage = Tricks(table, PAIRS, Trumps(), 0, tricks=(type(stage.trick)(tuple(shown)),))
        world = Sight.of(stage, 0, SECRETS).imagined(random.Random(1))
        self.assertEqual({pile.cards[0] for pile in world.table.piles.values()}, set(hearts))


class StageTests(unittest.TestCase):
    def test_what_is_shown_is_only_ever_of_the_suit_led(self) -> None:
        hearts = Trumps(Suit.HEARTS, bowers=True)
        jack, club, ace = Card(11, Suit.DIAMONDS), Card(5, Suit.CLUBS), Card(1, Suit.DIAMONDS)
        table = Table({Spot("hand", seat): Pile((card,)) for seat, card in
                       enumerate((Card(4, Suit.HEARTS), club, club, club))})  # fmt: skip
        stage = Tricks(table, PAIRS, hearts, 0).after(Play(Card(4, Suit.HEARTS)))
        lacks = stage.after(Play(club)).ruled_out((jack, club, ace))
        self.assertEqual(lacks, {1: {jack}}, "the left bower's a trump")

    def test_leading_a_joker_shows_nothing_of_the_suit_it_names(self) -> None:
        club = Card(5, Suit.CLUBS)
        table = Table({Spot("hand", seat): Pile((card,)) for seat, card in
                       enumerate((joker(), club, club, club))})  # fmt: skip
        stage = Tricks(table, PAIRS, Trumps(), 0).after(Play(joker(), Suit.CLUBS))
        self.assertEqual(stage.ruled_out((club,)), {})
        self.assertEqual(stage.after(Play(club)).ruled_out((club,)), {})

    def test_bidding_shows_nothing_for_sure(self) -> None:
        stage = auction(1).after(Call(LADDER["6 Hearts"]))
        self.assertEqual(stage.ruled_out(PACK.cards), {})
        for _ in range(3):
            stage = stage.after(PASS)
        self.assertIsInstance(stage, Exchange)
        self.assertEqual(stage.ruled_out(PACK.cards), {})


if __name__ == "__main__":
    unittest.main()
