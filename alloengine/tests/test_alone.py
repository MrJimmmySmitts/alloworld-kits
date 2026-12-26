"""A game as an app of its own: its records kept, and a damaged or hostile save put aside."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest import mock

from alloengine.alone import GameSpec, Keeper, Progression, alone
from alloengine.play import ArcadeGame
from alloengine.screen import Palette

COLOURS = Palette("dark", *["#000000"] * 19)


def make(seed: int, variant: str, player: Any) -> ArcadeGame:
    return ArcadeGame(seed)


SPEC: GameSpec[ArcadeGame] = GameSpec("tiny", "A Tiny Game", make, lambda _sketch, _game: None)
GRADED = replace(SPEC, variants=(("easy", "Easy"), ("hard", "Hard")))
FRESH = {"version": 1, "variant": "", "records": {}}


def finished(score: int) -> ArcadeGame:
    game = ArcadeGame(1)
    game.start()
    game.step()
    game.score = score
    game.end()
    return game


class KeeperTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "save.json"
        self.said: list[str] = []

    def keeper(self) -> Keeper:
        return Keeper(SPEC, Progression(), self.path, COLOURS, self.said.append)

    def test_records_are_kept_for_next_time(self) -> None:
        keeper = self.keeper()
        self.assertEqual(keeper.lines(), ("A Tiny Game: none yet",))
        self.assertIn("best yet", keeper.finished(SPEC, finished(50), ""))
        self.assertIn("Your best is 50", keeper.finished(SPEC, finished(20), ""))
        again = self.keeper()
        self.assertEqual([entry.score for entry in again.records(SPEC, "").entries], [50, 20])
        self.assertEqual(again.lines(), ("A Tiny Game: 50",))
        self.assertEqual(self.said, [])

    def test_the_variant_picked_is_kept(self) -> None:
        def keeper() -> Keeper:
            return Keeper(GRADED, Progression(), self.path, COLOURS, self.said.append)

        self.assertEqual(keeper().variant(GRADED), "easy", "the first, before any's picked")
        keeper().remember_variant(GRADED, "hard")
        keeper().remember_variant(GRADED, "poker")
        self.assertEqual(keeper().variant(GRADED), "hard")

    def test_a_damaged_save_is_put_aside_and_said(self) -> None:
        self.path.write_text("{not json", encoding="utf-8")
        keeper = self.keeper()
        self.assertEqual(keeper.save.to_dict(), FRESH)
        self.assertIn("so the records start afresh.", self.said[0])
        self.assertEqual(len(self.said), 1)
        self.assertEqual(len(list(self.path.parent.glob("*damaged*"))), 1)

    def test_the_save_of_the_version_before_still_opens(self) -> None:
        """What v0.63.0 wrote for a game with no variants, such as Slime Invaders."""
        entry = {"score": 70, "seconds": 12.5, "won": False, "at": "2026-12-25T01:02:03+00:00"}
        old = {"version": 1, "variant": "",
               "records": {"": {"ranking": "highest", "entries": [entry]}}}  # fmt: skip
        self.path.write_text(json.dumps(old), encoding="utf-8")
        keeper = self.keeper()
        self.assertEqual(keeper.lines(), ("A Tiny Game: 70",))
        self.assertEqual(self.said, [])
        self.assertEqual(keeper.save.to_dict()["variant"], "")

    def test_hostile_saves_are_refused(self) -> None:
        bads: tuple[object, ...] = (
            [], {}, {**FRESH, "version": 99}, {**FRESH, "variant": 3},
            {**FRESH, "variant": "x" * 1000}, {**FRESH, "records": "drop table"},
            {**FRESH, "records": {"": [{"score": -(10**99)}]}},
        )  # fmt: skip
        for bad in bads:
            with self.subTest(bad=str(bad)[:60]):
                self.said.clear()
                self.path.write_text(json.dumps(bad), encoding="utf-8")
                self.assertEqual(self.keeper().save.to_dict(), FRESH)
                self.assertEqual(len(self.said), 1)


class AloneTests(unittest.TestCase):
    def test_an_app_is_made_from_the_spec(self) -> None:
        app = alone(SPEC, COLOURS, COLOURS)
        self.assertEqual((app.title, app.name), ("A Tiny Game", "tiny"))
        with mock.patch.dict(os.environ, {"TINY_HOME": "somewhere"}):
            self.assertEqual(app.save_path(), Path("somewhere") / "save.json")


if __name__ == "__main__":
    unittest.main()
