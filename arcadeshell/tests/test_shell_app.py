"""Tests for a game as an app of its own: the desktop's window and ``main``, and the phone's."""

from __future__ import annotations

import os
import tempfile
import unittest
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QMessageBox
except ImportError:  # the Qt back end is optional
    QApplication = None  # type: ignore[assignment,misc]

try:
    import flet as ft
except ImportError:  # the Flet back end is optional
    ft = None  # type: ignore[assignment]

from app_toy import DARK, LIGHT, PAUSED_APP, SAVES, TITLED_APP, TITLES, TOY_APP, ToyKeeper

NIGHT = replace(
    DARK, bg="#0B0714", surface="#150D26", field="#21143A", border="#3A2A5C", text="#EFE8FF",
    primary="#A974FF", primary_soft="#2C1655",
)  # fmt: skip
DAY = replace(
    DARK, bg="#FAF8FF", surface="#FFFFFF", field="#F1ECFB", border="#D5C9EE", text="#1A1426",
    primary="#5418C2", primary_soft="#E8DCFC",
)  # fmt: skip


def end_game(game: Any) -> None:
    game.start()
    game.score = 3
    game.end()


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class StyleTests(unittest.TestCase):
    """The theme's own colours are behind its text, whatever the computer's light or dark mode.

    (The first tester's report: near-white words on Windows' pale grey drop-downs.)
    """

    def setUp(self) -> None:
        self.qt = QApplication.instance() or QApplication([])

    def behind(self, widget: Any) -> str:
        """Return the colour most of ``widget`` is drawn in: what its words are on."""
        image = widget.grab().toImage()
        across, down = range(image.width()), range(image.height())
        found = Counter(image.pixelColor(x, y).name().upper() for x in across for y in down)
        return found.most_common(1)[0][0]

    def test_drop_downs_their_lists_and_dialogs_wear_the_theme(self) -> None:
        from PySide6.QtGui import QColor, QPalette
        from PySide6.QtWidgets import QDialog, QWidget

        from arcadeshell.qt import drop_down
        from arcadeshell.qt.app import stylesheet
        from arcadeshell.qt.drop_down import DropDown

        self.addCleanup(QApplication.setPalette, QPalette(QApplication.palette()))
        for theme, system in ((NIGHT, "#F0F0F0"), (DAY, "#202020")):  # (each the wrong way round)
            QApplication.setPalette(QPalette(QColor(system)))
            window = QWidget()
            window.setStyleSheet(stylesheet(theme, "toybox"))
            listed, dialog = DropDown(window), QDialog(window)
            listed.addItems(["Classic", "The Vault", "The Hourglass"])
            listed.resize(240, 40)
            window.show()
            listed.showPopup()
            self.addCleanup(window.close)
            with self.subTest(theme=theme.text):
                self.assertEqual(self.behind(listed), theme.field)
                self.assertEqual(self.behind(listed.view()), theme.surface)
                self.assertEqual(self.behind(dialog), theme.surface)
                drawn = listed.grab().toImage()
                x, y = drawn.width() - drop_down.ARROW_IN, drawn.height() // 2
                arrow = {drawn.pixelColor(x, y + down).name().upper() for down in range(-4, 5)}
                self.assertGreater(len(arrow), 1, "an arrow, to show there's a list")
        self.assertFalse(
            DropDown().property("ownArrow"), "the system's, in an app that styles none"
        )


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class WindowTests(unittest.TestCase):
    def setUp(self) -> None:
        from arcadeshell.qt.app import GameWindow

        self.qt = QApplication.instance() or QApplication([])
        self.window = GameWindow(TOY_APP, Path("toy.json"), seed=1)
        self.addCleanup(self.window.close)
        self.window.show()
        self.qt.processEvents()
        self.page = self.window.page

    def test_it_fits_its_screen_and_sits_in_the_middle(self) -> None:
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QGuiApplication

        screen = QGuiApplication.primaryScreen()
        assert screen is not None
        with mock.patch.object(
            screen, "availableGeometry", return_value=QRect(100, 50, 1000, 700)
        ):
            self.window.place(screen)
        self.assertEqual((self.window.width(), self.window.height()), (900, 630), "9/10 each way")
        self.assertEqual(self.window.frameGeometry().center(), QRect(100, 50, 1000, 700).center())

    def test_the_game_is_as_the_players_settings_have_it_each_time_play_starts(self) -> None:
        from arcadeshell.flet.app import Phone

        flagging = replace(TOY_APP.spec, tap_flags=True)
        chosen = {"spec": flagging}
        app = replace(TOY_APP, spec_for=lambda _keeper: chosen["spec"])
        self.window.app = app
        for spec in (flagging, TOY_APP.spec):
            chosen["spec"] = spec
            self.window.play()
            self.assertIs(self.page.view.spec, spec)
            page = mock.Mock()
            page.platform_brightness = ft.Brightness.DARK
            self.assertIs(Phone(page, app, Path("toy.json")).play().spec, spec)

    def test_a_long_help_line_wraps_rather_than_widening_the_window(self) -> None:
        self.page.controls.setText("walk and spit and swing " * 40)
        self.qt.processEvents()
        self.assertLess(self.window.minimumSizeHint().width(), 1200)

    def test_it_shows_the_app_its_game_and_the_level(self) -> None:
        self.assertEqual(self.window.windowTitle(), "Toy Box")
        self.assertEqual((self.window.width(), self.window.height()), (1200, 900))
        central = self.window.centralWidget()
        assert central is not None
        self.assertEqual(central.objectName(), "toybox")
        self.assertEqual(self.page.back.toolTip(), "Put the toy away (Esc)")
        self.assertEqual(self.window.level.text(), "Level 1 · 0 XP")
        self.assertEqual(self.page.bar.best.text(), "5", "the keeper's record")
        self.assertIs(self.window.host.colours, DARK)
        self.assertEqual(self.window.statusBar().currentMessage(), "hello")
        host = self.window.host
        assert isinstance(host, ToyKeeper)
        self.assertEqual(host.path, Path("toy.json"))

    def test_a_finished_game_is_said_and_the_level_shown_again(self) -> None:
        end_game(self.page.view.game)
        self.page.view.tick(0.1)
        self.assertIn("Scored 3", self.window.statusBar().currentMessage())
        self.assertEqual(self.window.level.text(), "Level 1 · 1 XP")

    def test_records_and_the_theme(self) -> None:
        self.assertEqual(self.window.records.text(), "Trophies")
        self.assertEqual(self.window.records.toolTip(), "What you've won")
        with mock.patch.object(QMessageBox, "exec", return_value=0):
            box = self.window.show_records()
        self.assertEqual((box.windowTitle(), box.text()), ("Trophies", "Best 5\nGames 0"))
        self.assertEqual(self.window.theme.text(), "Light")
        self.window.theme.click()
        self.assertIs(self.window.host.colours, LIGHT)
        self.assertEqual(self.window.theme.text(), "Dark")
        self.assertIn("QWidget#toybox", self.window.styleSheet())
        self.assertIn("#FAFAFA", self.window.styleSheet())
        self.window.theme.click()
        self.assertIs(self.window.host.colours, DARK)

    def test_a_games_own_widgets_go_after_the_level(self) -> None:
        from dataclasses import replace

        from arcadeshell.qt.app import GameWindow

        def own(keeper: Any, window: Any) -> None:
            label = QLabel("Charms")
            window.page.extras.addWidget(label)
            window.own = (keeper, label)

        window = GameWindow(replace(TOY_APP, desktop_extras=own), Path("toy.json"), seed=1)
        self.addCleanup(window.close)
        keeper, label = window.own  # type: ignore[attr-defined]
        self.assertIs(keeper, window.host)
        extras = window.page.extras
        shown = [item.widget() for i in range(extras.count()) if (item := extras.itemAt(i))]
        at = shown.index(window.level)
        self.assertEqual(shown[at : at + 3], [window.level, label, window.records])

    def test_esc_closes_it(self) -> None:
        QTest.keyPress(self.page, Qt.Key.Key_Escape)
        self.assertFalse(self.window.isVisible())


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TitledWindowTests(unittest.TestCase):
    def setUp(self) -> None:
        from arcadeshell.qt.app import GameWindow

        self.qt = QApplication.instance() or QApplication([])
        self.window = GameWindow(TITLED_APP, Path("toy.json"), seed=1)
        self.addCleanup(self.window.close)
        self.window.show()
        self.qt.processEvents()

    def test_it_opens_on_the_title_and_play_puts_a_game_on(self) -> None:
        window = self.window
        menu = window.menu
        self.assertIs(window.stack.currentWidget(), menu)
        self.assertIsNone(window.page.view.play, "no game until Play")
        self.assertFalse(TITLES.frames[-1].touch)
        self.assertEqual(window.page.back.text(), "‹ Menu")
        QTest.keyPress(menu, Qt.Key.Key_Return)
        self.assertIs(window.stack.currentWidget(), window.inside)
        play = window.page.view.play
        assert play is not None
        self.assertEqual(play.seed, 1, "the first game is from the seed")

    def test_the_way_back_from_the_game_is_the_title_made_afresh(self) -> None:
        window = self.window
        first = window.menu
        QTest.keyPress(first, Qt.Key.Key_Return)
        QTest.keyPress(window.page, Qt.Key.Key_Escape)
        self.assertTrue(window.isVisible())
        self.assertIsNot(window.menu, first)
        self.assertIs(window.stack.currentWidget(), window.menu)
        self.assertEqual(window.stack.count(), 2, "the old menu is gone")
        window.theme.click()
        self.assertIs(window.menu.colours, LIGHT)
        QTest.keyPress(window.menu, Qt.Key.Key_Return)
        play = window.page.view.play
        assert play is not None
        self.assertNotEqual(play.seed, 1, "a new game, not the first again")

    def test_quit_on_the_title_closes_it(self) -> None:
        QTest.keyPress(self.window.menu, Qt.Key.Key_Escape)
        self.assertFalse(self.window.isVisible())

    def test_full_screen_and_back(self) -> None:
        self.window.set_full_screen(True)
        self.assertTrue(self.window.isFullScreen())
        self.window.set_full_screen(False)
        self.assertFalse(self.window.isFullScreen())
        self.window.set_full_screen(False)

    def test_the_title_can_set_the_theme(self) -> None:
        frame = TITLES.frames[-1]
        frame.light(True)
        self.assertIs(self.window.host.colours, LIGHT)
        self.assertIs(self.window.menu.colours, LIGHT)
        self.assertEqual(self.window.theme.text(), "Dark")
        frame.light(False)
        self.assertIs(self.window.host.colours, DARK)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class FullWindowTests(unittest.TestCase):
    """A game with its window to itself."""

    def setUp(self) -> None:
        from arcadeshell.qt.app import GameWindow

        self.qt = QApplication.instance() or QApplication([])
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app = replace(PAUSED_APP, full_window=True)
        self.window = GameWindow(app, Path(folder.name) / "save.json", seed=1)
        self.window.show()
        self.addCleanup(self.window.close)

    def play(self) -> Any:
        self.window.play()
        self.qt.processEvents()
        return self.window.page

    def test_the_game_fills_it_with_nothing_round_it(self) -> None:
        page = self.play()
        self.assertEqual(page.view.size(), self.window.size())
        self.assertEqual(page.view.fit().left * page.view.fit().top, 0, "no margin")
        page.view.tick(0.1)
        page.show_play()
        for widget in (page.top, page.bar, page.tools, page.controls):
            self.assertFalse(widget.isVisible())

    def test_a_game_that_is_over_goes_back_if_its_spec_says_so(self) -> None:
        window, spec = self.window, self.window.app.spec
        presses: tuple[Callable[[Any], None], ...] = (
            lambda view: QTest.mouseClick(view, Qt.MouseButton.LeftButton),
            lambda view: QTest.mouseDClick(view, Qt.MouseButton.LeftButton),
            lambda view: QTest.keyClick(view, Qt.Key.Key_Return),
        )
        for goes_back in (True, False):
            window.app = replace(window.app, spec=replace(spec, goes_back=goes_back))
            for press in presses:
                page = self.play()
                press(page.view)
                self.assertIs(window.stack.currentWidget(), window.inside, "it isn't over")
                end_game(page.view.game)
                press(page.view)
                left = window.stack.currentWidget() is not window.inside
                self.assertEqual(left, goes_back)

    def test_what_the_host_says_shows_over_it_and_goes(self) -> None:
        toast = self.window.toast
        assert toast is not None
        self.assertEqual((toast.text(), toast.isVisible()), ("hello", True), "said at once")
        self.play()
        self.window.say("A long message, " * 40)
        inside = self.window.stack.rect()
        self.assertTrue(inside.contains(toast.geometry()), "it wraps")
        self.window.resize(700, 500)
        self.qt.processEvents()
        self.assertTrue(self.window.stack.rect().contains(toast.geometry()), "it follows")
        toast.say("", 0)
        self.assertFalse(toast.isVisible())
        toast.say("gone soon", 1)
        QTest.qWait(30)
        self.assertFalse(toast.isVisible())

    def test_the_pause_menu_wears_a_theme_picked_in_it(self) -> None:
        page = self.play()
        page.view.open_menu()
        self.window.set_light(True)
        self.assertIs(page.view.menu.colours, LIGHT)

    def test_it_needs_its_menus(self) -> None:
        for app in (TOY_APP, TITLED_APP):
            with self.assertRaises(ValueError):
                replace(app, full_window=True)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class PauseMenuTests(unittest.TestCase):
    def setUp(self) -> None:
        from arcadeshell.qt.app import GameWindow

        self.qt = QApplication.instance() or QApplication([])
        self.window = GameWindow(PAUSED_APP, Path("toy.json"), seed=1)
        self.addCleanup(self.window.close)
        self.window.show()
        QTest.keyPress(self.window.menu, Qt.Key.Key_Return)  # Play
        self.view = self.window.page.view
        self.view.setFocus()
        self.qt.processEvents()

    def pick(self, downs: int) -> None:
        menu = self.view.menu
        assert menu is not None
        for _ in range(downs):
            QTest.keyPress(menu, Qt.Key.Key_Down)
        QTest.keyPress(menu, Qt.Key.Key_Return)

    def test_tab_stays_with_the_game(self) -> None:
        QTest.keyClick(self.view, Qt.Key.Key_Tab)
        self.assertIs(QApplication.focusWidget(), self.view, "not on to the page's buttons")

    def test_esc_opens_the_menu_even_before_the_game_starts(self) -> None:
        QTest.keyPress(self.view, Qt.Key.Key_Escape)
        self.assertIs(self.window.stack.currentWidget(), self.window.inside, "still in the game")
        self.assertIsNotNone(self.view.menu)
        self.assertNotIn("Esc goes back", self.window.page.controls.text())

    def test_esc_mid_game_pauses_it(self) -> None:
        game = self.view.game
        assert game is not None
        game.start()
        QTest.keyPress(self.view, Qt.Key.Key_Escape)
        self.assertTrue(self.view.paused)
        self.assertIsNotNone(self.view.menu)

    def test_esc_in_the_menu_resumes(self) -> None:
        game = self.view.game
        assert game is not None
        game.start()
        QTest.keyPress(self.view, Qt.Key.Key_Escape)
        menu = self.view.menu
        assert menu is not None
        QTest.keyPress(menu, Qt.Key.Key_Escape)
        self.assertIsNone(self.view.menu)
        self.assertFalse(self.view.paused)
        self.assertIs(QApplication.focusWidget(), self.view)

    def test_resume_new_game_and_menu(self) -> None:
        QTest.keyPress(self.view, Qt.Key.Key_Escape)
        self.pick(0)
        self.assertEqual((self.view.menu, self.view.paused), (None, False), "Resume")
        first = self.view.play
        QTest.keyPress(self.view, Qt.Key.Key_Escape)
        self.pick(1)
        self.assertIsNot(self.view.play, first, "New game")
        self.assertIsNone(self.view.menu)
        QTest.keyPress(self.view, Qt.Key.Key_Escape)
        self.pick(2)
        self.assertIs(self.window.stack.currentWidget(), self.window.menu, "the title menu")

    def test_it_covers_the_view_as_it_resizes(self) -> None:
        QTest.keyPress(self.view, Qt.Key.Key_Escape)
        self.window.resize(900, 700)
        self.qt.processEvents()
        menu = self.view.menu
        assert menu is not None
        self.assertEqual(menu.geometry(), self.view.rect())
        self.view.open_menu()
        self.assertIs(self.view.menu, menu, "one at a time")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class MainTests(unittest.TestCase):
    def test_it_starts_light_with_a_seed_and_the_save_where_the_app_keeps_it(self) -> None:
        from arcadeshell.qt import app as frame

        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            SAVES.folder = Path(folder)
            window = frame.open_window(TOY_APP, ["--light", "--seed", "3"])
            self.addCleanup(window.close)
            self.assertIs(window.host.colours, LIGHT)
            host = window.host
            assert isinstance(host, ToyKeeper)
            self.assertEqual(host.path, Path(folder) / "save.json")
            with mock.patch.object(QApplication, "exec", return_value=0):
                self.assertEqual(frame.main(TOY_APP, []), 0)
        chosen = frame.options(TOY_APP, ["--seed", "5"])
        self.assertEqual((chosen.light, chosen.seed), (False, 5))


@unittest.skipIf(ft is None, "Flet isn't installed")
class PhoneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.page = mock.Mock()
        self.page.platform_brightness = ft.Brightness.LIGHT

    def test_the_phone_host_passes_the_screen_to_the_keeper(self) -> None:
        from arcadeshell.flet.app import PhoneHost

        phone = PhoneHost(self.page, TOY_APP, Path("toy.json"))
        keeper = phone.host
        assert isinstance(keeper, ToyKeeper)
        self.assertIs(phone.colours, LIGHT, "the phone's light mode")
        said = self.page.show_dialog.call_args.args[0]
        self.assertEqual(said.content.value, "hello")
        spec = TOY_APP.spec
        self.assertEqual(phone.player(spec), 1)
        phone.remember_variant(spec, "hard")
        self.assertEqual(phone.variant(spec), "hard")
        best = phone.records(spec, "hard").best
        self.assertEqual(best.score if best is not None else 0, 5)
        self.assertEqual(phone.prize_earned(spec), "A prize (1)")
        game = spec.make(1, "hard", 1)
        end_game(game)
        self.assertEqual(phone.finished(spec, game, "hard"), "Scored 3")
        self.assertEqual(phone.level.value, "Level 1 · 1 XP", "shown again")

    def test_extras_show_the_level_and_the_records(self) -> None:
        from arcadeshell.flet import app as frame

        phone = frame.PhoneHost(self.page, TOY_APP, Path("toy.json"))
        level, records = phone.extras(TOY_APP.spec)
        assert isinstance(level, ft.Text)
        assert isinstance(records, ft.OutlinedButton)
        self.assertEqual((level.value, records.content), ("Level 1 · 0 XP", "Trophies"))
        click: Any = records.on_click  # (typed as any handler, or None)
        with mock.patch.object(frame, "show_help") as show:
            click(None)
        show.assert_called_once_with(self.page, "Trophies", ("Best 5", "Games 0"))

    def test_a_games_own_controls_go_after_the_level_and_see_the_screen(self) -> None:
        from dataclasses import replace

        from arcadeshell.flet import app as frame

        seen: list[Any] = []

        def own(keeper: Any, phone: Any) -> list[Any]:
            seen.append((keeper, phone.screen))
            return [ft.Text("Charms")]

        app = replace(TOY_APP, phone_extras=own)
        built = frame.build(self.page, app, Path("toy.json"))
        screen = built.screen
        assert screen is not None
        level, charms, records = built.host.extras(app.spec)
        self.assertIs(level, built.host.level, "first, the level")
        self.assertEqual(getattr(charms, "value", None), "Charms")
        self.assertIsInstance(records, ft.OutlinedButton)
        self.assertIs(seen[-1][0], built.host.host, "the game's own host")
        self.assertIs(seen[-1][1], screen, "and the screen up")
        self.assertIs(built.host.screen, screen)

    def test_build_starts_the_game_and_pauses_it_in_the_background(self) -> None:
        from arcadeshell.flet import app as frame

        self.page.platform_brightness = ft.Brightness.DARK
        phone = frame.build(self.page, TOY_APP, Path("toy.json"), seed=2)
        screen = phone.screen
        assert screen is not None
        self.assertEqual(self.page.title, "Toy Box")
        self.assertEqual(self.page.bgcolor, DARK.bg)
        self.page.add.assert_called_once()
        with mock.patch.object(screen, "stop") as stop, mock.patch.object(screen, "start") as go:
            lifecycle = self.page.on_app_lifecycle_state_change
            lifecycle(mock.Mock(state=ft.AppLifecycleState.PAUSE))
            lifecycle(mock.Mock(state=ft.AppLifecycleState.RESUME))
        stop.assert_called_once()
        go.assert_called_once()

    def test_a_titled_app_opens_on_its_title_and_goes_back_to_it(self) -> None:
        from arcadeshell.flet import app as frame

        phone = frame.build(self.page, TITLED_APP, Path("toy.json"), seed=2)
        self.assertIsNone(phone.screen)
        self.assertTrue(TITLES.frames[-1].touch)
        menu = phone.menu
        self.page.run_task.assert_called()
        menu.canvas.update = mock.Mock()
        self.page.on_keyboard_event(mock.Mock(key="Enter"))
        screen = phone.screen
        assert screen is not None
        self.assertIsNone(phone.menu)
        self.page.on_keyboard_event(mock.Mock(key="Enter"))  # (the game's: nothing here)
        extras = screen.host.extras(TITLED_APP.spec)
        button: Any = extras[-1]
        to_title = button.on_click
        with mock.patch.object(screen, "stop") as stop:
            to_title(None)
        stop.assert_called_once()
        self.assertIsNone(phone.screen)
        lifecycle = self.page.on_app_lifecycle_state_change
        with (
            mock.patch.object(phone.menu, "stop") as stop,
            mock.patch.object(phone.menu, "start") as go,
        ):
            lifecycle(mock.Mock(state=ft.AppLifecycleState.HIDE))
            lifecycle(mock.Mock(state=ft.AppLifecycleState.RESUME))
        stop.assert_called_once()
        go.assert_called_once()
        phone.menu.canvas.update = mock.Mock()
        phone.menu.key("Arrow Down")
        phone.menu.key("Enter")
        self.page.run_task.assert_called_with(self.page.window.close)

    def test_an_app_without_a_title_has_no_way_to_it(self) -> None:
        from arcadeshell.flet import app as frame

        phone = frame.build(self.page, TOY_APP, Path("toy.json"))
        phone.show_title()
        self.assertIsNone(phone.menu)
        self.page.on_keyboard_event(mock.Mock(key="Enter"))

    def test_entry_builds_with_the_save_where_the_app_keeps_it(self) -> None:
        from arcadeshell.flet import app as frame

        with mock.patch.object(frame, "build") as build:
            frame.entry(TOY_APP)(self.page)
        build.assert_called_once_with(self.page, TOY_APP)


if __name__ == "__main__":
    unittest.main()
