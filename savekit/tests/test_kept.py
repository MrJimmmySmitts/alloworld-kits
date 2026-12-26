"""Tests for a save described by its fields: read, checked, written, and put aside if damaged."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from savekit.check import DamagedError
from savekit.fields import MOST, Counts, Field, Flag, OneOf, SomeOf, Whole
from savekit.kept import Kept

XP = Whole("xp")
TAUGHT = Flag("taught")
BACK = OneOf("back", ("stars", "moon"), "stars")
FOUND = SomeOf("found", ("a", "b", "c"))
PLAYED = Counts("played", ("easy", "hard"))
FIELDS: tuple[Field[Any], ...] = (XP, TAUGHT, BACK, FOUND, PLAYED)


class KeptTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "game" / "save.json"

    def kept(self) -> Kept:
        """Return the save, read afresh."""
        return Kept(self.path, FIELDS)

    def write(self, data: object) -> None:
        """Put ``data`` where the save is."""
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(data), "utf-8")

    def test_a_new_one_starts_fresh(self) -> None:
        save = self.kept()
        self.assertEqual((save[XP], save[TAUGHT], save[BACK]), (0, False, "stars"))
        self.assertEqual((save[FOUND], save[PLAYED], save.damaged), (set(), {}, ""))
        self.assertFalse(self.path.exists(), "nothing's written until it's stored")

    def test_what_is_stored_is_read_back(self) -> None:
        save = self.kept()
        save[XP], save[TAUGHT], save[BACK] = 7, True, "moon"
        save[FOUND].update(("c", "a"))
        save[PLAYED]["hard"] = 2
        save.store()
        self.assertEqual(json.loads(self.path.read_text("utf-8")), {
            "version": 1, "xp": 7, "taught": True, "back": "moon", "found": ["a", "c"],
            "played": {"hard": 2},
        })  # fmt: skip
        again = self.kept()
        self.assertEqual(again.to_dict(), save.to_dict())
        self.assertEqual(again[FOUND], {"a", "c"})

    def test_a_set_is_written_in_order(self) -> None:
        letters = SomeOf("letters", "abcdefghij")
        self.assertEqual(letters.written(set("jihgfedcba")), list("abcdefghij"))

    def test_two_saves_share_nothing(self) -> None:
        self.kept()[PLAYED]["easy"] = 1
        self.assertEqual(self.kept()[PLAYED], {})
        save = self.kept()
        written = save.to_dict()
        save[PLAYED]["easy"] = 1
        self.assertEqual(written["played"], {})

    def test_a_field_added_since_starts_fresh_and_one_dropped_is_let_go(self) -> None:
        self.write({"version": 1, "xp": 3, "gone": "since"})
        save = self.kept()
        self.assertEqual((save[XP], save[BACK], save.damaged), (3, "stars", ""))
        self.assertNotIn("gone", save.to_dict())

    def test_an_older_one_can_be_mended_before_its_checked(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path, size = Path(folder) / "save.json", OneOf("size", ("big", "small"), "small")
            path.write_text('{"version": 1, "size": "huge"}', "utf-8")
            kept = Kept(path, (size,), mend=lambda data: {**data, "size": "big"})
            self.assertEqual((kept[size], kept.damaged), ("big", ""))
            self.assertEqual(Kept(path, (size,))[size], "small", "unmended, it's damaged")

    def test_hostile_ones_are_put_aside(self) -> None:
        hostile: tuple[object, ...] = (
            [], "save", {}, {"version": 2}, {"version": "1"},
            {"xp": -1}, {"xp": MOST + 1}, {"xp": 1.5}, {"xp": True}, {"xp": None},
            {"taught": 1}, {"taught": None}, {"back": "'; DROP TABLE saves; --"},
            {"back": ["moon"]},
            {"found": ["z"]}, {"found": "abc"}, {"found": ["a"] * 4}, {"found": [["a"]]},
            {"played": {"poker": 1}}, {"played": {"easy": -1}}, {"played": {"easy": "lots"}},
            {"played": [1]}, {"played": {f"g{n}": 1 for n in range(9)}},
        )  # fmt: skip
        for data in hostile:
            if isinstance(data, dict) and data and "version" not in data:
                data = {"version": 1, **data}
            with self.subTest(data=str(data)[:50]):
                self.write(data)
                save = self.kept()
                self.assertNotEqual(save.damaged, "")
                self.assertEqual(save.to_dict(), Kept(self.path, FIELDS).to_dict())
                aside = self.path.with_name("save.json.damaged")
                self.assertEqual(json.loads(aside.read_text("utf-8")), data, "never lost")
                aside.unlink()

    def test_one_too_big_is_refused_unread(self) -> None:
        self.write({"version": 1, "xp": 1})
        self.assertIn("more than", Kept(self.path, FIELDS, most_bytes=9).damaged)

    def test_the_version_is_the_apps(self) -> None:
        self.write({"version": 3, "xp": 4})
        save = Kept(self.path, (XP,), version=3)
        self.assertEqual((save[XP], save.to_dict()["version"]), (4, 3))

    def test_fields_need_keys_of_their_own(self) -> None:
        for fields in ((XP, Flag("xp")), (Whole("version"),)):
            with self.assertRaisesRegex(ValueError, "key of its own"):
                Kept(self.path, fields)
        with self.assertRaises(KeyError):
            self.kept()[Whole("nowhere")] = 1

    def test_a_field_of_the_apps_own_reads_the_whole_save(self) -> None:
        class Toured(Flag):
            """Shown to anyone who's played, if it's from before it was kept."""

            def read(self, data: Any) -> bool:
                return super().read({"toured": data.get("xp", 0) > 0, **data})

        self.write({"version": 1, "xp": 4})
        self.assertTrue(Kept(self.path, (XP, Toured("toured")))[Toured("toured")])

    def test_a_kind_of_field_says_how_it_is_read(self) -> None:
        bare: Field[int] = Field("bare")
        with self.assertRaises(NotImplementedError):
            bare.fresh()
        with self.assertRaises(NotImplementedError):
            bare.checked(1)
        self.assertIsInstance(DamagedError("x"), ValueError)


if __name__ == "__main__":
    unittest.main()
