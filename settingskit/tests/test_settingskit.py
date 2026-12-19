"""Tests for settingskit: each kind of setting, a sheet of them, and their file."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from savekit.check import DamagedError
from settingskit import store
from settingskit.options import Choice, KeyBind, Steps, Toggle
from settingskit.sheet import MOST_OPTIONS, Sheet

SHEET = Sheet(
    "toy",
    (
        Choice("theme", "Theme", ("Dark", "Light")),
        Toggle("full", "Full screen"),
        Steps("music", "Music", 0, 100, 10, 70, "%"),
    ),
)


class OptionTests(unittest.TestCase):
    def test_a_toggle_flips_and_says_so(self) -> None:
        full = Toggle("full", "Full screen")
        self.assertTrue(full.step(False, 1))
        self.assertFalse(full.step(False, 2))
        self.assertTrue(full.step(False, -1))
        self.assertEqual((full.shown(True), full.shown(False)), ("On", "Off"))

    def test_a_toggle_holds_only_on_or_off(self) -> None:
        for wrong in (1, "yes", None):
            with self.assertRaises(DamagedError):
                Toggle("full", "Full screen").check(wrong)

    def test_a_choice_goes_round(self) -> None:
        theme = Choice("theme", "Theme", ("Dark", "Light", "Gold"))
        self.assertEqual(theme.default, "Dark")
        self.assertEqual(theme.step("Gold", 1), "Dark")
        self.assertEqual(theme.step("Dark", -1), "Gold")
        self.assertEqual(theme.step("gone", 1), "Light")
        self.assertEqual(theme.shown("Gold"), "Gold")

    def test_a_choice_refuses_what_isnt_one(self) -> None:
        theme = Choice("theme", "Theme", ("Dark", "Light"))
        with self.assertRaises(DamagedError):
            theme.check("Neon")
        with self.assertRaises(DamagedError):
            theme.check(1)
        with self.assertRaises(ValueError):
            Choice("theme", "Theme", ())
        with self.assertRaises(ValueError):
            Choice("theme", "Theme", ("Dark",), "Light")

    def test_steps_stay_in_range(self) -> None:
        music = Steps("music", "Music", 0, 100, 10, 70, "%")
        self.assertEqual(music.step(70, 1), 80)
        self.assertEqual(music.step(100, 1), 100)
        self.assertEqual(music.step(0, -3), 0)
        self.assertEqual(music.shown(80), "80%")

    def test_a_key_binding_holds_a_key_s_name_and_isn_t_stepped(self) -> None:
        use = KeyBind("use", "Use", "E")
        self.assertEqual(
            (use.check("Shift"), use.step("E", 1), use.shown("Q")), ("Shift", "E", "Q")
        )
        for bad in ("", " E", "x" * 25, 3, None, "\n"):
            with self.assertRaises(DamagedError):
                use.check(bad)

    def test_steps_refuse_what_isnt_a_number_in_range(self) -> None:
        music = Steps("music", "Music", 0, 100, 10, 70)
        for wrong in (True, "70", 101, -1, 7.5):
            with self.assertRaises(DamagedError):
                music.check(wrong)
        with self.assertRaises(ValueError):
            Steps("music", "Music", 10, 0)
        with self.assertRaises(ValueError):
            Steps("music", "Music", 0, 10, 1, 11)


class SheetTests(unittest.TestCase):
    def test_the_defaults(self) -> None:
        settings = SHEET.defaults()
        self.assertEqual(settings.values, {"theme": "Dark", "full": False, "music": 70})
        self.assertEqual([option.key for option in SHEET], ["theme", "full", "music"])

    def test_changing_a_setting_tells_who_listens(self) -> None:
        heard: list[str] = []
        settings = SHEET.defaults()
        settings.changed = heard.append
        settings.step("music", 1)
        settings.step("theme", 1)
        settings.set("theme", "Light")  # no change: not heard again
        self.assertEqual((settings["music"], settings.shown("music")), (80, "80%"))
        self.assertEqual(heard, ["music", "theme"])
        settings.reset()
        self.assertEqual(settings.values, SHEET.defaults().values)

    def test_setting_a_wrong_value_is_refused(self) -> None:
        settings = SHEET.defaults()
        with self.assertRaises(DamagedError):
            settings.set("music", 5000)
        with self.assertRaises(KeyError):
            settings.set("nothing", 1)

    def test_a_round_trip(self) -> None:
        settings = SHEET.defaults()
        settings.step("full", 1)
        self.assertEqual(SHEET.from_dict(settings.to_dict()), settings)

    def test_settings_gone_are_let_go_and_new_ones_default(self) -> None:
        data = {"sheet": "toy", "version": 1, "values": {"gone": 5, "full": True}}
        self.assertEqual(
            SHEET.from_dict(data).values, {"theme": "Dark", "full": True, "music": 70}
        )

    def test_hostile_settings_are_refused(self) -> None:
        good = SHEET.defaults().to_dict()
        wrong: object
        for wrong in (
            [],
            {**good, "sheet": "other"},
            {**good, "version": 2},
            {**good, "values": []},
            {**good, "values": {str(n): 0 for n in range(MOST_OPTIONS + 1)}},
            {**good, "values": {"music": "loud"}},
        ):
            with self.subTest(wrong=wrong), self.assertRaises(DamagedError):
                SHEET.from_dict(wrong)

    def test_a_sheet_refuses_two_keys_alike(self) -> None:
        with self.assertRaises(ValueError):
            Sheet("toy", (Toggle("a", "A"), Toggle("a", "B")))
        with self.assertRaises(ValueError):
            Sheet("toy", tuple(Toggle(str(n), "A") for n in range(MOST_OPTIONS + 1)))
        with self.assertRaises(KeyError):
            SHEET.option("nothing")


class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / store.NAME

    def test_no_file_is_the_defaults(self) -> None:
        settings, why = store.load(self.path, SHEET)
        self.assertEqual((settings.values, why), (SHEET.defaults().values, ""))

    def test_kept_settings_write_themselves(self) -> None:
        heard: list[str] = []
        settings, _ = store.keep(self.path, SHEET, heard.append)
        settings.step("music", -2)
        self.assertEqual(heard, ["music"])
        again, why = store.load(self.path, SHEET)
        self.assertEqual((again["music"], why), (50, ""))

    def test_a_damaged_file_is_put_aside(self) -> None:
        self.path.write_text(json.dumps({"sheet": "toy", "version": 1, "values": {"full": 3}}))
        settings, why = store.load(self.path, SHEET)
        self.assertEqual(settings.values, SHEET.defaults().values)
        self.assertIn("damaged", why)
        self.assertTrue(self.path.with_name(store.NAME + ".damaged").exists())


if __name__ == "__main__":
    unittest.main()
