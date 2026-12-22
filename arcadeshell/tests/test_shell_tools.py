"""Tests for what a player carries, a button each, and for variants in groups."""

from __future__ import annotations

import os
import unittest
from typing import Any
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:  # the Qt back end is optional
    QApplication = None  # type: ignore[assignment,misc]
try:
    import flet as ft
except ImportError:  # the Flet back end is optional
    ft = None  # type: ignore[assignment]  # (the tests skip)

from shell_toy import CARRYING, GROUPED, OFFERING, App, Offering, spec

from arcadeshell.groups import GroupPicks
from arcadeshell.offer import WAIT
from arcadeshell.play import Play
from arcadeshell.tools import Tool


class CoreTests(unittest.TestCase):
    def test_a_group_opens_at_its_first_then_where_it_was_left(self) -> None:
        picks = GroupPicks(GROUPED["groups"])
        self.assertEqual(picks.variant_in("classic"), "m", "the one it names")
        self.assertEqual(picks.variant_in("long"), "long", "else the first")
        picks.note("s")
        picks.note("long")
        self.assertEqual(picks.variant_in("classic"), "s")
        self.assertEqual(picks.shown(GROUPED["variants"], "long"), (("long", "The Long One"),))
        self.assertIsNone(picks.of("nonsense"))

    def test_a_games_own_clock_is_its_time_figure_and_its_words_show_once_its_over(self) -> None:
        toy = spec(clock=lambda game: 90 - game.score, over_banner=False,
                   says=lambda game: "Out of time" if game.over else "")  # fmt: skip
        play = Play(toy, seed=1)
        self.assertEqual((toy.time_of(play.game), play.note()), (90, spec().ready))
        play.game.point(1, 1)
        self.assertEqual(toy.time_of(play.game), 88)
        self.assertEqual(spec().time_of(play.game), play.game.seconds, "or how long it's played")
        play.game.end()
        self.assertEqual(play.note(), "Out of time")
        self.assertEqual(Play(spec(clock=None), seed=1).note(), spec().ready)

    def test_a_tool_is_used_only_when_its_carried_and_ready(self) -> None:
        play = Play(spec(**CARRYING), seed=1)
        play.use_tool("bomb")
        self.assertEqual(play.game.score, 1)
        play.set_paused(True)
        self.assertFalse(any(tool.ready for tool in play.tools()), "paused: none is ready")
        play.use_tool("bomb")
        self.assertEqual(play.game.score, 1)
        self.assertTrue(play.resume())
        self.assertFalse(play.resume(), "it's not paused now")
        play.use_tool("bomb")
        play.use_tool("bomb")
        self.assertEqual(play.game.score, 2, "there were only two")
        self.assertEqual(play.use_tool("nonsense"), "")
        self.assertEqual(Play(spec(), seed=1).tools(), (), "a game without any")

    def test_a_choice_waits_a_moment_so_a_touch_meant_for_the_game_picks_nothing(self) -> None:
        play = Play(spec(**OFFERING), seed=1)
        self.assertIsNone(play.offer())
        self.assertFalse(play.choose("point"), "nothing's on offer")
        play.game.point(1, 1)
        offer = play.offer()
        assert offer is not None
        self.assertEqual([choice.name for choice in offer.choices], ["A point", "Nothing"])
        self.assertEqual(play.note(), "", "nothing's written behind it")
        self.assertFalse(play.tools()[0].ready, "nor can what's carried be used")
        play.tick(1 / 60)  # (the first frame it shows)
        play.tick(WAIT / 2)
        self.assertFalse(play.choose("point"), "too soon")
        play.set_paused(True)
        self.assertIsNone(play.offer(), "not while it's paused")
        play.set_paused(False)
        play.tick(WAIT / 2)
        self.assertFalse(play.choose("nonsense"))
        self.assertTrue(play.choose("none"))
        self.assertIsNone(play.offer())
        self.assertTrue(play.tools()[0].ready)
        play.tick(1 / 60)
        play.game.phase = play.game.phase.PLAYING
        play.game.point(1, 1)
        self.assertFalse(play.choosable, "each offer waits its own moment")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class DesktopTests(unittest.TestCase):
    def setUp(self) -> None:
        from arcadeshell.qt.page import GamePage

        self.app = QApplication.instance() or QApplication([])
        self.host = App()
        self.page = GamePage(self.host, lambda: None)
        self.page.resize(800, 600)
        self.page.show()

    def tearDown(self) -> None:
        self.page.closing()
        self.page.close()

    def play(self, **changes: Any) -> None:
        self.page.play(spec(**changes), seed=3)
        self.page.opened()
        self.app.processEvents()

    def test_a_button_or_its_number_uses_what_is_carried(self) -> None:
        self.play(**CARRYING)
        row = self.page.tools
        self.assertTrue(row.isVisible())
        self.assertEqual(row.buttons["bomb"].text(), "Bomb · 2")
        QTest.mouseClick(row.buttons["bomb"], Qt.MouseButton.LeftButton)
        self.assertEqual(row.buttons["bomb"].text(), "Bomb · 1")
        self.assertFalse(self.page.view.paused, "the button leaves the keys with the game")
        QTest.keyClick(self.page.view, Qt.Key.Key_1)
        self.assertFalse(row.buttons["bomb"].isEnabled(), "none left")
        QTest.keyClick(self.page.view, Qt.Key.Key_2)
        self.assertEqual(row.buttons["potion"].property("kind"), "primary", "held up")
        self.assertEqual(self.host.said, ["Held"])
        self.play()
        self.assertFalse(row.isVisible(), "a game that carries nothing has no row")

    def test_groups_are_picked_first_and_show_only_their_own_variants(self) -> None:
        self.play(**GROUPED)
        pickers = self.page.bar.pickers
        assert pickers.group_list is not None and pickers.mode_list is not None
        assert pickers.variant_list is not None
        self.assertEqual(self.page.view.variant, "s.standard")
        self.assertEqual(pickers.variant_list.count(), 2, "Classic's sizes only")
        self.assertEqual(pickers.mode_list.currentText(), "Standard")
        first = self.page.view.game
        pickers.group_list.activated.emit(0)
        pickers.mode_list.activated.emit(0)
        self.assertIs(self.page.view.game, first, "what's on already: play goes on")
        pickers.mode_list.activated.emit(1)
        self.assertEqual(self.page.view.variant, "s.zen")
        pickers.group_list.activated.emit(1)
        self.assertEqual(self.page.view.variant, "long.zen", "the difficulty kept")
        self.assertIsNone(pickers.variant_list, "nothing to pick between")
        assert pickers.group_list is not None
        self.assertEqual(pickers.group_list.currentText(), "The Long Game")
        pickers.group_list.activated.emit(0)
        self.assertEqual(self.page.view.variant, "s.zen", "where it was left")
        self.assertEqual(self.host.remembered["toy"], "s.zen")
        pickers.group_list.activated.emit(2)
        self.assertIsNone(pickers.mode_list, "a group without difficulties")
        self.assertEqual(self.page.view.variant, "dash.zen", "kept for the others")

    def test_groups_picked_elsewhere_have_no_list_but_still_part_the_variants(self) -> None:
        self.play(**GROUPED, lists_groups=False)
        pickers = self.page.bar.pickers
        self.assertIsNone(pickers.group_list)
        assert pickers.variant_list is not None
        self.assertEqual(pickers.variant_list.count(), 2, "Classic's sizes only")
        self.page.pick("dash.zen")
        self.assertIsNone(pickers.group_list, "nor once the pickers are made again")
        self.assertIsNone(pickers.variant_list)
        self.assertIsNone(pickers.mode_list)

    def test_one_held_up_stays_lit_though_it_cannot_be_used_again(self) -> None:
        ward = Tool("ward", "Ward", 0, held=True, ready=False)
        self.play(tools=lambda _game: (ward,), use_tool=lambda _game, key: f"used {key}")
        button = self.page.tools.buttons["ward"]
        self.assertTrue(button.isEnabled())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertEqual(self.host.said, [])

    def test_an_offer_covers_the_play_and_a_button_or_number_picks(self) -> None:
        self.play(**OFFERING)
        view = self.page.view
        self.assertFalse(view.offer.isVisible())
        assert isinstance(view.game, Offering)
        view.game.point(1, 1)
        view.tick(1 / 60)
        self.assertTrue(view.offer.isVisible())
        self.assertEqual(view.offer.geometry(), view.rect())
        self.assertEqual([button.text() for button in view.offer.buttons],
                         ["1  ·  A point\nScores one", "2  ·  Nothing"])  # fmt: skip
        QTest.mouseClick(view.offer.buttons[1], Qt.MouseButton.LeftButton)
        QTest.keyClick(view, Qt.Key.Key_2)
        self.assertTrue(view.offer.isVisible(), "too soon")
        clicks = len(view.game.clicks)
        QTest.mouseClick(view.offer, Qt.MouseButton.LeftButton)
        self.assertEqual(len(view.game.clicks), clicks, "a click beside them isn't the game's")
        view.tick(WAIT)
        QTest.keyClick(view, Qt.Key.Key_5)
        self.assertTrue(view.offer.isVisible(), "there's no fifth")
        QTest.mouseClick(view.offer.buttons[1], Qt.MouseButton.LeftButton)
        self.assertFalse(view.offer.isVisible())
        self.assertFalse(view.paused, "the button leaves the keys with the game")
        self.assertEqual(view.game.picked, ["none"])
        self.page.new_game()
        assert isinstance(view.game, Offering)
        view.game.point(1, 1)
        view.tick(1 / 60)
        view.tick(WAIT)
        QTest.keyClick(view, Qt.Key.Key_1)
        self.assertEqual(view.game.picked, ["point"])
        self.play()
        self.assertFalse(view.offer.isVisible(), "a game that offers nothing")


@unittest.skipIf(ft is None, "Flet isn't installed")
class PhoneTests(unittest.TestCase):
    def screen(self, **changes: Any) -> Any:
        from test_shell_flet import PhoneApp

        from arcadeshell.flet.screen import GameScreen

        self.host = PhoneApp()
        screen = GameScreen(self.host, spec(**changes), seed=2)
        screen.play.width = screen.play.height = 360.0
        screen.redraw()
        return screen

    def test_a_zoomed_game_opens_in_the_middle_though_drawn_before_its_size_is_known(self) -> None:
        from test_shell_flet import PhoneApp

        from arcadeshell.flet.screen import GameScreen

        screen = GameScreen(PhoneApp(), spec(zooms=True), seed=2)
        screen.redraw()  # (a phone draws a frame before it says how big the area is)
        play = screen.play
        play.width, play.height = 360.0, 500.0
        screen.redraw()
        middle = play.fit().to_screen(play.game.width / 2, play.game.height / 2)
        self.assertAlmostEqual(middle[0], 180.0)
        self.assertAlmostEqual(middle[1], 250.0)

    def test_one_held_up_stays_lit_and_one_not_ready_is_faint(self) -> None:
        up = Tool("up", "Up", 0, held=True, ready=False)
        spent = Tool("spent", "Spent", 0, ready=False)
        screen = self.screen(tools=lambda _game: (up, spent), use_tool=lambda _game, _key: "")
        lit, faint = (button.opacity for button in screen.tools.control.controls)
        self.assertEqual(lit, 1.0)
        self.assertLess(faint, 1.0)

    def test_one_tap_uses_what_is_carried_and_a_still_row_sends_nothing(self) -> None:
        from test_shell_flet import check, texts

        screen = self.screen(**CARRYING)
        row = screen.tools
        self.assertTrue(row.control.visible)
        self.assertEqual(texts(row.control), ["2", "Bomb", "1", "Potion"])
        row.control.controls[0].on_click(None)
        self.assertEqual(screen.play.game.score, 1)
        self.assertEqual(texts(row.control)[0], "1")
        self.assertFalse(row.show(screen.play.tools()), "nothing changed")
        row.control.controls[0].on_click(None)
        self.assertIsNone(row.control.controls[0].on_click, "none left")
        row.control.controls[1].on_click(None)
        self.assertEqual(self.host.said, ["Held"])
        check(screen.control)
        self.assertFalse(self.screen().tools.control.visible)

    def test_an_offer_covers_the_play_and_one_tap_picks(self) -> None:
        from test_shell_flet import check, texts

        screen = self.screen(**OFFERING)
        panel = screen.offer
        self.assertFalse(panel.control.visible)
        screen.play.game.point(1, 1)
        screen.frame(1 / 60)
        self.assertTrue(panel.control.visible)
        self.assertEqual(texts(panel.control),
                         ["Pick one", "A point", "Scores one", "Nothing", ""])  # fmt: skip
        check(screen.control)
        self.assertFalse(panel.show(screen.play.offer()), "nothing changed")
        pick = panel.control.content.controls[2].on_click
        pick(None)
        self.assertTrue(panel.control.visible, "too soon")
        screen.frame(WAIT)
        pick(None)
        self.assertFalse(panel.control.visible)
        self.assertEqual(screen.play.game.picked, ["none"])

    def test_a_tap_or_a_hold_on_a_paused_game_only_resumes_it(self) -> None:
        screen = self.screen()
        touch = mock.Mock(local_position=mock.Mock(x=180.0, y=180.0))
        screen.play.tap(180, 180)
        for press in (screen._tapped, screen._held):
            screen.toggle_pause()
            self.assertEqual(screen.play.note(), "Paused · tap to resume")
            press(touch)
            self.assertFalse(screen.play.paused)
            self.assertEqual(screen.play.game.score, 2, "the touch did nothing more")
        halves = self.screen(halves=True)
        halves.play.tap(180, 180)
        halves.toggle_pause()
        halves.halves[1].on_pan_down(None)
        self.assertEqual((halves.play.paused, halves.play.game.score), (False, 2))

    def test_groups_are_picked_first_and_show_only_their_own_variants(self) -> None:
        from test_shell_flet import check

        screen = self.screen(**GROUPED)
        self.assertEqual((screen.groups.value, screen.modes.value), ("classic", "standard"))
        self.assertEqual([key for key, _name in screen.variants.choices], ["s", "m"])
        first = screen.play.game
        screen.modes.control.items[0].on_click(None)
        self.assertIs(screen.play.game, first, "what's on already: play goes on")
        screen.modes.control.items[1].on_click(None)
        self.assertEqual(screen.play.variant, "s.zen")
        screen.groups.control.items[1].on_click(None)
        self.assertEqual(screen.play.variant, "long.zen")
        self.assertFalse(screen.variants.control.visible, "nothing to pick between")
        screen.groups.control.items[0].on_click(None)
        self.assertEqual(screen.play.variant, "s.zen", "where it was left")
        screen.groups.control.items[2].on_click(None)
        self.assertFalse(screen.modes.control.visible, "a group without difficulties")
        screen.groups.control.items[0].on_click(None)
        self.assertTrue(screen.modes.control.visible)
        self.assertEqual(screen.modes.value, "zen")
        check(screen.control)

    def test_groups_picked_elsewhere_have_no_list_but_still_part_the_variants(self) -> None:
        from test_shell_flet import check

        screen = self.screen(**GROUPED, lists_groups=False)
        self.assertIsNone(screen.groups)
        self.assertEqual([key for key, _name in screen.variants.choices], ["s", "m"])
        screen.pick_variant("dash")
        self.assertFalse(screen.variants.control.visible, "nothing to pick between")
        self.assertFalse(screen.modes.control.visible, "a group without difficulties")
        check(screen.control)

    def test_a_list_with_nothing_to_pick_is_hidden_from_the_start(self) -> None:
        from arcadeshell.flet.picklist import PickList

        listed = PickList("Difficulty", App().colours, lambda _key: None)
        self.assertFalse(listed.control.visible)
        self.assertFalse(listed.show((), ""), "no mode, and a mode whose key is nothing")
        self.assertFalse(listed.control.visible)

    def test_a_shut_variant_has_a_lock_in_its_groups_list(self) -> None:
        screen = self.screen(**GROUPED, shut=lambda game: game.variant.startswith("m"))
        self.assertEqual([item.icon for item in screen.variants.control.items],
                         [None, ft.Icons.LOCK_OUTLINE])  # fmt: skip


if __name__ == "__main__":
    unittest.main()
