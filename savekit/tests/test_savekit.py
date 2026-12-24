"""Tests for savekit: where a save is kept, writing it whole, and refusing a damaged one."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from savekit import check, jsonfile
from savekit.check import DamagedError
from savekit.place import PHONE_STORAGE, save_dir


class PlaceTests(unittest.TestCase):
    def where(self, environ: dict[str, str], platform: str = "linux") -> Path:
        return save_dir("TOY_HOME", "Toy", "toy", environ, platform)

    def test_the_apps_own_variable_wins(self) -> None:
        both = {"TOY_HOME": "/try", PHONE_STORAGE: "/phone", "APPDATA": "/roaming"}
        self.assertEqual(self.where(both, "win32"), Path("/try"))

    def test_then_the_phones_storage(self) -> None:
        self.assertEqual(self.where({PHONE_STORAGE: "/phone"}), Path("/phone"))

    def test_windows_keeps_it_in_appdata(self) -> None:
        self.assertEqual(self.where({"APPDATA": "/roaming"}, "win32"), Path("/roaming/Toy"))

    def test_elsewhere_in_the_xdg_data_folder(self) -> None:
        self.assertEqual(self.where({"XDG_DATA_HOME": "/data"}), Path("/data/toy"))
        self.assertEqual(self.where({}), Path.home() / ".local" / "share" / "toy")
        self.assertEqual(self.where({}, "win32").name, "toy", "no APPDATA: as elsewhere")

    def test_an_empty_variable_counts_as_unset(self) -> None:
        self.assertEqual(self.where({"TOY_HOME": "", "XDG_DATA_HOME": "/data"}), Path("/data/toy"))


class FileTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "deep" / "save.json"

    def load(self, most_bytes: int = 200) -> tuple[dict[str, int], str]:
        def parse(data: object) -> dict[str, int]:
            if not isinstance(data, dict):
                raise DamagedError("not a save")
            return check.counts(data, "best", 4, 100)

        return jsonfile.load(self.path, parse, dict, most_bytes)

    def test_no_file_is_a_fresh_save(self) -> None:
        self.assertIsNone(jsonfile.read(self.path, 10))
        self.assertEqual(self.load(), ({}, ""))

    def test_written_whole_and_read_back(self) -> None:
        jsonfile.write(self.path, {"best": {"a": 3}})
        self.assertEqual(self.load(), ({"a": 3}, ""))
        self.assertEqual(
            [p.name for p in self.path.parent.iterdir()], ["save.json"], "nothing partial left"
        )

    def test_a_damaged_save_is_put_aside_and_a_fresh_one_used(self) -> None:
        cases: dict[str, bytes] = {
            "not JSON": b"{",
            "not UTF-8": b"\xff\xfe",
            "too big": json.dumps({"best": {"a": 1}, "pad": "x" * 300}).encode(),
            "of another shape": b"[]",
            "out of range": json.dumps({"best": {"a": 101}}).encode(),
            "too long": json.dumps({"best": {str(n): 1 for n in range(5)}}).encode(),
            "a flag for a number": json.dumps({"best": {"a": True}}).encode(),
        }
        for name, content in cases.items():
            with self.subTest(name):
                self.assert_put_aside(content)

    def test_json_python_cant_take_in_is_put_aside(self) -> None:
        deep = 200_000
        cases: dict[str, bytes] = {
            "lists nested too deeply": b"[" * deep + b"]" * deep,
            "tables nested too deeply": b'{"a":' * deep + b"1" + b"}" * deep,
            "too long a number": b'{"best": {"a": ' + b"9" * 5000 + b"}}",
        }
        for name, content in cases.items():
            with self.subTest(name):
                self.assert_put_aside(content, most_bytes=len(content))

    def assert_put_aside(self, content: bytes, most_bytes: int = 200) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(content)
        save, why = self.load(most_bytes)
        self.assertEqual(save, {})
        self.assertTrue(why)
        self.assertFalse(self.path.exists())
        aside = self.path.with_name("save.json.damaged")
        self.assertEqual(aside.read_bytes(), content, "kept, not deleted")


class CheckTests(unittest.TestCase):
    def test_whole_numbers_in_range(self) -> None:
        self.assertEqual(check.whole(5, "n", 9), 5)
        for bad in (-1, 10, 2.0, "3", None, False):
            with self.subTest(bad=bad), self.assertRaises(DamagedError):
                check.whole(bad, "n", 9)

    def test_short_text(self) -> None:
        self.assertEqual(check.text("ab", "name", 2), "ab")
        for bad in ("abc", 1, None):
            with self.subTest(bad=bad), self.assertRaises(DamagedError):
                check.text(bad, "name", 2)

    def test_a_choice_from_a_list(self) -> None:
        self.assertEqual(check.choice("a", "mode", ("a", "b")), "a")
        for bad in ("c", 1, None):
            with self.subTest(bad=bad), self.assertRaises(DamagedError):
                check.choice(bad, "mode", ("a", "b"))

    def test_tables_and_lists(self) -> None:
        self.assertEqual(check.table({}, "t", 2), {})
        self.assertEqual(check.table({"t": {1: "x"}}, "t", 2), {"1": "x"}, "keys as text")
        self.assertEqual(check.items({"l": [1, 2]}, "l", 2), [1, 2])
        self.assertEqual(check.items({}, "l", 2), [])
        bad_tables: list[dict[str, object]] = [{"t": []}, {"t": {"a": 1, "b": 2, "c": 3}}]
        for bad in bad_tables:
            with self.subTest(bad=bad), self.assertRaises(DamagedError):
                check.table(bad, "t", 2)
        bad_lists: list[dict[str, object]] = [{"l": {}}, {"l": [1, 2, 3]}]
        for bad in bad_lists:
            with self.subTest(bad=bad), self.assertRaises(DamagedError):
                check.items(bad, "l", 2)


if __name__ == "__main__":
    unittest.main()
