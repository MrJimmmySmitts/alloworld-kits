"""Tests for the records as a field of a save, and best scores from before there were any."""

from __future__ import annotations

import unittest

from recordkit.entry import Entry
from recordkit.kept import Records
from recordkit.ranking import Ranking
from savekit.check import DamagedError

FIELD = Records("records", ("easy", "hard"), older="best")


class RecordsTests(unittest.TestCase):
    def test_they_are_read_back(self) -> None:
        book = FIELD.fresh()
        book.note("hard", Entry(50, 9.0), Ranking.HIGHEST)
        self.assertEqual(FIELD.read({"records": FIELD.written(book), "best": {"easy": 3}}), book)
        self.assertEqual(FIELD.read({}).boards, {})

    def test_the_best_scores_an_older_save_kept_become_the_first(self) -> None:
        book = FIELD.read({"best": {"easy": 30, "hard": 0}})
        self.assertEqual([entry.score for entry in book.boards["easy"].entries], [30])
        self.assertNotIn("hard", book.boards, "it never scored")
        plain = Records("records", ("easy",))
        self.assertEqual(plain.read({"best": {"easy": 30}, "": {"easy": 30}}).boards, {})

    def test_hostile_ones_are_refused(self) -> None:
        board = {"ranking": "highest", "entries": []}
        hostile: tuple[dict[str, object], ...] = (
            {"records": {"poker": board}}, {"records": "fast"}, {"records": {"easy": []}},
                     {"best": {"poker": 3}}, {"best": {"easy": -3}},
        )  # fmt: skip
        for data in hostile:
            with self.subTest(data), self.assertRaises(DamagedError):
                FIELD.read(data)


if __name__ == "__main__":
    unittest.main()
