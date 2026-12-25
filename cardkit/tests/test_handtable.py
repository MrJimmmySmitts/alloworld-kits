"""Tests for one hand of several as a player sees it: the ring, what shows, and what moves."""

from __future__ import annotations

import unittest
from itertools import combinations

from test_tricks import cards, name

from arcadekit.seats import Seats
from arcadekit.vector import Vec
from cardkit.bidding import KITTY, PASS, Call, PutDown, led
from cardkit.bids import Contract
from cardkit.cards import Suit
from cardkit.five_hundred import LADDER, PAIRS, SECRETS, auction
from cardkit.handtable import DEALING, GLIDE, RAISED, HandTable, arranged
from cardkit.layout import Spread
from cardkit.piles import Pile
from cardkit.ring import FOOT, HEAD, LEFT, RIGHT, RING_UPRIGHT, RING_WIDE
from cardkit.stages import Stage
from cardkit.table import Spot
from cardkit.tricks import Tricks
from cardkit.trumps import Trumps
from hudkit.place import Box

RINGS = (RING_WIDE, RING_UPRIGHT)
MINE = Spot("hand", 0)


def shown(stage: Stage, ring: int = 0) -> HandTable:
    """Return ``stage`` as seat 0 sees it."""
    return HandTable(stage, PAIRS, 0, SECRETS, RINGS[ring])


def played(bid: str, count: int, bidder: int = 0) -> Tricks:
    """Return deal 1, played for ``bid`` till ``count`` cards are down: each the first it may."""
    stage = led(auction(1).table, PAIRS, Contract(bidder, LADDER[bid]))
    for _ in range(count):
        after = stage.after(stage.choices()[0])
        assert isinstance(after, Tricks)
        stage = after
    return stage


class SpreadTests(unittest.TestCase):
    def test_it_is_centred_on_its_spot_and_squeezed_to_its_room(self) -> None:
        hand, card = Pile(cards("AS KS QS")), Vec(10, 15)
        across = Spread(0.5, 100).corners(hand, Vec(50, 0), card, 0)
        self.assertEqual(across, [Vec(45, 0), Vec(50, 0), Vec(55, 0)])
        tight = Spread(0.5, 16).corners(hand, Vec(50, 0), card, 0)
        self.assertEqual(tight, [Vec(47, 0), Vec(50, 0), Vec(53, 0)])
        down = Spread(0.4, 100, upright=True).corners(hand, Vec(0, 50), card, 0)
        self.assertEqual(down, [Vec(0, 44), Vec(0, 50), Vec(0, 56)])
        self.assertEqual(Spread(0.5, 100).corners(Pile(), Vec(), card, 0), [])


class RingTests(unittest.TestCase):
    def test_play_goes_round_clockwise_from_the_foot(self) -> None:
        sides = [RING_WIDE.side_of(seat, PAIRS, 1) for seat in (1, 2, 3, 0)]
        self.assertEqual(sides, [FOOT, LEFT, HEAD, RIGHT])
        self.assertEqual([RING_WIDE.side_of(n, Seats(3), 0) for n in range(3)],
                         [FOOT, LEFT, RIGHT])  # fmt: skip
        self.assertEqual(RING_WIDE.side_of(1, Seats(2), 0), HEAD)
        with self.assertRaises(ValueError):
            RING_WIDE.side_of(0, Seats(5), 0)

    def test_everything_is_on_the_table_and_no_hand_or_trick_covers_another(self) -> None:
        for ring in RINGS:
            for stage in (played("8 Hearts", 7), played("Open Misère", 5, bidder=1)):
                top = HandTable(stage, PAIRS, 0, SECRETS, ring)
                places = {}
                for spot, pile in top.table.piles.items():
                    boxes = [
                        top.layout.box(at, spot) for at in top.layout.corners(top.table, spot)
                    ]
                    for box in boxes:
                        self.assertTrue(ring.whole.holds(Vec(box.x, box.y)), spot)
                        self.assertTrue(ring.whole.holds(Vec(box.right, box.bottom)), spot)
                    if pile and spot.kind in {"hand", "trick"}:
                        first, last = boxes[0], boxes[-1]
                        places[spot] = Box(first.x, first.y, last.right - first.x,
                                           last.bottom - first.y)  # fmt: skip
                for one, other in combinations(places, 2):
                    self.assertEqual(places[one].shared(places[other]), 0, (one, other))

    def test_a_hand_of_thirteen_fits_with_room_to_read_and_tap_each(self) -> None:
        stage = auction(1).after(Call(LADDER["6 Hearts"]))
        for _ in range(3):
            stage = stage.after(PASS)
        for ring in RINGS:
            top = HandTable(stage, PAIRS, 0, SECRETS, ring)
            corners = top.layout.corners(top.table, MINE)
            self.assertEqual(len(corners), 13)
            self.assertGreater(corners[1].x - corners[0].x, ring.card * 0.4)
            self.assertGreaterEqual(corners[0].x, 0)
            self.assertLessEqual(corners[-1].x + ring.card, ring.width)

    def test_each_card_of_a_trick_is_on_the_side_of_whoever_played_it(self) -> None:
        for ring in RINGS:
            at = [ring.layout(PAIRS, 0).spots[Spot("trick", seat)] for seat in range(4)]
            self.assertLess(at[1].x, at[0].x)
            self.assertLess(at[0].x, at[3].x)
            self.assertLess(at[2].y, at[0].y)

    def test_the_two_sides_tricks_go_to_different_places(self) -> None:
        spots = RING_WIDE.layout(PAIRS, 0).spots
        self.assertNotEqual(spots[Spot("won", 0)], spots[Spot("won", 1)])
        for seat in range(4):
            self.assertEqual(spots[Spot("down", seat)], spots[Spot("won", seat % 2)])

    def test_a_card_being_played_goes_over_the_hands(self) -> None:
        order = list(RING_WIDE.layout(PAIRS, 0).spots)
        self.assertEqual({spot.kind for spot in order[-4:]}, {"trick"})


class ArrangedTests(unittest.TestCase):
    def order(self, hand: str, trumps: Trumps) -> str:
        return " ".join(map(name, arranged(cards(hand), trumps)))

    def test_trumps_come_first_with_the_bowers_and_the_colours_take_turns(self) -> None:
        hand = "5C AS KD JD JH 9H AH * 4H QS"
        hearts = Trumps(Suit.HEARTS, bowers=True)
        self.assertEqual(self.order(hand, hearts), "* JH JD AH 9H 4H 5C KD AS QS")
        self.assertEqual(self.order(hand, Trumps()), "* AS QS AH JH 9H 4H 5C KD JD")


class HandTableTests(unittest.TestCase):
    def test_they_see_their_own_cards_and_only_the_backs_of_the_rest(self) -> None:
        top = shown(auction(1))
        self.assertTrue(all(top.faces(MINE)))
        self.assertEqual(top.hand, arranged(auction(1).table[MINE].cards, Trumps()))
        for spot in (Spot("hand", 1), Spot("hand", 2), Spot("hand", 3), KITTY):
            self.assertFalse(any(top.faces(spot)), spot)

    def test_how_a_hidden_hand_lies_says_nothing_of_whats_in_it(self) -> None:
        """What's been put down leaves no gap where the kitty's cards were, or the low ones."""
        top = shown(auction(1))
        top.deal(auction(1), 7)
        lying = top.table[Spot("hand", 1)].cards
        self.assertNotEqual(lying, auction(1).table[Spot("hand", 1)].cards)
        self.assertNotEqual(lying, arranged(lying, Trumps()))
        self.assertEqual(set(lying), set(auction(1).table[Spot("hand", 1)].cards))

    def test_tricks_are_taken_face_down_and_a_trick_lies_face_up(self) -> None:
        top = shown(played("8 Hearts", 6))
        won = [spot for spot in top.table.spots("won") if top.table[spot]]
        self.assertEqual([top.faces(spot) for spot in won], [[False] * 4])
        up = [top.faces(Spot("trick", seat)) for seat in range(4)]
        self.assertEqual(sorted(up), [[], [], [True], [True]])

    def test_a_done_trick_lies_there_until_its_swept(self) -> None:
        stage = played("8 Hearts", 4)
        top = shown(stage)
        self.assertEqual(sum(len(top.table[Spot("trick", n)]) for n in range(4)), 4)
        top.show(stage, swept=True)
        self.assertEqual(sum(len(top.table[Spot("trick", n)]) for n in range(4)), 0)
        self.assertEqual(sum(len(top.table[Spot("won", n)]) for n in range(2)), 4)
        self.assertEqual(len(top.gliding), 4)
        half = played("8 Hearts", 3)
        self.assertEqual(half.swept, half.table, "it isn't done")

    def test_a_hand_laid_open_is_seen_and_spread_to_be_read(self) -> None:
        before, after = (shown(played("Open Misère", n, bidder=1)) for n in (2, 3))
        theirs = Spot("hand", 1)
        self.assertFalse(any(before.faces(theirs)))
        self.assertTrue(all(after.faces(theirs)))
        gaps = [b.layout.corners(b.table, theirs) for b in (before, after)]
        shut, spread = (at[1].y - at[0].y for at in gaps)
        self.assertGreater(spread, shut * 1.5)

    def test_a_card_played_glides_from_the_hand_to_the_trick(self) -> None:
        stage = played("8 Hearts", 0)
        top = shown(stage)
        play = stage.choices()[0]
        was = top.where()[play.card]
        top.show(stage.after(play))
        self.assertLess((top.where()[play.card] - was).length, 0.01)
        for _ in range(GLIDE):
            top.step()
        at = top.layout.spots[Spot("trick", 0)]
        self.assertLess((top.where()[play.card] - at).length, 0.01)
        self.assertFalse(top.gliding)

    def test_every_card_is_dealt_from_the_middle(self) -> None:
        top = shown(auction(1))
        top.deal(auction(1), 1)
        middle = top.layout.spots[KITTY]
        self.assertTrue(all((at - middle).length < 0.01 for at in top.where().values()))
        self.assertEqual(len(top.gliding), 40)
        for _ in range(DEALING):
            top.step()
        self.assertFalse(top.gliding)

    def test_a_card_picked_out_is_raised_and_found_where_its_seen(self) -> None:
        top = shown(auction(1))
        card, flat = top.hand[3], top.resting()
        self.assertEqual(top.mine(flat[card] + Vec(1, 1)), card)
        self.assertIsNone(top.mine(flat[card] + Vec(1, -1)))
        top.pick(card)
        self.assertAlmostEqual(flat[card].y - top.resting()[card].y, top.layout.card.y * RAISED)
        self.assertEqual(top.mine(flat[card] + Vec(1, -1)), card)
        top.pick(card)
        self.assertEqual(top.resting(), flat)

    def test_only_their_own_cards_are_found(self) -> None:
        top = shown(auction(1))
        for seat in (1, 2, 3):
            at = top.layout.corners(top.table, Spot("hand", seat))[0]
            self.assertIsNone(top.mine(at + Vec(1, 1)))

    def test_whats_put_down_goes_with_the_tricks_and_is_out_of_sight(self) -> None:
        stage: Stage = auction(1).after(Call(LADDER["6 Hearts"]))
        for _ in range(3):
            stage = stage.after(PASS)
        choice = stage.choices()[0]
        assert isinstance(choice, PutDown)
        top = shown(stage)
        self.assertEqual(top.hand, arranged(top.hand, LADDER["6 Hearts"].trumps), "at once")
        top.pick(choice.cards[0])
        top.show(stage.after(choice))
        self.assertEqual(top.faces(Spot("down", 0)), [False] * 3)
        self.assertFalse(top.raised)
        self.assertEqual(top.hand, arranged(top.hand, LADDER["6 Hearts"].trumps))


class FullTests(unittest.TestCase):
    def test_full_is_a_trick_done(self) -> None:
        self.assertEqual([played("8 Hearts", n).full for n in (0, 3, 4, 5)],
                         [False, False, True, False])  # fmt: skip


if __name__ == "__main__":
    unittest.main()
