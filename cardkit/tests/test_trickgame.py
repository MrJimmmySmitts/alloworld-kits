"""Tests for a match against machines: played through what's on the screen, as a player does."""

from __future__ import annotations

import random
import unittest
from dataclasses import replace
from typing import Any, cast
from unittest import mock

from test_tabletop import Canvas

from arcadekit.core import Control, replay
from arcadekit.vector import Vec
from cardkit.bidding import PASS, Auction, Call, Exchange, PutDown, led
from cardkit.bids import Contract
from cardkit.cards import Card, Suit, joker
from cardkit.five_hundred import LADDER, PAIRS, SECRETS, auction
from cardkit.laid import Light
from cardkit.machine import Machine
from cardkit.ring import RING_UPRIGHT, RING_WIDE, Ring
from cardkit.scoring import Scoring
from cardkit.sight import Sight
from cardkit.stages import Choice, Stage
from cardkit.trickgame import HOLD, PACE, TrickGame, TrickRules
from cardkit.trickpieces import Name, told_player
from cardkit.tricks import Play, Tricks
from hudkit.pieces import Page
from sketchkit.sketch import Sketch

SHORT = Scoring(target=200)
RULES = TrickRules(auction, PAIRS, SECRETS, LADDER, SHORT)
QUICK = Machine(SHORT, deals=2, leaning=1, sets=2)


def begun(seed: int = 0, ring: Ring = RING_WIDE, rules: TrickRules = RULES) -> TrickGame:
    """Return a match that's been started."""
    game = TrickGame(seed, rules, ring=ring, machine=QUICK)
    game.point(1, 1)
    return game


def middle(game: TrickGame, *keys: str) -> Vec:
    """Return the middle of a button, by its key and those of the pages it's on."""
    box, page = game.ring.whole, game.page
    for key in keys:
        box = page.box_of(key, box)
        page = cast(Any, next((piece for piece in page.pieces if piece.key == key), None))
    return Vec(box.centre.x, box.centre.y)


def card_at(game: TrickGame, card: Card) -> Vec:
    """Return somewhere on ``card`` that no other covers."""
    return game.top.resting()[card] + Vec(1.5, 1.5)


def press(game: TrickGame, at: Vec) -> None:
    """Press there."""
    game.point(at.x, at.y)


def does(game: TrickGame, choice: Choice) -> None:
    """Do ``choice`` with nothing but presses on what's on the screen."""
    if isinstance(choice, Call):
        press(game, middle(game, "bids", f"bid {choice.bid.name}" if choice.bid else "pass"))
    elif isinstance(choice, PutDown):
        for card in choice.cards:
            press(game, card_at(game, card))
        press(game, middle(game, "put down"))
    elif isinstance(choice, Play):
        press(game, card_at(game, choice.card))
        if choice.named is not None:
            press(game, middle(game, "naming", choice.named.value))


def until(game: TrickGame, kind: type[Stage] | None = None, most: int = 90_000) -> TrickGame:
    """Play on till it's the player's turn at a stage of ``kind`` (``None``: till it's over)."""
    rolls = random.Random(5)
    for _ in range(most):
        if game.over or (kind is not None and game.my_turn and isinstance(game.stage, kind)):
            return game
        if game.my_turn:
            made = game.hand.made
            does(game, QUICK.choose(Sight.of(game.stage, game.me, SECRETS), rolls))
            if game.hand.made == made:
                raise AssertionError("the presses didn't do it")
        elif game.result is not None:
            press(game, middle(game, "next"))
        game.step()
    raise AssertionError("it never got there")


def at(stage: Stage, ring: Ring = RING_WIDE) -> TrickGame:
    """Return a game that starts at ``stage``."""
    rules = TrickRules(lambda _number, _first: stage, PAIRS, SECRETS, LADDER, SHORT)
    game = begun(ring=ring, rules=rules)
    for _ in range(200):
        game.top.step()
    return game


def playing(bid: str, bidder: int = 0, number: int = 1) -> TrickGame:
    """Return a game about to be played for ``bid``."""
    return at(led(auction(number).table, PAIRS, Contract(bidder, LADDER[bid])))


def _strength(choice: Choice) -> int:
    """Return how high a card played is, hearts being trumps."""
    return LADDER["8 Hearts"].trumps.power(cast(Play, choice).card, None)


class MatchTests(unittest.TestCase):
    def test_whole_matches_can_be_played_by_pressing_whats_there(self) -> None:
        for seed, ring in ((1, RING_WIDE), (2, RING_UPRIGHT), (3, RING_UPRIGHT)):
            game = until(begun(seed, ring))
            self.assertIsNotNone(game.match.winner)
            self.assertEqual(game.won, game.match.winner == 0)
            self.assertEqual(game.score, game.match.scores[0])
            self.assertIsNotNone(game.result, "how it ended is still shown")

    def test_a_match_plays_again_exactly_from_what_was_pressed(self) -> None:
        game = until(begun(4))
        again = replay(lambda seed: TrickGame(seed, RULES, machine=QUICK), 4, game.inputs,
                       game.ticks)  # fmt: skip
        self.assertEqual((again.match, again.over), (game.match, True))

    def test_the_machines_see_no_more_than_their_seats_do(self) -> None:
        sights = []

        class Watched(Machine):
            def thinking(self, sight: Sight, rolls: random.Random) -> Any:
                sights.append(sight)
                return super().thinking(sight, rolls)

        game = TrickGame(1, RULES, machine=Watched(SHORT, deals=2, leaning=1, sets=2))
        game.point(1, 1)
        for _ in range(9000):
            if game.stage.turn is not None and sights and not game.my_turn:
                self.assertNotEqual(sights[-1].seat, 0)
            if game.my_turn:
                does(
                    game, game.stage.choices()[0] if not isinstance(game.stage, Auction) else PASS
                )
            game.step()
        self.assertGreater(len(sights), 20)
        for sight in sights:
            held = {card for pile in sight.stage.table.piles.values() for card in pile.cards}
            self.assertFalse(held & set(sight.view.unseen))
            self.assertTrue(sight.view.unseen)

    def test_every_hand_of_every_match_is_dealt_afresh(self) -> None:
        dealt = []

        def begin(number: int, first: int) -> Stage:
            dealt.append(number)
            return auction(number, first)

        rules = TrickRules(begin, PAIRS, SECRETS, LADDER, SHORT)
        for seed in range(9):
            until(begun(seed, rules=rules))
        self.assertGreater(len(dealt), 5)
        self.assertEqual(len(set(dealt)), len(dealt))

    def test_nothing_happens_till_its_started(self) -> None:
        game = TrickGame(1, RULES, machine=QUICK)
        for _ in range(300):
            game.step()
        self.assertEqual((game.hand.made, game.my_turn, game.may_bid(None)), (0, False, False))
        self.assertEqual(TrickGame(1, RULES).match.first, 1)
        game = TrickGame(0, RULES, machine=QUICK)  # (it's the player's bid first)
        self.assertFalse(game.my_turn)
        press(game, middle(game, "bids", "pass"))
        self.assertEqual(game.hand.made, 0, "the first press only starts it")


class PaceTests(unittest.TestCase):
    def test_each_seat_can_have_a_machine_of_its_own(self) -> None:
        asked: list[tuple[str, int]] = []

        def noting(name: str) -> Any:
            def thinking(sight: Sight, rolls: random.Random) -> Any:
                asked.append((name, sight.seat))
                return QUICK.thinking(sight, rolls)

            return mock.Mock(thinking=thinking)

        game = TrickGame(3, RULES, machine=noting("usual"), machines={2: noting("partner")})
        game.start()
        until(game, Tricks)
        self.assertEqual(set(asked), {("usual", 1), ("partner", 2), ("usual", 3)})

    def test_a_machine_takes_long_enough_to_be_followed(self) -> None:
        game = playing("8 Hearts", bidder=1)
        steps = 0
        while not game.hand.made:
            game.step()
            steps += 1
        self.assertGreaterEqual(steps, PACE)
        self.assertLess(steps, PACE * 2)

    def test_a_done_trick_stays_a_moment_then_goes_to_who_won_it(self) -> None:
        game = playing("8 Hearts", bidder=1)
        while not (isinstance(game.stage, Tricks) and game.stage.full):
            if game.my_turn:
                does(game, game.stage.choices()[0])
            game.step()
        for _ in range(HOLD - 2):
            self.assertFalse(game.top.swept)
            game.step()
        for _ in range(60):
            game.step()
        self.assertTrue(game.top.swept or not game.stage.full)

    def test_nobody_leads_while_the_last_trick_is_still_to_be_seen(self) -> None:
        for number in range(1, 20):
            game = playing("8 Hearts", number=number)
            while not cast(Tricks, game.stage).full:
                if game.my_turn:
                    does(game, max(game.stage.choices(), key=_strength))
                game.step()
            if game.stage.turn == game.me:
                break
        self.assertFalse(game.my_turn)
        until(game, Tricks)
        self.assertTrue(game.top.swept, "and it's gone by then")

    def test_if_everyone_passes_its_dealt_again_and_it_says_so(self) -> None:
        stage = auction(1, first=1)
        for _ in range(3):
            stage = cast(Auction, stage.after(PASS))
        game = at(stage)
        hand = game.hand
        does(game, PASS)
        self.assertEqual(game.hand, hand, "the last pass can be seen first")
        for _ in range(HOLD + 60):
            game.step()
        self.assertIsNot(game.hand, hand)
        self.assertEqual((game.match.dealt, game.match.results, game.result), (1, (), None))
        self.assertEqual(told_player(game), "Everyone passed, dealt again")


class PlayerTests(unittest.TestCase):
    def test_a_card_that_doesnt_follow_is_refused_and_it_says_why(self) -> None:
        for number in range(1, 30):
            game = playing("8 Hearts", bidder=1, number=number)
            until(game, Tricks)
            stage = cast(Tricks, game.stage)
            may = {cast(Play, play).card for play in stage.choices()}
            wrong = [card for card in game.top.hand if card not in may]
            if wrong:
                break
        press(game, card_at(game, wrong[0]))
        self.assertEqual(game.top.lit()[0], {wrong[0]: Light.REFUSED})
        led_suit = stage.trick.led(stage.trumps)
        assert led_suit is not None
        self.assertEqual(told_player(game), f"Follow {led_suit.value} if you can")
        self.assertIs(game.stage, stage)
        press(game, card_at(game, next(iter(may))))
        self.assertIsNot(game.stage, stage)
        self.assertEqual(game.note, "")

    def test_three_cards_are_picked_out_and_put_down(self) -> None:
        stage: Stage = auction(1).after(Call(LADDER["6 Hearts"]))
        for _ in range(3):
            stage = stage.after(PASS)
        game = at(stage)
        self.assertEqual(told_player(game), "Tap 3 cards to put down")
        first, *rest = game.top.hand[:4]
        for card in (first, first, *rest):
            press(game, card_at(game, card))
        self.assertEqual(game.top.raised, set(rest), "the first was put back")
        press(game, card_at(game, first))
        self.assertEqual(game.top.raised, set(rest), "there's no room for it")
        self.assertIn("Only 3", told_player(game))
        press(game, card_at(game, rest[0]))
        press(game, middle(game, "put down"))
        game.press(Control.ACTION)
        game.release(Control.ACTION)
        self.assertIs(game.stage, stage, "two aren't enough")
        press(game, card_at(game, first))
        game.press(Control.ACTION)
        self.assertIsInstance(game.stage, Tricks)
        self.assertFalse({first, *rest[1:]} & set(game.top.hand))

    def test_a_joker_led_with_no_trumps_asks_for_its_suit(self) -> None:
        number = next(n for n in range(99) if joker() in cast(
            Tricks, playing("7 No Trumps", number=n).stage).hand(0))  # fmt: skip
        game = playing("7 No Trumps", number=number)
        press(game, card_at(game, joker()))
        self.assertEqual((game.naming, game.hand.made), (joker(), 0))
        press(game, Vec(2, 40))
        self.assertIsNone(game.naming, "a press elsewhere takes it back")
        press(game, card_at(game, joker()))
        press(game, middle(game, "naming", "clubs"))
        trick = cast(Tricks, game.stage).trick
        self.assertEqual((trick.named, game.naming), (Suit.CLUBS, None))
        self.assertEqual(Name(0).says(game), "Joker as clubs")

    def test_they_cant_act_out_of_turn(self) -> None:
        game = playing("8 Hearts", bidder=1)
        game.tap(game.top.hand[0])
        game.put_down()
        game.bid(None)
        game.name(Suit.CLUBS)
        game.next_hand()
        self.assertEqual((game.hand.made, game.top.raised), (0, frozenset()))

    def test_only_a_bid_that_can_be_made_is_taken(self) -> None:
        stage = auction(1, first=3).after(Call(LADDER["7 Clubs"]))
        game = at(stage)
        panel = cast(Any, next(piece for piece in game.page.pieces if piece.key == "bids"))
        live = {piece.words for piece in panel.pieces[1:] if piece.live(game)}
        self.assertEqual(live, {"7", "7 NT", "8", "8 NT", "9", "9 NT", "10", "10 NT", "Misère",
                                "Open Misère", "Pass"})  # fmt: skip
        for bid in ("6 Hearts", "7 Spades", "7 Clubs"):
            press(game, middle(game, "bids", f"bid {bid}"))
        self.assertIs(game.stage, stage)
        press(game, middle(game, "bids", "bid Misère"))
        self.assertEqual(game.called(0), "Misère")
        self.assertEqual((game.called(3), game.called(1)), ("7 Clubs", ""))

    def test_sitting_out_the_rest_play_on(self) -> None:
        game = playing("Misère", bidder=2)
        for _ in range(40_000):
            self.assertFalse(game.my_turn)
            if game.result is not None:
                break
            game.step()
        self.assertIsNotNone(game.result)
        self.assertEqual(Name(0).says(game), "Sitting out")


class CarryingOnTests(unittest.TestCase):
    """A match left partway, and gone back to by its moves."""

    def stood(self, game: TrickGame) -> tuple[object, ...]:
        """Return all there is to how it stands."""
        return game.stage, game.match, game.moves, game.over

    def test_it_comes_back_as_it_was_and_goes_as_it_would_have(self) -> None:
        for kind in (Auction, Exchange, Tricks):
            kept: list[tuple[int, ...]] = []
            game = begun(6)
            game.keep = lambda game=game, kept=kept: kept.append(tuple(game.moves))
            until(game, kind)
            if kind is Tricks:  # (into the second hand)
                while not game.match.results or not isinstance(game.stage, Tricks):
                    if game.my_turn:
                        does(game, game.stage.choices()[0])
                    game.next_hand()
                    game.step()
            until(game, kind)
            again = TrickGame(6, RULES, machine=QUICK)
            again.carry_on(game.moves)
            self.assertEqual(self.stood(again), self.stood(game))
            self.assertEqual(again.top.hand, game.top.hand)
            self.assertFalse(again.top.gliding, "there's nothing to wait for")
            self.assertEqual(kept, [each for each in kept if each])
            for each in (game, again):
                until(each)
            self.assertEqual(self.stood(again), self.stood(game))

    def test_what_was_kept_at_the_players_last_move_comes_to_the_same(self) -> None:
        kept: list[tuple[int, ...]] = []
        game = begun(3)
        game.keep = lambda: kept.append(tuple(game.moves))
        until(game)
        self.assertGreater(len(kept), 10)
        for moves in (*kept[:: len(kept) // 5], kept[-1]):
            again = TrickGame(3, RULES, machine=QUICK)
            again.carry_on(moves)
            self.assertEqual(self.stood(until(again)), self.stood(game))

    def test_moves_that_could_not_be_made_are_refused(self) -> None:
        game = until(begun(3))
        for moves in ([999], [-1], [0, 10**9], [*game.moves, 0]):
            with self.assertRaises(ValueError):
                TrickGame(3, RULES, machine=QUICK).carry_on(moves)


class ScreenTests(unittest.TestCase):
    def drawn(self, game: TrickGame) -> Canvas:
        """Draw it, once every card's got to where it's going."""
        while game.top.gliding:
            game.top.step()
        canvas = Canvas()
        game.draw(cast(Sketch, canvas))
        for x, y in canvas.points_at:
            self.assertTrue(-0.01 <= x <= game.width + 0.01 and -0.01 <= y <= game.height + 0.01)
        return canvas

    def test_every_moment_fits_both_tables_and_says_what_it_should(self) -> None:
        for ring in (RING_WIDE, RING_UPRIGHT):
            rules = TrickRules(auction, PAIRS, SECRETS, LADDER)
            game = until(begun(3, ring, rules), Auction)
            game.onward = "Tap to go on"
            words = self.drawn(game).words
            self.assertTrue(
                {"Your bid", "Pass", "Open Misère", "10 NT", "You & North"} <= set(words)
            )
            game = until(game, Tricks)
            words = self.drawn(game).words
            self.assertNotIn("Your bid", words)
            self.assertIn("Your turn", words)
            while game.result is None:
                if game.my_turn:
                    does(game, game.stage.choices()[0])
                game.step()
            words = self.drawn(game).words
            self.assertTrue({"Hand over", "Next hand"} <= set(words))
            self.assertNotIn("Tap to go on", words, "only a match that's over")
            scores = game.match.scores
            self.assertTrue(any(line.endswith(f"now {scores[1]}") for line in words))
            words = self.drawn(until(game)).words
            self.assertIn("You win the match" if game.won else "Match lost", words)
            self.assertNotIn("Next hand", words)
            self.assertIn("Tap to go on", words)
            game.onward = ""
            self.assertNotIn("Tap to go on", self.drawn(game).words)

    def test_the_players_side_comes_first_and_only_tricks_won_are_counted(self) -> None:
        game = playing("8 Hearts", bidder=1)
        words = self.drawn(game).words
        self.assertLess(words.index("You & North"), words.index("West & East"))
        while cast(Tricks, game.stage).trick.plays or not cast(Tricks, game.stage).tricks:
            says = [Name(seat).says(game) for seat in range(4)]
            self.assertEqual(says, ["0 tricks"] * 4)
            if game.my_turn:
                does(game, game.stage.choices()[0])
            game.step()
        says = [Name(seat).says(game) for seat in range(4)]
        self.assertEqual(sorted(says), ["0 tricks"] * 3 + ["1 trick"])

    def test_long_names_fit_their_side_of_the_scores(self) -> None:
        sizes = []
        for names in (("You", "Al", "Bo", "Cy"), ("You", "Elder Murkwood", "Bo", "Elder Sludge")):
            game = begun(1, rules=replace(RULES, names=names))
            told: dict[str, float] = {}
            canvas = Canvas()
            canvas.text = (  # type: ignore[method-assign]  # to keep each word's size
                lambda _x, _y, words, told=told, **how: told.setdefault(words, how["points"])
            )
            game.draw(cast(Sketch, canvas))
            sizes.append(told[f"{names[1]} & {names[3]}"])
        room = RING_WIDE.board.width / 2
        self.assertLess(sizes[1], sizes[0])
        self.assertLessEqual(sizes[1] * 0.55 * len("Elder Murkwood & Elder Sludge"), room)

    def test_how_it_ended_is_said_either_way(self) -> None:
        said = set()
        for seed in range(12):
            game = until(begun(seed))
            said.add(game.won)
            words = self.drawn(game).words
            self.assertIn("You win the match" if game.won else "Match lost", words)
        self.assertEqual(said, {True, False})

    def test_the_kitty_and_the_joker_have_their_own_words(self) -> None:
        stage: Stage = auction(1).after(Call(LADDER["6 Hearts"]))
        for _ in range(3):
            stage = stage.after(PASS)
        for ring in (RING_WIDE, RING_UPRIGHT):
            self.assertIn("Put down", self.drawn(at(stage, ring)).words)
        game = playing("7 No Trumps")
        game.naming = joker()
        self.assertIn("The joker is", self.drawn(game).words)
        self.assertIsInstance(stage, Exchange)

    def test_buttons_of_the_bidding_dont_overlap_and_are_big_enough_to_tap(self) -> None:
        for ring in (RING_WIDE, RING_UPRIGHT):
            game = begun(1, ring)
            panel = next(piece for piece in game.page.pieces if piece.key == "bids")
            assert isinstance(panel, Page)
            boxes = [panel.box_of(piece.key, ring.panel) for piece in panel.pieces[1:]]
            self.assertEqual(len(boxes), 28)
            for n, box in enumerate(boxes):
                self.assertGreater(min(box.width, box.height), 4.5)
                self.assertFalse(any(box.shared(other) > 0.001 for other in boxes[:n]))

    def test_how_it_looks_is_noted_whenever_it_changes(self) -> None:
        game = playing("8 Hearts")
        for _ in range(3):
            game.step()
        still = game.seen
        game.step()
        self.assertEqual(game.seen, still, "nothing's moving")
        does(game, game.stage.choices()[0])
        moving = game.seen
        self.assertNotEqual(moving, still)
        game.step()
        self.assertNotEqual(game.seen, moving, "a card's on its way")

    def test_a_game_can_put_more_on_its_table(self) -> None:
        with mock.patch.object(TrickGame, "pieces", lambda _game: []):
            self.assertEqual(TrickGame(1, RULES).page.pieces, ())


if __name__ == "__main__":
    unittest.main()
