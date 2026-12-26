"""Tests for the machine players: legal, repeatable, blind to what's hidden, and any good."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import unittest
from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from typing import cast

from test_sight import swapped
from test_tricks import cards, name

from arcadekit.seats import SeatedTurns
from cardkit.bidding import KITTY, PASS, Auction, Call, Exchange, PutDown, led
from cardkit.bids import Contract
from cardkit.cards import Suit
from cardkit.five_hundred import LADDER, PACK, PAIRS, SCORING, SECRETS, auction
from cardkit.machine import Machine
from cardkit.piles import Pile
from cardkit.putting import likely_sets
from cardkit.scoring import Match
from cardkit.sight import Sight
from cardkit.stages import Choice, Stage
from cardkit.table import Spot, Table
from cardkit.tricks import Play, Tricks

QUICK = Machine(SCORING, deals=6, leaning=2, sets=4)
STEADY = Machine(SCORING, deals=40)


def table(hands: dict[int, str], kitty: str = "") -> Table:
    """Return 500's table with some hands said, and the rest of the pack shared out."""
    said = {seat: cards(hand) for seat, hand in hands.items()}
    used = [card for hand in (*said.values(), cards(kitty)) for card in hand]
    left = [card for card in PACK.cards if card not in used]
    random.Random(9).shuffle(left)
    piles = {}
    for seat in range(4):
        piles[Spot("hand", seat)] = Pile(said.get(seat) or tuple(left.pop() for _ in range(10)))
    return Table({**piles, KITTY: Pile(cards(kitty) or tuple(left))})


def does(machine: Machine, stage: Stage, seat: int = 0) -> Choice:
    """Return what ``machine`` does in ``seat``."""
    return machine.choose(Sight.of(stage, seat, SECRETS), random.Random(1))


def called(hand: str, calls: str = "") -> str:
    """Return what's called with ``hand``, once ``calls`` have been made."""
    names = calls.split(", ") if calls else []
    seat = len(names)
    made = tuple((who, PASS if bid == "-" else Call(LADDER[bid])) for who, bid in enumerate(names))
    stage = Auction(table({seat: hand}), PAIRS, LADDER, 0, made)
    call = cast(Call, does(STEADY, stage, seat))
    return call.bid.name if call.bid else "-"


def playthrough(number: int) -> list[str]:
    """Return everything done in deal ``number``, played by machines."""
    game, rolls, done = SeatedTurns[Stage](auction(number)), random.Random(number), []
    while (seat := game.now.turn) is not None:
        choice = QUICK.choose(Sight.of(game.now, seat, SECRETS), rolls)
        if not game.by(seat, choice):
            raise AssertionError(f"{choice} isn't allowed")
        if isinstance(choice, PutDown):
            done.append(" ".join(map(name, choice.cards)))
        elif isinstance(choice, Play):
            done.append(name(choice.card) + (choice.named.value if choice.named else ""))
        else:
            bid = cast(Call, choice).bid
            done.append(bid.name if bid else "-")
    return done


class FairTests(unittest.TestCase):
    def test_what_it_does_never_depends_on_what_it_cant_see(self) -> None:
        """The cards it can't see are swapped about: it does the same, at every turn of a hand."""
        rolls = random.Random(8)
        for number in range(6):
            game = SeatedTurns[Stage](auction(number))
            while (seat := game.now.turn) is not None:
                choice = does(QUICK, game.now, seat)
                self.assertEqual(does(QUICK, swapped(game.now, seat, rolls), seat), choice)
                game.by(seat, choice)

    def test_a_hand_plays_out_the_same_every_time_it_is_run(self) -> None:
        """Even in another process, where Python orders its sets another way: replays need it."""
        code = "import test_machine as t; print([t.playthrough(n) for n in (3, 4)])"
        here = str(Path(__file__).parent)
        found = {
            subprocess.run(
                [sys.executable, "-c", code], cwd=here, capture_output=True, text=True, check=True,
                env={**os.environ, "PYTHONHASHSEED": seed, "PYTHONIOENCODING": "utf-8"},
                encoding="utf-8",
            ).stdout
            for seed in ("1", "2", "3")
        }  # fmt: skip
        self.assertEqual(found, {f"{[playthrough(n) for n in (3, 4)]}\n"})


class ThinkingTests(unittest.TestCase):
    def test_it_stops_after_each_deal_so_a_game_can_go_on(self) -> None:
        sight = Sight.of(auction(1), 0, SECRETS)
        thought, stops = QUICK.thinking(sight, random.Random(1)), 0
        while True:
            try:
                next(thought)
                stops += 1
            except StopIteration as done:
                self.assertEqual(done.value, QUICK.choose(sight, random.Random(1)))
                break
        self.assertEqual(stops, 6)

    def test_with_one_thing_to_do_it_does_it_without_a_thought(self) -> None:
        stage = led(table({0: "5S"}), PAIRS, Contract(0, LADDER["6 Spades"]))
        self.assertEqual(does(QUICK, stage), Play(cards("5S")[0]))

    def test_it_wont_act_out_of_turn(self) -> None:
        with self.assertRaises(ValueError):
            does(QUICK, auction(1), seat=2)


class SenseTests(unittest.TestCase):
    def test_it_bids_what_its_hand_is_worth(self) -> None:
        self.assertEqual(called("5S 6S 5C 7C 4D 6D 8D 4H 6H 9H")[-1:], "-", "nothing at all")
        strong = called("* JH JD AH KH QH 9H AS KS 5C")
        self.assertRegex(strong, "^(8|9|10) Hearts$")

    def test_it_doesnt_take_a_good_bid_off_its_partner_for_nothing(self) -> None:
        self.assertEqual(called("9S JS 5C QC 9D QD 8C 5H 9H 10S", "8 Hearts, -"), "-")

    def test_it_leaves_the_others_to_a_bid_they_wont_make(self) -> None:
        strong = "AS KS QS JS 9S 8S 10H 9H AC AD"
        self.assertEqual(called(strong, "7 Hearts, -"), "8 Spades", "it could make it")
        self.assertEqual(called(strong, "-, 7 Hearts"), "-", "but this is worth more")

    def test_it_puts_down_what_it_wont_miss(self) -> None:
        contract = Contract(0, LADDER["8 Hearts"])
        held = table({0: "* JH JD AH KH QH AS 5C 6D 4D 7D 5S 6S"})
        stage = Exchange(held, PAIRS, contract, 3)
        down = cast(PutDown, does(STEADY, stage)).cards
        self.assertFalse(set(down) & set(cards("* JH JD AH KH QH AS")))

    def test_it_thinks_about_what_to_put_down_and_doesnt_only_guess(self) -> None:
        """Of every set there is, it never likes one with a trump; nor always the first guess."""
        machine, bid, thought = Machine(SCORING, deals=8, sets=60), LADDER["7 Hearts"], 0
        for number in range(6):
            dealt = auction(number).table
            hand = dealt[Spot("hand", 0)].with_cards(dealt[KITTY].cards)
            held = dealt.put({Spot("hand", 0): hand, KITTY: Pile()})
            down = cast(PutDown, does(machine, Exchange(held, PAIRS, Contract(0, bid), 3)))
            self.assertNotIn(Suit.HEARTS, [bid.trumps.suit_of(card) for card in down.cards])
            guess = likely_sets(hand.cards, 3, bid, 1)[0]
            thought += down != PutDown(guess)
        self.assertGreater(thought, 2)

    def test_whoever_bid_a_suit_is_imagined_with_more_of_it(self) -> None:
        stage = auction(1).after(PASS).after(Call(LADDER["6 Hearts"])).after(PASS)
        sight, rolls = Sight.of(stage, 3, SECRETS), random.Random(1)

        def hearts(worlds: list[Stage]) -> int:
            hands = [world.table[Spot("hand", 1)].cards for world in worlds]
            return sum(card.suit is Suit.HEARTS for hand in hands for card in hand)

        plain = hearts([sight.imagined(rolls) for _ in range(200)])
        leaning = hearts([STEADY.imagined(sight, rolls) for _ in range(200)])
        self.assertGreater(leaning, plain * 1.2)

    def test_it_takes_the_last_trick_it_needs(self) -> None:
        hands = {0: "5C 4H", 1: "AS 9C", 2: "KS 8C", 3: "QS 7C"}
        stage = led(
            table(hands, "5D 6D 7D"),
            PAIRS,
            Contract(0, LADDER["6 Hearts"]),
        )
        stage = Tricks(stage.table, PAIRS, stage.trumps, 1, contract=stage.contract)
        for seat, card in ((1, "AS"), (2, "KS"), (3, "QS")):
            game = SeatedTurns[Stage](stage)
            self.assertTrue(game.by(seat, Play(cards(card)[0])))
            stage = cast(Tricks, game.now)
        self.assertEqual(does(QUICK, stage), Play(cards("4H")[0]))


class SkillTests(unittest.TestCase):
    def test_more_skill_is_fewer_mistakes_and_the_most_is_none(self) -> None:
        self.assertEqual(Machine.skilled(SCORING, 1), Machine(SCORING))
        ladder = [Machine.skilled(SCORING, skill) for skill in (0, 0.25, 0.5, 0.75, 1)]
        for low, high in pairwise(ladder):
            for part in ("wobble", "misjudging", "margin", "doubt"):
                self.assertGreater(getattr(low, part), getattr(high, part))
        for wrong in (-0.1, 1.1):
            with self.assertRaises(ValueError):
                Machine.skilled(SCORING, wrong)

    def test_one_who_misjudges_a_hand_bids_it_otherwise(self) -> None:
        sight = Sight.of(auction(1), 0, SECRETS)

        def bids(points: float) -> list[Choice]:
            machine = replace(QUICK, misjudging=points)
            return [machine.choose(sight, random.Random(n)) for n in range(8)]

        self.assertEqual(bids(0.0), bids(0.0))
        self.assertNotEqual(bids(0.0), bids(300.0), "the same deals imagined, judged worse")

    def test_the_same_deals_go_worse_for_the_less_skilled(self) -> None:
        low, high = (replace(Machine.skilled(SCORING, skill), deals=6, sets=4) for skill in (0, 1))
        self.assertLess(self.edge(low, high), -30)  # (``task skills`` measures each step)

    def test_a_new_player_still_plays_by_the_rules_and_the_same_each_time(self) -> None:
        new = replace(Machine.skilled(SCORING, 0), deals=2, sets=2)
        self.assertEqual(self.points(5, (new,) * 4), self.points(5, (new,) * 4))

    def points(self, number: int, machines: Sequence[Machine]) -> int:
        """Return how many more points the first side makes of a deal."""
        stage: Stage = auction(number, number % 4)
        rolls = random.Random(number)
        while (seat := stage.turn) is not None:
            choice = machines[seat].choose(Sight.of(stage, seat, SECRETS), rolls)
            self.assertIn(choice, stage.choices())
            stage = stage.after(choice)
        scores = Match(PAIRS, SCORING, number % 4).after(stage).scores
        return scores[0] - scores[1]

    def edge(self, ours: Machine, theirs: Machine) -> float:
        """Return the points a hand ``ours`` makes over ``theirs``, each with either's cards."""
        deals = range(10)
        found = [self.points(n, (ours, theirs) * 2) - self.points(n, (theirs, ours) * 2)
                 for n in deals]  # fmt: skip
        return sum(found) / 2 / len(deals)


class StrengthTests(unittest.TestCase):
    def test_a_pair_of_them_beats_a_pair_who_play_at_random(self) -> None:
        for number in range(6):
            mine, rolls = number % 2, random.Random(number)
            match = Match(PAIRS, SCORING, number % 4)
            while match.winner is None:
                game = SeatedTurns[Stage](auction(number * 100 + match.dealt, match.first))
                while (seat := game.now.turn) is not None:
                    sight = Sight.of(game.now, seat, SECRETS)
                    ours = seat % 2 == mine
                    choice = QUICK.choose(sight, rolls) if ours else rolls.choice(sight.choices())
                    self.assertTrue(game.by(seat, choice))
                match = match.after(game.now)
            self.assertEqual(match.winner, mine)


if __name__ == "__main__":
    unittest.main()
