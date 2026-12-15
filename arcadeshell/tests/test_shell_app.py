"""Tests for a game as an app of its own: the desktop's window and ``main``, and the phone's."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMessageBox
except ImportError:  # the Qt back end is optional
    QApplication = None  # type: ignore[assignment,misc]

try:
    import flet as ft
except ImportError:  # the Flet back end is optional
    ft = None  # type: ignore[assignment]

from app_toy import DARK, LIGHT, SAVES, TOY_APP, ToyKeeper


def end_game(game: Any) -> None:
    game.start()
    game.score = 3
    game.end()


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

    def test_esc_closes_it(self) -> None:
        QTest.keyPress(self.page, Qt.Key.Key_Escape)
        self.assertFalse(self.window.isVisible())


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
        assert isinstance(records, ft.TextButton)
        self.assertEqual((level.value, records.content), ("Level 1 · 0 XP", "Trophies"))
        click: Any = records.on_click  # (typed as any handler, or None)
        with mock.patch.object(frame, "show_help") as show:
            click(None)
        show.assert_called_once_with(self.page, "Trophies", ("Best 5", "Games 0"))

    def test_build_starts_the_game_and_pauses_it_in_the_background(self) -> None:
        from arcadeshell.flet import app as frame

        self.page.platform_brightness = ft.Brightness.DARK
        screen = frame.build(self.page, TOY_APP, Path("toy.json"), seed=2)
        self.assertEqual(self.page.title, "Toy Box")
        self.assertEqual(self.page.bgcolor, DARK.bg)
        self.page.add.assert_called_once()
        with mock.patch.object(screen, "stop") as stop, mock.patch.object(screen, "start") as go:
            lifecycle = self.page.on_app_lifecycle_state_change
            lifecycle(mock.Mock(state=ft.AppLifecycleState.PAUSE))
            lifecycle(mock.Mock(state=ft.AppLifecycleState.RESUME))
        stop.assert_called_once()
        go.assert_called_once()

    def test_entry_builds_with_the_save_where_the_app_keeps_it(self) -> None:
        from arcadeshell.flet import app as frame

        with mock.patch.object(frame, "build") as build:
            frame.entry(TOY_APP)(self.page)
        build.assert_called_once_with(self.page, TOY_APP)


if __name__ == "__main__":
    unittest.main()
