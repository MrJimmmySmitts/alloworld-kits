"""Tests for looking ahead: the way to a win, or none."""

from __future__ import annotations

import unittest
from collections.abc import Iterator

from arcadekit.searching import search


def steps(state: int) -> Iterator[tuple[tuple[str, ...], int]]:
    """Add one, or double, up to 40."""
    if state < 40:
        yield ("add",), state + 1
        yield ("double",), state * 2


class SearchTests(unittest.TestCase):
    def test_it_finds_moves_that_win_in_order(self) -> None:
        moves = search(3, steps, lambda n: abs(26 - n), lambda n: n == 26)
        assert moves is not None
        now = 3
        for move in moves:
            now = now + 1 if move == "add" else now * 2
        self.assertEqual(now, 26)

    def test_the_nearest_looking_is_looked_at_first(self) -> None:
        looked = []

        def noted(state: int) -> Iterator[tuple[tuple[str, ...], int]]:
            looked.append(state)
            yield from steps(state)

        search(3, noted, lambda n: -n, lambda n: n >= 40)
        self.assertEqual(looked, [3, 6, 12, 24])

    def test_of_those_level_the_latest_found_is_looked_at_first(self) -> None:
        looked = []

        def pair(state: int) -> Iterator[tuple[tuple[str, ...], int]]:
            looked.append(state)
            if state == 0:
                yield ("low",), 1
                yield ("high",), 2

        search(0, pair, lambda _: 0, lambda n: n == 9)
        self.assertEqual(looked, [0, 2, 1])

    def test_one_already_won_takes_no_moves(self) -> None:
        self.assertEqual(search(5, steps, lambda n: n, lambda n: n == 5), [])

    def test_it_gives_up_when_there_is_no_way_or_after_so_many(self) -> None:
        self.assertIsNone(search(3, steps, lambda n: n, lambda n: n == 2))
        self.assertIsNone(search(3, steps, lambda n: n, lambda n: n == 30, most=3))
        self.assertIsNotNone(search(3, steps, lambda n: n, lambda n: n == 30))

    def test_states_with_the_same_key_are_looked_at_once(self) -> None:
        looked = []

        def noted(state: int) -> Iterator[tuple[tuple[str, ...], int]]:
            looked.append(state)
            yield from steps(state)

        self.assertIsNone(search(3, noted, lambda n: n, lambda n: n < 0, key=lambda n: n % 5))
        self.assertEqual(len(looked), len({n % 5 for n in looked}))


if __name__ == "__main__":
    unittest.main()
