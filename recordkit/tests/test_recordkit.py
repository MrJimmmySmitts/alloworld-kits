"""Tests for recordkit: entries, rankings, boards, the book, and their words."""

from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime, timedelta, timezone

from recordkit.board import TOP, Board
from recordkit.book import MOST_BOARDS, RecordBook
from recordkit.entry import Entry, utc_now
from recordkit.ranking import Ranking
from recordkit.words import NO_DATE, clock_text, date_text, place_text, value_text
from savekit.check import DamagedError

DAY = datetime(2026, 12, 16, 9, 30, tzinfo=UTC)


def won(seconds: float, minutes: int = 0) -> Entry:
    return Entry(0, seconds, won=True, at=DAY + timedelta(minutes=minutes))


def scored(score: int, minutes: int = 0, *, win: bool = False) -> Entry:
    return Entry(score, 60.0, won=win, at=DAY + timedelta(minutes=minutes))


class EntryTests(unittest.TestCase):
    def test_kept_and_read_back(self) -> None:
        entry = Entry(1200, 95.2506, won=True, at=DAY, name="Ada")
        data = json.loads(json.dumps(entry.to_dict()))
        self.assertEqual(data["at"], "2026-12-16T09:30:00+00:00")
        self.assertEqual(Entry.from_dict(data), Entry(1200, 95.251, won=True, at=DAY, name="Ada"))

    def test_an_old_best_has_no_date_or_name(self) -> None:
        data = Entry(50, 0.0).to_dict()
        self.assertEqual(data, {"score": 50, "seconds": 0.0, "won": False})
        self.assertEqual(Entry.from_dict(data), Entry(50, 0.0))

    def test_a_date_is_kept_in_utc(self) -> None:
        later = datetime(2026, 12, 16, 20, 0, tzinfo=timezone(timedelta(hours=10)))
        self.assertEqual(Entry.from_dict({"at": later.isoformat()}).at, later.astimezone(UTC))
        self.assertIs(utc_now().tzinfo, UTC)

    def test_hostile_entries_are_refused(self) -> None:
        bads: tuple[object, ...] = (
            [],
            "1200",
            {"score": -1},
            {"score": True},
            {"score": 10**13},
            {"score": "9"},
            {"seconds": "fast"},
            {"seconds": -1},
            {"seconds": False},
            {"seconds": 10**9},
            {"won": "yes"},
            {"at": "yesterday"},
            {"at": "2026-12-16T09:30:00"},  # no time zone
            {"at": 20261216},
            {"at": "2" * 400},
            {"name": "x" * 400},
            {"name": ["'; DROP TABLE records; --"]},
        )
        for bad in bads:
            with self.subTest(bad=bad), self.assertRaises(DamagedError):
                Entry.from_dict(bad)


class RankingTests(unittest.TestCase):
    def test_fastest_counts_wins_only_and_ranks_by_time(self) -> None:
        self.assertTrue(Ranking.FASTEST.timed)
        self.assertFalse(Ranking.FASTEST.counts(Entry(100, 10.0)))
        self.assertTrue(Ranking.FASTEST.beats(won(10.0), won(20.0)))
        self.assertFalse(Ranking.FASTEST.beats(won(10.0), won(10.0)))

    def test_highest_counts_any_game_that_scored(self) -> None:
        self.assertFalse(Ranking.HIGHEST.timed)
        self.assertTrue(Ranking.HIGHEST.counts(scored(1)))
        self.assertFalse(Ranking.HIGHEST.counts(scored(0, win=True)))
        self.assertTrue(Ranking.HIGHEST.beats(scored(20), scored(10)))


class BoardTests(unittest.TestCase):
    def test_of_ranks_what_counts_and_keeps_the_top(self) -> None:
        games = [won(float(s), minutes=s) for s in range(30, 0, -1)] + [Entry(9, 1.0)]
        board = Board.of(games, Ranking.FASTEST)
        self.assertEqual([e.seconds for e in board.entries], [float(s) for s in range(1, TOP + 1)])
        self.assertEqual(board.best, won(1.0, minutes=1))
        self.assertIsNone(Board(Ranking.HIGHEST).best)

    def test_a_game_level_with_another_places_after_it(self) -> None:
        board = Board.of([scored(50, 0), scored(30, 1)], Ranking.HIGHEST)
        self.assertEqual(board.place(scored(50, 5)), 2)
        self.assertEqual(board.place(scored(51, 5)), 1)
        self.assertEqual(board.place(scored(10, 5)), 3)
        self.assertIsNone(board.place(scored(0, 5)), "no points, no place")

    def test_with_entry_adds_it_and_drops_the_eleventh(self) -> None:
        board = Board.of([scored(100 - n, n) for n in range(TOP)], Ranking.HIGHEST)
        better, place = board.with_entry(scored(95, 20))
        self.assertEqual(place, 7, "after the 95 already there")
        self.assertEqual(len(better.entries), TOP)
        self.assertEqual(better.entries[6], scored(95, 20))
        self.assertNotIn(scored(91, 9), better.entries)
        same, none = board.with_entry(scored(1, 20))
        self.assertIsNone(none)
        self.assertIs(same, board)

    def test_a_loss_never_places_against_the_clock(self) -> None:
        board, place = Board(Ranking.FASTEST).with_entry(Entry(0, 5.0))
        self.assertIsNone(place)
        self.assertEqual(board.entries, ())

    def test_two_boards_merge_with_each_game_once(self) -> None:
        here = Board.of([won(30.0, 0), won(50.0, 1)], Ranking.FASTEST)
        there = Board.of([won(30.0, 0), won(40.0, 2)], Ranking.FASTEST)
        merged = here.merged(there)
        self.assertEqual([e.seconds for e in merged.entries], [30.0, 40.0, 50.0])

    def test_kept_and_read_back(self) -> None:
        board = Board.of([scored(5, 1), scored(7, 2, win=True)], Ranking.HIGHEST)
        data = json.loads(json.dumps(board.to_dict()))
        self.assertEqual(Board.from_dict(data), board)

    def test_a_board_read_is_ranked_afresh(self) -> None:
        data = {"ranking": "highest", "entries": [scored(1).to_dict(), scored(9).to_dict()]}
        self.assertEqual([e.score for e in Board.from_dict(data).entries], [9, 1])

    def test_hostile_boards_are_refused(self) -> None:
        too_many = [scored(1).to_dict()] * (TOP + 1)
        bads: tuple[object, ...] = (
            [],
            {"ranking": "slowest"},
            {"ranking": ["fastest"]},
            {"ranking": "fastest", "entries": {}},
            {"ranking": "fastest", "entries": too_many},
            {"ranking": "fastest", "entries": [{"score": -5}]},
        )
        for bad in bads:
            with self.subTest(bad=str(bad)[:40]), self.assertRaises(DamagedError):
                Board.from_dict(bad)


class BookTests(unittest.TestCase):
    def test_noting_games_on_their_boards(self) -> None:
        book = RecordBook()
        self.assertEqual(book.note("padlock", won(90.0), Ranking.FASTEST), 1)
        self.assertEqual(book.note("padlock", won(60.0, 1), Ranking.FASTEST), 1)
        self.assertIsNone(book.note("padlock", Entry(0, 30.0), Ranking.FASTEST))
        self.assertEqual(book.note("vault.zen", won(99.0), Ranking.FASTEST), 1)
        self.assertEqual(
            [e.seconds for e in book.board("padlock", Ranking.FASTEST).entries], [60.0, 90.0]
        )
        self.assertNotIn("other", book.boards, "a game that doesn't place makes no board")
        self.assertIsNone(book.note("other", Entry(0, 1.0), Ranking.FASTEST))
        self.assertNotIn("other", book.boards)

    def test_a_board_asked_for_another_way_is_ranked_that_way(self) -> None:
        book = RecordBook()
        book.note("classic", scored(5, win=True), Ranking.HIGHEST)
        book.note("classic", scored(9), Ranking.HIGHEST)
        timed = book.board("classic", Ranking.FASTEST)
        self.assertEqual([e.score for e in timed.entries], [5])

    def test_kept_and_read_back(self) -> None:
        book = RecordBook()
        book.note("a", scored(3), Ranking.HIGHEST)
        book.note("b.zen", won(12.0), Ranking.FASTEST)
        self.assertEqual(RecordBook.from_dict(json.loads(json.dumps(book.to_dict()))), book)
        self.assertEqual(RecordBook.from_dict(None), RecordBook())

    def test_hostile_books_are_refused(self) -> None:
        board = Board(Ranking.HIGHEST).to_dict()
        bads: tuple[object, ...] = (
            [],
            "records",
            {f"k{n}": board for n in range(MOST_BOARDS + 1)},
            {"k" * 100: board},
            {"a": {"ranking": "?"}},
        )
        for bad in bads:
            with self.subTest(bad=str(bad)[:40]), self.assertRaises(DamagedError):
                RecordBook.from_dict(bad)


class WordsTests(unittest.TestCase):
    def test_times(self) -> None:
        self.assertEqual(clock_text(65.9), "1:05")
        self.assertEqual(clock_text(3725), "1:02:05")

    def test_values(self) -> None:
        self.assertEqual(value_text(scored(12345), Ranking.HIGHEST), "12,345")
        self.assertEqual(value_text(won(61.0), Ranking.FASTEST), "1:01")

    def test_places(self) -> None:
        said = [place_text(n) for n in (1, 2, 3, 4, 10, 11, 12, 13, 21, 22, 23, 101, 111)]
        self.assertEqual(
            said,
            [
                "1st",
                "2nd",
                "3rd",
                "4th",
                "10th",
                "11th",
                "12th",
                "13th",
                "21st",
                "22nd",
                "23rd",
                "101st",
                "111th",
            ],
        )

    def test_dates(self) -> None:
        self.assertEqual(date_text(DAY, UTC), "16 Dec 2026")
        self.assertEqual(date_text(DAY, timezone(timedelta(hours=-10))), "15 Dec 2026")
        self.assertEqual(date_text(None), NO_DATE)


if __name__ == "__main__":
    unittest.main()
