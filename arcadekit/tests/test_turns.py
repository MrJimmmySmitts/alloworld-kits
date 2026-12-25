"""Tests for turns: moves made, taken back, and begun again."""

from __future__ import annotations

import unittest
from dataclasses import dataclass

from arcadekit.actions import Action
from arcadekit.turns import Turns


@dataclass(frozen=True, kw_only=True)
class Take(Action[Turns[int], str]):
    """Some matches off the heap."""

    key: str = "take"
    name: str = "Take"
    count: int

    def ready(self, by: Turns[int]) -> bool:
        """Return whether there are as many."""
        return by.now >= self.count

    def land(self, by: Turns[int]) -> None:
        """Take them."""
        by.play(by.now - self.count)


class TurnsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.heap = Turns(5)

    def test_a_move_is_made_only_if_it_can_be(self) -> None:
        self.assertTrue(self.heap.do(Take(count=3)))
        self.assertFalse(self.heap.do(Take(count=3)))
        self.assertEqual((self.heap.now, self.heap.start, self.heap.made), (2, 5, 1))

    def test_moves_are_taken_back_one_at_a_time_to_the_start(self) -> None:
        for count in (1, 2):
            self.heap.do(Take(count=count))
        found = []
        while self.heap.undo():
            found.append(self.heap.now)
        self.assertEqual(found, [4, 5])
        self.assertFalse(self.heap.moved)
        self.assertEqual(self.heap.made, 2, "they were made, even so")

    def test_beginning_again_can_be_taken_back(self) -> None:
        self.assertFalse(self.heap.restart(), "it's just begun")
        self.heap.do(Take(count=1))
        self.heap.do(Take(count=1))
        self.assertTrue(self.heap.restart())
        self.assertEqual((self.heap.now, self.heap.start), (5, 5))
        self.assertFalse(self.heap.restart(), "it's as it began")
        self.assertTrue(self.heap.undo())
        self.assertEqual(self.heap.now, 3)


if __name__ == "__main__":
    unittest.main()
