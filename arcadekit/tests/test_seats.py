"""Tests for seats: the order of play, sides, and only the one whose turn it is playing."""

from __future__ import annotations

import unittest
from dataclasses import dataclass, replace

from arcadekit.actions import Action
from arcadekit.seats import SeatedTurns, Seats

PAIRS = Seats(4, sides=2)
ALONE = Seats(3)


class SeatsTests(unittest.TestCase):
    def test_play_goes_round_and_back_to_the_first(self) -> None:
        self.assertEqual([PAIRS.after(seat) for seat in PAIRS.all], [1, 2, 3, 0])
        self.assertEqual(PAIRS.round(2), (2, 3, 0, 1))

    def test_those_sitting_out_are_passed_over(self) -> None:
        self.assertEqual(PAIRS.round(1, out={3}), (1, 2, 0))
        self.assertEqual(PAIRS.after(2, out={3}), 0)
        self.assertEqual(PAIRS.after(3, out={3, 0}), 1, "after one who's out themselves")
        self.assertEqual(PAIRS.round(3, out={3}), (0, 1, 2))
        self.assertEqual(PAIRS.after(1, out={0, 2, 3}), 1, "there's nobody else")
        with self.assertRaises(ValueError):
            PAIRS.after(1, out=PAIRS.all)

    def test_partners_sit_opposite(self) -> None:
        self.assertEqual([PAIRS.side(seat) for seat in PAIRS.all], [0, 1, 0, 1])
        self.assertEqual((PAIRS.each_side, ALONE.each_side), (range(2), range(3)))
        self.assertEqual((PAIRS.mates(1), PAIRS.members(1)), ((3,), (1, 3)))
        self.assertEqual((PAIRS.rivals(1), PAIRS.rivals(2)), ((2, 0), (3, 1)))

    def test_each_can_be_for_themselves(self) -> None:
        self.assertEqual([ALONE.side(seat) for seat in ALONE.all], [0, 1, 2])
        self.assertEqual((ALONE.mates(1), ALONE.rivals(1)), ((), (2, 0)))

    def test_bigger_sides_are_even_too(self) -> None:
        six = Seats(6, sides=2)
        self.assertEqual((six.mates(0), six.rivals(0)), ((2, 4), (1, 3, 5)))
        self.assertEqual(Seats(6, sides=3).mates(1), (4,))

    def test_a_table_nobody_could_sit_at_is_refused(self) -> None:
        for count, sides in ((0, 0), (-1, 0), (3, 2), (4, -1), (4, 3)):
            with self.assertRaises(ValueError):
                Seats(count, sides)
        for seat in (-1, 4):
            with self.assertRaises(ValueError):
                PAIRS.round(seat)


@dataclass(frozen=True)
class Heap:
    """Some matches, and whose turn it is to take one."""

    left: int
    turn: int | None = 0


@dataclass(frozen=True, kw_only=True)
class Take(Action[SeatedTurns[Heap], str]):
    """One off the heap."""

    key: str = "take"
    name: str = "Take"

    def ready(self, by: SeatedTurns[Heap]) -> bool:
        """Return whether there's one."""
        return by.now.left > 0

    def land(self, by: SeatedTurns[Heap]) -> None:
        """Take it, and it's the next one's turn, until there are none."""
        now = by.now
        after = ALONE.after(now.turn or 0) if now.left > 1 else None
        by.play(replace(now, left=now.left - 1, turn=after))


class SeatedTurnsTests(unittest.TestCase):
    def test_only_the_one_whose_turn_it_is_can_play(self) -> None:
        heap = SeatedTurns(Heap(4))
        for turn in (0, 1, 2, 0):
            for other in ALONE.rivals(turn):
                before = heap.now
                self.assertFalse(heap.by(other, Take()))
                self.assertEqual(heap.now, before, "nothing's changed")
            self.assertTrue(heap.by(turn, Take()))
        self.assertEqual((heap.now, heap.made), (Heap(0, None), 4))
        self.assertFalse(any(heap.by(seat, Take()) for seat in ALONE.all), "it's over")

    def test_what_cant_be_done_isnt_and_their_turn_goes_on(self) -> None:
        heap = SeatedTurns(Heap(0, turn=1))
        self.assertFalse(heap.by(1, Take()))
        self.assertEqual(heap.now.turn, 1)

    def test_taking_one_back_gives_its_player_their_turn_again(self) -> None:
        heap = SeatedTurns(Heap(4))
        heap.by(0, Take())
        self.assertTrue(heap.undo())
        self.assertEqual(heap.now, Heap(4, 0))


if __name__ == "__main__":
    unittest.main()
