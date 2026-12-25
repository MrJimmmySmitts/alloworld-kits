"""Tests for a game left partway: kept, read back, and refused if it's been changed."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from savekit.check import DamagedError
from savekit.kept import Kept
from savekit.unfinished import LeftOff, Unfinished

LEFT = LeftOff("left", ("easy", "hard"), most_moves=5)
GOOD = {"variant": "easy", "seed": 7, "moves": [0, 3]}


class UnfinishedTests(unittest.TestCase):
    def test_it_is_read_back_as_it_was_and_there_may_be_none(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "save.json"
            save = Kept(path, (LEFT,))
            self.assertIsNone(save[LEFT])
            save[LEFT] = Unfinished("hard", 9, (4, 0, 1))
            save.store()
            self.assertEqual(
                json.loads(path.read_text("utf-8"))["left"],
                {"variant": "hard", "seed": 9, "moves": [4, 0, 1]},
            )
            save = Kept(path, (LEFT,))
            self.assertEqual(save[LEFT], Unfinished("hard", 9, (4, 0, 1)))
            save[LEFT] = None
            save.store()
            self.assertIsNone(Kept(path, (LEFT,))[LEFT])

    def test_anything_else_is_refused(self) -> None:
        self.assertEqual(LEFT.checked(GOOD), Unfinished("easy", 7, (0, 3)))
        wrong: tuple[object, ...] = (
            [], "x", 3, {}, {**GOOD, "variant": "vault"}, {**GOOD, "variant": None},
            {**GOOD, "seed": -1}, {**GOOD, "seed": "7"}, {**GOOD, "seed": True},
            {**GOOD, "moves": [1] * 6}, {**GOOD, "moves": [-1]}, {**GOOD, "moves": [0.5]},
            {**GOOD, "moves": "012"}, {**GOOD, "moves": {"0": 1}},
        )  # fmt: skip
        for value in wrong:
            with self.subTest(value=value), self.assertRaises(DamagedError):
                LEFT.checked(value)


if __name__ == "__main__":
    unittest.main()
