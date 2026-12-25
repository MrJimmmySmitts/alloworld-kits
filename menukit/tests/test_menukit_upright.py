"""Tests for menukit's screens on an upright stage: a phone's, narrow and tall."""

from __future__ import annotations

import itertools
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from menukit.flow import Flow
from menukit.look import SUBTITLE, set_heading, wrapped
from menukit.menu import Item, Menu
from menukit.options import OptionsScreen
from menukit.reading import LINE, NEXT, Reading
from menukit.screen import Back, Box, Quit, Stage
from settingskit.options import Toggle
from settingskit.sheet import Sheet
from sketchkit.sketch import XY

sys.path.insert(0, str(Path(__file__).parent))
from menu_sketches import THEME

PHONES = ((448.0, 960.0), (360.0, 600.0), (320.0, 480.0), (412.0, 915.0))
TOUCHABLE = 38.0  # of the phone's own units: how tall a button is, at the least


def menu(count: int = 6) -> Menu:
    return Menu("Magical Locks", tuple(Item(f"Button {n}", Quit) for n in range(count)))


class StageTests(unittest.TestCase):
    def test_a_wide_window_has_the_stage_it_always_had(self) -> None:
        for window in ((1600.0, 900.0), (500.0, 500.0), (0.0, 0.0), (0.0, 100.0), (997.0, 448.0)):
            self.assertEqual(Stage.shaped(*window), Stage())

    def test_an_upright_one_is_narrow_and_fills_the_window(self) -> None:
        stage = Stage.shaped(448.0, 960.0)
        self.assertTrue(stage.upright)
        self.assertEqual(stage.width, 760.0)
        self.assertAlmostEqual(stage.height / stage.width, 960 / 448)
        self.assertEqual(Stage.shaped(800.0, 1280.0).width, 1000.0, "a tablet's is wider")
        self.assertEqual(Stage.shaped(500.0, 510.0).height, 760.0 * 1.5, "never squat")

    def test_only_a_flow_that_turns_takes_its_window_s_shape(self) -> None:
        still, turns = Flow(menu()), Flow(menu(), turns=True)
        for flow in (still, turns):
            flow.fit_to(448.0, 960.0)
        self.assertEqual(still.stage, Stage())
        self.assertTrue(turns.stage.upright)
        turns.fit_to(960.0, 448.0)
        self.assertEqual(turns.stage, Stage(), "turned back on its side")

    def test_the_phone_s_view_turns_it_and_taps_land_on_what_s_drawn(self) -> None:
        try:
            from menukit.flet.view import FlowView
        except ImportError:
            self.skipTest("Flet isn't installed")
        shown = FlowView(Flow(menu(), turns=True), THEME)
        shown._resized(SimpleNamespace(width=448, height=960))  # type: ignore[arg-type]
        stage = shown.flow.stage
        self.assertTrue(stage.upright)
        box = menu().boxes(stage)[3]
        x, y = shown.fit().to_screen(box.centre.x, box.centre.y)
        tap = SimpleNamespace(local_position=SimpleNamespace(x=x, y=y))
        shown._tapped(tap)  # type: ignore[arg-type]
        self.assertTrue(shown.done)


class UprightTests(unittest.TestCase):
    def on_stage(self, boxes: list[Box], stage: Stage, dp: float) -> None:
        """Check ``boxes`` are on the stage, apart, and big enough to touch."""
        for box in boxes:
            self.assertGreaterEqual(box.x, 0)
            self.assertLessEqual(box.right, stage.width)
            self.assertLessEqual(box.bottom, stage.height)
            self.assertGreaterEqual(box.height * dp, TOUCHABLE)
        for above, below in itertools.pairwise(boxes):
            self.assertLess(above.bottom, below.y)

    def test_buttons_and_rows_fit_and_are_big_enough_to_touch(self) -> None:
        settings = Sheet("toy", (Toggle("full", "Full"), Toggle("on", "On"))).defaults()
        for width, height in PHONES:
            with self.subTest(phone=(width, height)):
                stage = Stage.shaped(width, height)
                dp = min(width / stage.width, height / stage.height)
                self.on_stage(OptionsScreen("S", settings).boxes(stage), stage, dp)
                self.on_stage(menu(4).boxes(stage), stage, dp)

    def test_long_words_take_more_lines_not_a_smaller_size(self) -> None:
        stage = Stage.shaped(448.0, 960.0)
        over, under = set_heading(stage, "What would you like to play?", "Said " * 14, 300.0)
        assert under is not None
        self.assertEqual([line for line, _y in over.lines], ["What would you", "like to play?"])
        self.assertGreater(len(under.lines), 1)
        self.assertEqual(under.size, SUBTITLE)
        self.assertGreater(under.lines[0][1], over.foot)
        wide, _none = set_heading(Stage(), "What would you like to play?", "", 180.0)
        self.assertEqual(len(wide.lines), 1)

    def test_wrapping_keeps_every_word_and_leaves_none_alone(self) -> None:
        words = "A run against the clock, with upgrades to pick"
        lines = wrapped(words, 28.0, 684.0)
        self.assertEqual(" ".join(lines), words)
        self.assertEqual(lines, ("A run against the clock,", "with upgrades to pick"))
        self.assertEqual(wrapped("Unbreakably-long-word", 28.0, 40.0), ("Unbreakably-long-word",))
        self.assertEqual(wrapped("", 28.0, 40.0), ("",))


class PagesTests(unittest.TestCase):
    def shown(self, page: Reading, stage: Stage) -> list[str]:
        lines, size = page.set_lines(stage)
        self.assertEqual(size, LINE, "never smaller")
        self.assertLess(lines[-1][1], page.button(stage).y)
        return [line for line, _y in lines]

    def test_what_doesn_t_fit_goes_on_to_another_page(self) -> None:
        said = [f"Relic {n}: still to be written, and too long for one line" for n in range(40)]
        for phone in PHONES:
            with self.subTest(phone=phone):
                page, stage = Reading("Relics", said), Stage.shaped(*phone)
                first = self.shown(page, stage)
                read = list(first)
                for _ in range(page.page_count - 1):
                    following = page.buttons(stage)[1]
                    self.assertEqual(following.item.label, NEXT)
                    page.key("Right")
                    read += self.shown(page, stage)
                self.assertGreater(page.page_count, 1)
                self.assertEqual(" ".join(read), " ".join(said), "all of it, once, in order")
                page.key("Right")
                self.assertEqual(self.shown(page, stage), first, "then round to the first")

    def test_the_next_page_s_button_turns_it_and_back_goes_back(self) -> None:
        page, stage = Reading("Relics", [f"Relic {n}" for n in range(60)]), Stage.shaped(448, 960)
        page.layout(stage)
        foot = page.button(stage)
        self.assertIsNone(page.press(XY(foot.x + foot.width * 0.75, foot.centre_y), stage))
        self.assertEqual(page.page, 1)
        self.assertEqual(page.press(XY(foot.x + foot.width * 0.25, foot.centre_y), stage), Back())

    def test_a_short_one_has_only_back_and_a_wide_stage_one_page(self) -> None:
        stage = Stage.shaped(448.0, 960.0)
        short = Reading("Locks", ["One"], subtitle="Said")
        self.shown(short, stage)
        self.assertEqual(len(short.buttons(stage)), 1)
        self.assertEqual(short.press(short.button(stage).centre, stage), Back())
        long = Reading("Relics", [f"Relic {n}" for n in range(60)])
        lines, _size = long.set_lines(Stage())
        self.assertEqual((len(lines), long.page_count), (60, 1))


if __name__ == "__main__":
    unittest.main()
