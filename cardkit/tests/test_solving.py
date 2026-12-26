"""Tests for finding deals that can be won: the solver, the list, and the command."""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from test_advice import cell, homes, laid
from test_solitaire import FREECELL, HOME, KLONDIKE, STOCK, WASTE, column, home, pile

from cardkit import prove
from cardkit.piles import Pile
from cardkit.placing import Builds, Starts
from cardkit.prove import failures, find, named, proves
from cardkit.proven import Proven, written
from cardkit.runs import alternates
from cardkit.solitaire import Dealt, Kind, Round, Solitaire
from cardkit.solving import Solver, solve
from cardkit.table import Table

YUKON = Solitaire(
    (HOME, Kind("column", 7, turns_up=True, rules=(Builds(alternates), Starts(13)))),
    Dealt("column", up=(1, *(5,) * 6), down=range(7)),
)
WHERE = f"{__name__}:"


def wins(game: Solitaire, table: Table) -> bool:
    """Return whether the solver's moves win ``game`` from ``table``, each allowed."""
    moves = solve(game, table, 400)
    if moves is None:
        return False
    play = Round(game, table)
    return all(play.do(move) for move in moves) and game.won(play.now)


class SolverTests(unittest.TestCase):
    def test_it_wins_deals_of_each_by_their_own_rules(self) -> None:
        for game, name in ((KLONDIKE, "Klondike"), (FREECELL, "FreeCell"), (YUKON, "Yukon")):
            with self.subTest(name):
                self.assertTrue(any(wins(game, game.deal(number)) for number in range(1, 9)))

    def test_it_turns_the_stock_as_often_as_it_takes(self) -> None:
        nearly = homes(13, 13, 13, 10)
        for stock, can in (("JC QC KC", True), ("KC QC JC", False), ("KC JC QC 2D 3D", False)):
            table = laid(KLONDIKE, {**nearly, STOCK: pile(stock, len(stock.split()))})
            self.assertEqual(wins(KLONDIKE, table), can, stock)
        again = {**nearly, STOCK: pile("QC", 1), WASTE: pile("KC JC")}
        self.assertTrue(wins(KLONDIKE, laid(KLONDIKE, again)), "right round and through it again")

    def test_one_that_cannot_be_won_is_given_up(self) -> None:
        nearly = homes(13, 13, 12, 11)
        full = {column(n): Pile() for n in range(8)}
        table = laid(FREECELL, {**nearly, **full, column(0): pile("QC KC KD")})
        self.assertTrue(wins(FREECELL, table), "there's room to move them")
        self.assertIsNone(solve(KLONDIKE, KLONDIKE.deal(1), 1))

    def test_tables_that_differ_only_in_which_column_is_which_are_the_same(self) -> None:
        solver = Solver(FREECELL)
        one = laid(FREECELL, {column(0): pile("9H"), column(1): pile("8S"), cell(0): pile("2C")})
        same = laid(FREECELL, {column(5): pile("8S"), column(1): pile("9H"), cell(3): pile("2C")})
        other = laid(FREECELL, {column(0): pile("9H 8S"), cell(0): pile("2C")})
        self.assertEqual(solver.key(one), solver.key(same))
        self.assertNotEqual(solver.key(one), solver.key(other))
        down = laid(
            FREECELL, {column(0): pile("9H", 1), column(1): pile("8S"), cell(0): pile("2C")}
        )
        self.assertNotEqual(solver.key(one), solver.key(down))

    def test_a_card_nothing_needs_goes_home_at_once(self) -> None:
        solver = Solver(KLONDIKE)
        piles = {**homes(2, 1), column(0): pile("3H"), column(1): pile("4S")}
        table = laid(KLONDIKE, {**piles, column(2): pile("2C")})
        self.assertGreater(len(list(solver.after(table))), 1, "the black two may need it")
        early = {**homes(1), column(0): pile("2H"), column(1): pile("AS 5C"),
                 column(2): pile("6H")}  # fmt: skip
        self.assertEqual(len(list(solver.after(laid(KLONDIKE, early)))), 1, "aces go home anyway")
        table = laid(KLONDIKE, {**piles, column(2): pile("5C")})
        self.assertEqual([moves[0].to for moves, _ in solver.after(table)], [home(0)])  # type: ignore[union-attr]  # (cards, not turns)


class ProvenTests(unittest.TestCase):
    def test_a_seed_picks_one_of_them_round_and_round(self) -> None:
        deals = Proven.read("3 5\n8\n")
        self.assertEqual([deals.pick(seed) for seed in range(4)], [3, 5, 8, 3])

    def test_what_is_written_is_read_back(self) -> None:
        numbers = tuple(range(1, 40))
        words = written(numbers)
        self.assertEqual(Proven.read(words).numbers, numbers)
        self.assertEqual([len(line.split()) for line in words.splitlines()], [15, 15, 9])

    def test_a_list_of_none_or_of_anything_else_is_refused(self) -> None:
        for words in ("", "1 two"):
            with self.assertRaises(ValueError):
                Proven.read(words)

    def test_a_package_can_ship_its_list(self) -> None:
        with self.assertRaises(FileNotFoundError):
            Proven.shipped("cardkit", "none.txt")


class ProveTests(unittest.TestCase):
    def test_only_a_solitaire_will_do(self) -> None:
        self.assertIs(named(f"{WHERE}YUKON"), YUKON)
        for where in (f"{WHERE}WHERE", f"{WHERE}NONE", __name__):
            with self.assertRaisesRegex(ValueError, "no solitaire"):
                named(where)

    def test_it_lists_the_deals_it_wins_in_order(self) -> None:
        with ThreadPoolExecutor(1) as pool:
            found = find(pool, f"{WHERE}FREECELL", 2, 60, most=300, at_once=2)
            none = find(pool, f"{WHERE}FREECELL", 5, 0, most=1, at_once=1)
        self.assertEqual(found, sorted(found))
        self.assertTrue(all(proves(FREECELL, number, 300) for number in found))
        self.assertEqual((len(found), none), (2, []), "it's out of time")

    def test_a_listed_deal_it_cannot_win_is_told(self) -> None:
        with ThreadPoolExecutor(1) as pool:
            self.assertEqual(failures(pool, f"{WHERE}FREECELL", [1, 2], most=1), [1, 2])

    def test_the_command_writes_the_file_and_checks_it(self) -> None:
        said = io.StringIO()
        threads = mock.patch.object(prove, "ProcessPoolExecutor", lambda _: ThreadPoolExecutor(1))
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(said), threads:
            path = Path(folder) / "deals.txt"
            asked = [f"{WHERE}FREECELL", str(path), "--count", "2", "--most", "300"]
            self.assertEqual(prove.main(asked), 0)
            self.assertEqual(len(Proven.read(path.read_text("utf-8")).numbers), 2)
            self.assertEqual(prove.main([*asked, "--check"]), 0)
            self.assertEqual(prove.main([*asked, "--check", "--most", "1"]), 1)
            kept = path.read_text("utf-8")
            self.assertEqual(prove.main([*asked, "--most", "1", "--seconds", "0"]), 1)
            self.assertEqual(path.read_text("utf-8"), kept, "nothing found, nothing lost")
        self.assertIn("2 deals won, of 2 wanted", said.getvalue())
        self.assertIn("can't be won", said.getvalue())


if __name__ == "__main__":
    unittest.main()
