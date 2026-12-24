"""Tests for the desktop's game view and page (Qt, offscreen)."""

from __future__ import annotations

import dataclasses
import os
import unittest
from typing import Any
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:  # the Qt back end is optional
    QApplication = None  # type: ignore[assignment,misc]

from shell_toy import App, BigToy, Draggable, spec

from arcadekit.core import Control


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtTests(unittest.TestCase):
    def setUp(self) -> None:
        from arcadeshell.qt.page import GamePage

        self.app = QApplication.instance() or QApplication([])
        self.host = App(remembered={"toy": "hard"}, best=7)
        self.left: list[bool] = []
        self.page = GamePage(self.host, lambda: self.left.append(True), "‹ Home")
        self.page.resize(800, 600)
        self.page.show()
        self.page.play(spec(), seed=3)
        self.page.opened()
        self.app.processEvents()
        self.view = self.page.view

    def tearDown(self) -> None:
        self.page.closing()
        self.page.close()

    def key(self, key: Qt.Key) -> None:
        QTest.keyClick(self.view, key)

    def test_the_page_shows_the_game_at_the_variant_last_picked(self) -> None:
        self.assertEqual(self.page.title.text(), "* Toy")
        self.assertEqual(self.page.back.text(), "‹ Home")
        self.assertIn("Right scores", self.page.controls.text())
        self.assertEqual(self.view.variant, "hard")
        self.assertTrue(self.page.bar.variant_buttons["hard"].isChecked())
        self.assertEqual(self.view.player, 1, "the app's player")
        self.assertEqual(self.page.bar.best.text(), "7", "the app's record")

    def test_live_keys_are_asked_at_each_key_and_the_cursor_can_hide(self) -> None:
        keys = {"D": Control.RIGHT}
        self.page.play(spec(live_keys=lambda: keys, hides_cursor=True), seed=3)
        self.app.processEvents()
        self.assertEqual(self.view.cursor().shape(), Qt.CursorShape.BlankCursor)
        self.key(Qt.Key.Key_Right)
        self.assertEqual(self.view.game.score, 0, "not bound now")  # type: ignore[union-attr]
        self.key(Qt.Key.Key_D)
        self.assertEqual(self.view.game.score, 1)  # type: ignore[union-attr]
        keys.clear()
        keys.update({"L": Control.RIGHT, "Nonsense": Control.RIGHT})
        self.key(Qt.Key.Key_D)
        self.key(Qt.Key.Key_L)
        self.assertEqual(self.view.game.score, 2, "rebound")  # type: ignore[union-attr]
        self.page.play(spec(), seed=3)
        self.assertNotEqual(self.view.cursor().shape(), Qt.CursorShape.BlankCursor)

    def test_keys_play_space_pauses_and_enter_plays_again_once_over(self) -> None:
        self.key(Qt.Key.Key_Right)
        self.assertEqual(self.view.game.score, 1)  # type: ignore[union-attr]
        self.key(Qt.Key.Key_Space)
        self.assertTrue(self.view.paused)
        self.assertIn("Paused", self.view.note())
        self.key(Qt.Key.Key_Right)  # a game key carries on
        self.assertFalse(self.view.paused)
        self.key(Qt.Key.Key_Right)
        self.view.tick(0.1)
        self.assertTrue(self.view.game.over)  # type: ignore[union-attr]
        first = self.view.game
        self.key(Qt.Key.Key_Return)
        self.assertIsNot(self.view.game, first, "a new game")

    def test_a_finished_game_goes_to_the_app_and_moves_the_record(self) -> None:
        for _ in range(3):
            self.key(Qt.Key.Key_Right)
        self.view.tick(0.1)
        self.assertEqual(self.host.kept, [("toy", 3, "hard")])
        self.assertIn("Scored 3", self.host.said)
        best = self.page.records.best
        self.assertEqual(best.score if best is not None else 0, 7)
        self.host.best = 0
        self.page.read_records()
        self.assertEqual(self.page.record_text(), "3", "the game on screen counts")

    def test_a_win_shows_the_records_with_the_new_game_marked(self) -> None:
        for _ in range(3):
            self.key(Qt.Key.Key_Right)
        self.view.tick(0.1)
        dialog = self.page.standings
        assert dialog is not None
        self.assertTrue(dialog.isVisible())
        self.assertEqual(dialog.heading.text(), "Won! Your 2nd best")
        items = [dialog.grid.itemAt(n) for n in range(dialog.grid.count())]
        cells = [item.widget() for item in items if item is not None]
        shown = [cell.text() for cell in cells if isinstance(cell, QLabel)]
        self.assertEqual(shown[:2] + shown[3:5], ["1st", "7", "✦ 2nd", "3"])
        self.assertTrue(cells[3].font().bold(), "the new game stands out")  # type: ignore[union-attr]
        assert dialog.variants is not None
        dialog.variants.setCurrentIndex(dialog.variants.findData("easy"))
        self.assertEqual(self.host.asked[-1], "easy", "another variant's board, a pick away")
        self.assertEqual(dialog.heading.text(), "Your top 10")
        dialog.variants.setCurrentIndex(dialog.variants.findData("hard"))
        self.assertEqual(dialog.heading.text(), "Won! Your 2nd best", "back to the game played")
        first = self.view.game
        dialog.play_again.click()
        self.assertFalse(dialog.isVisible())
        self.assertIsNot(self.view.game, first, "Play again starts a new game")

    def test_a_game_that_neither_wins_nor_places_shows_no_records(self) -> None:
        self.host.best = 7
        self.page.play(spec(timed=True), seed=3)
        self.view.game.end()  # type: ignore[union-attr]  # (a loss: no win, no time)
        self.view.tick(0.1)
        self.assertIsNone(self.page.standings)

    def test_a_game_that_sums_itself_up_opens_no_records_but_keeps_them(self) -> None:
        self.page.play(spec(pops_records=False), seed=3)
        for _ in range(3):
            self.key(Qt.Key.Key_Right)
        self.view.tick(0.1)
        self.assertTrue(self.view.game.won)  # type: ignore[union-attr]
        self.assertIsNone(self.page.standings)
        self.assertEqual(len(self.host.kept), 1)

    def test_each_prize_earned_goes_to_the_app_once(self) -> None:
        self.key(Qt.Key.Key_Right)
        self.key(Qt.Key.Key_Right)  # two points: a prize
        self.view.tick(0.02)
        self.view.tick(0.02)
        self.assertEqual(self.host.prizes, 1)
        self.assertIn("A prize (1)", self.host.said)

    def test_a_prize_the_app_couldnt_keep_is_tried_again(self) -> None:
        self.host.refuse_prizes = True
        self.key(Qt.Key.Key_Right)
        self.key(Qt.Key.Key_Right)
        self.view.tick(0.02)
        self.host.refuse_prizes = False
        self.view.tick(0.02)
        self.assertEqual(self.host.prizes, 1)

    def test_picking_a_variant_starts_a_new_game_and_is_remembered(self) -> None:
        self.page.bar.variant_buttons["easy"].click()
        self.assertEqual(self.view.variant, "easy")
        self.assertEqual(self.host.remembered["toy"], "easy")

    def test_new_game_pause_and_esc(self) -> None:
        self.key(Qt.Key.Key_Right)
        first = self.view.game
        self.page.bar.again.click()
        self.assertIsNot(self.view.game, first)
        self.key(Qt.Key.Key_Right)
        self.page.bar.pause.click()
        self.assertEqual(self.page.bar.pause.text(), "Resume")
        self.assertEqual(self.page.bar.again.text(), "New game")
        self.page.play(dataclasses.replace(spec(), new_label="New run"), seed=3)
        self.assertEqual(self.page.bar.again.text(), "New run", "the spec's own label")
        QTest.keyClick(self.page, Qt.Key.Key_Escape)
        self.assertEqual(self.left, [True])

    def test_a_spec_s_own_pause_key_esc_pauses_and_goes_back_only_from_a_game_not_under_way(
        self,
    ) -> None:
        self.page.play(spec(pause_key="Escape"), seed=3)
        self.assertIn("Esc pauses", self.page.controls.text())
        self.assertNotIn("Esc goes back", self.page.controls.text())
        self.assertEqual(self.page.bar.pause.toolTip(), "Pause or carry on (Esc)")
        self.key(Qt.Key.Key_Escape)
        self.assertEqual(self.left, [True], "waiting to start: Esc goes back")
        self.key(Qt.Key.Key_Right)
        self.key(Qt.Key.Key_Escape)
        self.assertTrue(self.view.paused)
        self.assertEqual(self.view.note(), "Paused · click to resume")
        self.assertEqual(self.left, [True], "paused, not gone back")
        self.key(Qt.Key.Key_Space)
        self.assertTrue(self.view.paused, "Space pauses no more")
        self.key(Qt.Key.Key_Escape)
        self.assertFalse(self.view.paused)
        self.assertEqual(self.left, [True])

    def test_the_pause_button_pressed_with_the_mouse_stays_paused(self) -> None:
        self.page.activateWindow()
        self.view.setFocus()
        self.key(Qt.Key.Key_Right)
        QTest.mouseClick(self.page.bar.pause, Qt.MouseButton.LeftButton)
        self.assertTrue(self.view.paused, "paused, not paused and carried on in one click")
        self.assertTrue(self.view.hasFocus(), "the keys still reach the game: Space carries on")
        QTest.mouseClick(self.page.bar.pause, Qt.MouseButton.LeftButton)
        self.assertFalse(self.view.paused)

    def test_a_click_reaches_the_game_and_a_paused_one_carries_on(self) -> None:
        middle = self.view.rect().center()
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, pos=middle)
        self.assertEqual(self.view.game.score, 2)  # type: ignore[union-attr]
        self.view.set_paused(True)
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, pos=middle)
        self.assertFalse(self.view.paused)
        self.assertEqual(self.view.game.score, 2, "that click only carried on")  # type: ignore[union-attr]

    def test_the_mouse_button_holds_a_control_aimed_where_it_was_pressed(self) -> None:
        self.page.play(spec(mouse_button=Control.ACTION, follows_mouse=True), seed=3)
        self.app.processEvents()
        view = self.page.view
        middle = view.rect().center()
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=middle)
        game = view.game
        assert game is not None
        self.assertTrue(game.held(Control.ACTION))
        self.assertIsNotNone(game.pointer, "aimed where it was pressed")
        self.assertEqual(game.score, 0, "held, not clicked")
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=middle)
        self.assertFalse(game.held(Control.ACTION))

    def test_the_keys_may_name_the_mouse_s_other_buttons_held_as_keys_are(self) -> None:
        keys = {"Right click": Control.BOOST, "Space": Control.ALT}
        for named in (spec(keys=keys), spec(live_keys=lambda: keys)):
            self.page.play(named, seed=3)
            self.app.processEvents()
            view = self.page.view
            game = view.game
            assert game is not None
            middle = view.rect().center()
            QTest.mousePress(view, Qt.MouseButton.RightButton, pos=middle)
            self.assertTrue(game.held(Control.BOOST))
            self.assertIsNotNone(game.pointer, "aimed where it was pressed")
            self.assertEqual(self.alts(), [], "held, not clicked")
            QTest.mouseRelease(view, Qt.MouseButton.RightButton, pos=middle)
            self.assertFalse(game.held(Control.BOOST))
            QTest.mouseClick(view, Qt.MouseButton.MiddleButton, pos=middle)
            self.assertEqual(len(self.alts()), 1, "one they don't name still clicks")

    def test_a_button_bound_anew_while_held_lets_go_of_what_it_held(self) -> None:
        keys = {"Right click": Control.BOOST}
        self.page.play(spec(live_keys=lambda: keys), seed=3)
        self.app.processEvents()
        view = self.page.view
        game = view.game
        assert game is not None
        middle = view.rect().center()
        QTest.mousePress(view, Qt.MouseButton.RightButton, pos=middle)
        keys["Right click"] = Control.DASH
        QTest.mouseRelease(view, Qt.MouseButton.RightButton, pos=middle)
        self.assertFalse(game.held(Control.BOOST))

    def flagging(self) -> None:
        self.page.play(spec(tap_flags=True), seed=3)
        self.app.processEvents()

    def alts(self) -> list[bool]:
        return [alt for _x, _y, alt in self.view.game.clicks]  # type: ignore[union-attr]

    def test_where_taps_flag_a_click_flags_as_a_tap_does(self) -> None:
        self.flagging()
        middle = self.view.rect().center()
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, pos=middle)
        self.assertEqual(self.alts(), [True], "the first button, as the phone's tap")
        self.flagging()
        QTest.mouseClick(self.view, Qt.MouseButton.RightButton, pos=middle)
        self.assertEqual(self.alts(), [True], "the second button flags too")

    def test_where_taps_flag_a_held_click_uncovers_as_a_held_tap_does(self) -> None:
        from arcadeshell.qt.view import HOLD_MS

        self.flagging()
        middle = self.view.rect().center()
        QTest.mousePress(self.view, Qt.MouseButton.LeftButton, pos=middle)
        self.assertEqual(self.alts(), [], "nothing yet: it may be a click or a hold")
        QTest.qWait(HOLD_MS + 150)
        self.assertEqual(self.alts(), [False], "held long enough: uncovered, still pressed")
        QTest.mouseRelease(self.view, Qt.MouseButton.LeftButton, pos=middle)
        self.assertEqual(self.alts(), [False], "letting go after a hold adds nothing")

    def test_a_double_click_once_over_plays_again(self) -> None:
        middle = self.view.rect().center()
        first = self.view.game
        QTest.mouseDClick(self.view, Qt.MouseButton.LeftButton, pos=middle)
        self.assertIs(self.view.game, first, "while playing, a double click is a click")
        self.assertGreater(first.score, 0, "it reached the game")  # type: ignore[union-attr]
        for _ in range(3):
            self.key(Qt.Key.Key_Right)
        self.assertTrue(first.over)  # type: ignore[union-attr]
        QTest.mouseDClick(self.view, Qt.MouseButton.LeftButton, pos=middle)
        self.assertIsNot(self.view.game, first, "over: a double click starts a new game")
        self.assertEqual(self.view.variant, "hard", "at the same variant")
        self.assertEqual(self.view.game.score, 0)  # type: ignore[union-attr]

    def looking(self, **changes: Any) -> None:
        self.page.play(spec(look=lambda game: game.score, **changes), seed=3)
        self.app.processEvents()

    def test_a_game_that_says_how_it_looks_is_painted_only_when_that_changes(self) -> None:
        self.looking(timed=True)
        self.key(Qt.Key.Key_Up)  # (starts it: its clock runs)
        self.view.repaint()
        with mock.patch.object(self.view, "update") as update:
            for _ in range(5):
                self.view.tick(0.1)
            self.assertEqual(update.call_count, 0, "the clock alone paints nothing")
            self.view.play.tap_control(Control.RIGHT)  # type: ignore[union-attr]
            self.view.tick(0.1)
            self.assertEqual(update.call_count, 1)

    def zoomed(self, *, tap_flags: bool = True) -> None:
        def overview(sketch: Any, game: Any, seen: tuple[float, float, float, float]) -> None:
            sketch.box(*seen, line="#000000")

        self.looking(zooms=True, overview=overview, tap_flags=tap_flags, make=BigToy)
        view = self.view
        view.play.zoom(8.0, 0, 0)  # type: ignore[union-attr]
        view.repaint()

    def test_the_wheel_zooms_and_a_drag_moves_without_clicking(self) -> None:
        self.zoomed()
        play = self.view.play
        assert play is not None and play.camera is not None
        middle = self.view.rect().center()
        top = play.camera.top
        QTest.mousePress(self.view, Qt.MouseButton.LeftButton, pos=middle)
        QTest.mouseMove(self.view, middle + QPoint(0, -40))
        QTest.mouseRelease(self.view, Qt.MouseButton.LeftButton, pos=middle + QPoint(0, -40))
        self.assertLess(play.camera.top, top, "dragged up")
        self.assertEqual(self.alts(), [], "a drag isn't a click")
        scale = play.camera.scale
        wheel = QWheelEvent(QPointF(middle), QPointF(middle), QPoint(), QPoint(0, -240),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.NoScrollPhase, False)  # fmt: skip
        self.app.sendEvent(self.view, wheel)
        self.assertLess(play.camera.scale, scale, "scrolled down: zoomed out")

    def test_without_flagging_taps_a_click_counts_once_let_go_and_a_drag_never(self) -> None:
        self.zoomed(tap_flags=False)
        middle, left = self.view.rect().center(), Qt.MouseButton.LeftButton
        QTest.mousePress(self.view, left, pos=middle)
        self.assertEqual(self.alts(), [], "it may be a drag")
        QTest.mouseMove(self.view, middle + QPoint(0, -40))
        QTest.mouseRelease(self.view, left, pos=middle + QPoint(0, -40))
        self.assertEqual(self.alts(), [], "it was one")
        QTest.mouseClick(self.view, left, pos=middle)
        QTest.mouseClick(self.view, Qt.MouseButton.RightButton, pos=middle)
        self.assertEqual(self.alts(), [False, True])

    def test_a_click_that_slips_a_little_is_still_a_click(self) -> None:
        self.zoomed()
        play = self.view.play
        assert play is not None and play.camera is not None
        middle = self.view.rect().center()
        left, top = play.camera.left, play.camera.top
        QTest.mousePress(self.view, Qt.MouseButton.LeftButton, pos=middle)
        QTest.mouseMove(self.view, middle + QPoint(7, 7))  # (10 px: a hand on a mouse)
        QTest.mouseRelease(self.view, Qt.MouseButton.LeftButton, pos=middle + QPoint(7, 7))
        self.assertEqual((play.camera.left, play.camera.top), (left, top), "not moved")
        self.assertEqual(len(self.alts()), 1, "clicked")

    def test_a_press_that_moves_drags_things_and_one_that_doesnt_clicks(self) -> None:
        self.page.play(spec(make=Draggable, drags=True), seed=3)
        self.app.processEvents()
        game, left = self.view.game, Qt.MouseButton.LeftButton
        assert isinstance(game, Draggable)
        middle, fit = self.view.rect().center(), self.view.fit()
        to = middle + QPoint(round(3 * fit.scale), 0)
        QTest.mousePress(self.view, left, pos=middle)
        QTest.mouseMove(self.view, middle + QPoint(2, 0))
        self.assertEqual(game.drags, [], "a hand slips a little")
        QTest.mouseMove(self.view, to)
        QTest.mouseRelease(self.view, left, pos=to)
        self.assertEqual(game.drags, ["grabbed 5 5", "dropped 8 5"])
        self.assertAlmostEqual(game.aims[-1][0], 8, places=1)
        self.assertEqual(game.clicks, [], "a drag isn't a click")
        QTest.mouseClick(self.view, left, pos=middle)
        self.assertEqual(len(game.clicks), 1)

    def test_a_drag_is_let_go_if_play_pauses_midway(self) -> None:
        self.page.play(spec(make=Draggable, drags=True), seed=3)
        self.app.processEvents()
        game, left = self.view.game, Qt.MouseButton.LeftButton
        assert isinstance(game, Draggable)
        middle = self.view.rect().center()
        QTest.mousePress(self.view, left, pos=middle)
        QTest.mouseMove(self.view, middle + QPoint(40, 0))
        self.view.set_paused(True)
        QTest.mouseRelease(self.view, left, pos=middle + QPoint(40, 0))
        self.assertEqual(game.drags, ["grabbed 5 5", "lost"])
        self.assertEqual(game.clicks, [])

    def test_centred_notes_sit_in_the_middle_of_the_view(self) -> None:
        self.looking(zooms=True, make=BigToy, says=lambda _game: "News", centred_notes=True)
        self.view.play.zoom(8.0, 0, 0)  # type: ignore[union-attr]
        self.assertAlmostEqual(self.view.banner_top(40) + 20, self.view.height() / 2, delta=1)
        self.looking(zooms=True, make=BigToy, says=lambda _game: "News")
        self.view.play.zoom(8.0, 0, 0)  # type: ignore[union-attr]
        self.assertLess(self.view.banner_top(40) + 20, self.view.height() / 4, "near the top")

    def test_m_opens_the_map_a_click_goes_there_and_esc_only_closes_it(self) -> None:
        self.zoomed()
        play = self.view.play
        assert play is not None
        self.assertTrue(self.page.bar.map.isVisible())
        self.key(Qt.Key.Key_M)
        self.assertTrue(play.mapping)
        self.assertEqual(self.page.bar.map.text(), "Back to play")
        self.view.repaint()
        self.key(Qt.Key.Key_Escape)
        self.assertFalse(play.mapping)
        self.assertEqual(self.left, [], "Esc closed the map, not the page")
        self.page.bar.map.click()
        self.assertTrue(play.mapping)
        QTest.mouseClick(self.view, Qt.MouseButton.LeftButton, pos=self.view.rect().center())
        self.assertFalse(play.mapping, "the click went there")
        self.assertEqual(self.alts(), [], "and not to the game")

    def test_modes_a_list_of_many_variants_and_a_figure_of_the_games_own(self) -> None:
        modes = (("standard", "Standard"), ("zen", "Zen"), ("", "Hardcore"))
        sizes = tuple((f"s{n}", f"Size {n}") for n in range(7))
        self.host.remembered["toy"] = "s3"
        toy = spec(variants=sizes, modes=modes, status_caption="LIVES",
                   status=lambda game: f"{5 - game.score}/5")  # fmt: skip
        self.page.play(toy, seed=3)
        bar = self.page.bar
        assert bar.variant_list is not None
        self.assertEqual(bar.variant_list.currentData(), "s3")
        self.assertTrue(bar.mode_buttons[""].isChecked(), "the old key: Hardcore")
        self.assertEqual((bar.status_caption.text(), bar.status.text()), ("LIVES", "5/5"))
        bar.mode_buttons["zen"].click()
        self.assertEqual(self.view.variant, "s3.zen")
        bar.variant_list.activated.emit(5)
        self.assertEqual(self.view.variant, "s5.zen")
        self.assertEqual(self.host.remembered["toy"], "s5.zen")
        self.assertTrue(bar.mode_buttons["zen"].isChecked())
        self.page.play(spec(), seed=3)
        self.assertIsNone(bar.variant_list)
        self.assertFalse(bar.status.isVisibleTo(bar) or bar.map.isVisibleTo(bar))

    def test_a_variant_that_wont_open_has_a_lock_by_its_name(self) -> None:
        sizes = tuple((f"s{n}", f"Size {n}") for n in range(7))
        shut = {"s5", "s6"}
        toy = spec(variants=sizes, shut=lambda game: game.variant in shut)
        self.page.play(toy, seed=3)
        bar = self.page.bar
        assert bar.variant_list is not None
        names = [bar.variant_list.itemText(i) for i in range(bar.variant_list.count())]
        self.assertEqual(names[4:], ["Size 4", "Size 5 \N{LOCK}", "Size 6 \N{LOCK}"])
        shut.discard("s5")  # (won the size before: it opens)
        self.page.new_game()
        self.assertEqual(bar.variant_list.itemText(5), "Size 5", "a new game asks again")
        self.assertEqual(bar.variant_list.itemData(5), "s5", "the key as it was")

    def test_it_draws(self) -> None:
        image = self.view.grab()
        self.assertFalse(image.isNull())

    def test_a_key_name_qt_doesnt_know_is_refused(self) -> None:
        from arcadeshell.qt.keys import qt_key

        self.assertEqual(qt_key("Slash"), Qt.Key.Key_Slash)
        with self.assertRaises(KeyError):
            qt_key("Nonsense")


if __name__ == "__main__":
    unittest.main()
