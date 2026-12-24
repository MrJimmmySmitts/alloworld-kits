"""A game as an app of its own: its records kept, and a damaged or hostile save put aside."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from alloengine.alone import GameSpec, Keeper, Save, alone
from alloengine.play import ArcadeGame
from alloengine.screen import Palette
from savekit.check import DamagedError

COLOURS = Palette("dark", *["#000000"] * 19)


def make(seed: int, variant: str, player: Any) -> ArcadeGame:
    return ArcadeGame(seed)


SPEC: GameSpec[ArcadeGame] = GameSpec("tiny", "A Tiny Game", make, lambda _sketch, _game: None)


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
        return Keeper(self.path, COLOURS, self.said.append)

    def test_records_are_kept_for_next_time(self) -> None:
        keeper = self.keeper()
        self.assertEqual(keeper.lines(SPEC), ("A Tiny Game: none yet",))
        self.assertIn("best yet", keeper.finished(SPEC, finished(50), ""))
        self.assertIn("Your best is 50", keeper.finished(SPEC, finished(20), ""))
        again = self.keeper()
        self.assertEqual([entry.score for entry in again.records(SPEC, "").entries], [50, 20])
        self.assertEqual(again.lines(SPEC), ("A Tiny Game: 50",))
        self.assertEqual(self.said, [])

    def test_the_variant_picked_is_kept(self) -> None:
        self.keeper().remember_variant(SPEC, "hard")
        self.assertEqual(self.keeper().variant(SPEC), "hard")

    def test_a_damaged_save_is_put_aside_and_said(self) -> None:
        self.path.write_text("{not json", encoding="utf-8")
        keeper = self.keeper()
        self.assertEqual(keeper.save, Save())
        self.assertEqual(len(self.said), 1)
        self.assertEqual(len(list(self.path.parent.glob("*damaged*"))), 1)

    def test_hostile_saves_are_refused(self) -> None:
        good = Save().to_dict()
        bads: tuple[object, ...] = (
            [], None, {}, {**good, "version": 99}, {**good, "variant": 3},
            {**good, "variant": "x" * 1000}, {**good, "records": "drop table"},
            {**good, "records": {"": [{"score": -(10**99)}]}},
        )  # fmt: skip
        for bad in bads:
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(DamagedError):
                Save.from_dict(bad)
        self.assertEqual(Save.from_dict(json.loads(json.dumps(good))), Save())


class AloneTests(unittest.TestCase):
    def test_an_app_is_made_from_the_spec(self) -> None:
        app = alone(SPEC, COLOURS, COLOURS)
        self.assertEqual((app.title, app.name), ("A Tiny Game", "tiny"))
        with mock.patch.dict(os.environ, {"TINY_HOME": "somewhere"}):
            self.assertEqual(app.save_path(), Path("somewhere") / "save.json")


if __name__ == "__main__":
    unittest.main()
