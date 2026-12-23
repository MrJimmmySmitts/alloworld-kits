"""Tests for menukit's Qt back end: a flow in a widget and a window, offscreen."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent
    from PySide6.QtWidgets import QApplication
except ImportError:  # the Qt back end is optional
    QApplication = None  # type: ignore[assignment,misc]

from menukit.flow import Flow
from menukit.loading import Line, Loading
from menukit.menu import Item, Menu
from menukit.options import OptionsScreen
from menukit.screen import Quit, Screen, Swap
from settingskit.options import KeyBind
from settingskit.sheet import Sheet

sys.path.insert(0, str(Path(__file__).parent))
from menu_sketches import THEME


def menu() -> Menu:
    return Menu("Title", (Item("Play", lambda: Quit(4)), Item("Quit", Quit)))


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ViewTests(unittest.TestCase):
    def setUp(self) -> None:
        QApplication.instance() or QApplication([])

    def test_key_names(self) -> None:
        from menukit.qt.view import key_name

        self.assertEqual(key_name(Qt.Key.Key_Up), "Up")
        self.assertEqual(key_name(Qt.Key.Key_Return), "Enter")
        self.assertEqual(key_name(Qt.Key.Key_W), "W")
        self.assertEqual(key_name(-5), "")

    def test_it_paints_the_backdrop_edge_to_edge(self) -> None:
        from menukit.qt.view import FlowView

        view = FlowView(Flow(Loading((Line("Game Loading"),), 1.0, menu_swap)), THEME)
        view.resize(400, 300)
        image = view.grab().toImage()
        self.assertEqual(image.pixelColor(2, 2), QColor("#000000"))
        view.flow.apply(Swap(menu()))
        image = view.grab().toImage()
        self.assertEqual(image.pixelColor(2, 2), QColor(THEME.bg))

    def test_a_listening_binding_takes_the_mouse_s_other_buttons(self) -> None:
        from menukit.qt.view import FlowView

        sheet = Sheet("keys", (KeyBind("use", "Use", "E"),))
        screen = OptionsScreen("Controls", sheet.defaults())
        view = FlowView(Flow(screen), THEME)
        right = self.mouse(
            QMouseEvent.Type.MouseButtonPress, QPointF(5, 5), Qt.MouseButton.RightButton
        )
        view.mousePressEvent(right)
        self.assertEqual(screen.settings["use"], "E", "not listening")
        screen.key("Enter")
        view.mousePressEvent(right)
        self.assertEqual((screen.settings["use"], screen.listening), ("Right click", None))

    def test_the_clock_keys_and_clicks_reach_the_flow(self) -> None:
        from menukit.qt.view import FlowView

        heard: list[int] = []
        view = FlowView(Flow(Loading((Line("L"),), 1.0, menu_swap)), THEME, heard.append)
        view.resize(1600, 900)
        view.start()
        view._tick()
        for _ in range(8):
            view.step(0.25)
        self.assertIsInstance(view.flow.screen, Menu)
        press = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier)
        view.keyPressEvent(press)
        self.assertEqual(view.flow.screen.focus, 1)  # type: ignore[attr-defined]
        odd = QKeyEvent(QKeyEvent.Type.KeyPress, -5, Qt.KeyboardModifier.NoModifier)
        view.keyPressEvent(odd)
        play = view.flow.screen.boxes(view.flow.stage)[0]  # type: ignore[attr-defined]
        spot = QPointF(play.x + 10, play.y + 10)
        view.mouseMoveEvent(self.mouse(QMouseEvent.Type.MouseMove, spot, Qt.MouseButton.NoButton))
        self.assertEqual(view.flow.screen.focus, 0)  # type: ignore[attr-defined]
        view.mousePressEvent(self.mouse(QMouseEvent.Type.MouseButtonPress, spot,
                                        Qt.MouseButton.RightButton))  # fmt: skip
        self.assertEqual(heard, [])
        view.mousePressEvent(self.mouse(QMouseEvent.Type.MouseButtonPress, spot,
                                        Qt.MouseButton.LeftButton))  # fmt: skip
        self.assertEqual(heard, [4])
        self.assertFalse(view.clock.isActive())

    @staticmethod
    def mouse(kind: QMouseEvent.Type, spot: QPointF, button: Qt.MouseButton) -> QMouseEvent:
        return QMouseEvent(kind, spot, spot, button, button, Qt.KeyboardModifier.NoModifier)


def menu_swap() -> Swap:
    return Swap(menu())


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class WindowTests(unittest.TestCase):
    def setUp(self) -> None:
        QApplication.instance() or QApplication([])

    def test_a_quit_closes_the_window_with_its_status(self) -> None:
        from menukit.qt.window import FlowWindow

        window = FlowWindow("Toy", Flow(menu()), THEME, (640, 360))
        window.show()
        self.assertTrue(window.view.clock.isActive())
        window.set_colours(THEME)
        window.set_full_screen(True)
        self.assertTrue(window.isFullScreen())
        window.set_full_screen(False)
        self.assertFalse(window.isFullScreen())
        window.set_full_screen(False)
        window.view.flow.key("Enter")
        window.view._after()
        self.assertEqual(window.status, 4)
        self.assertFalse(window.isVisible())

    def test_run_returns_the_windows_status(self) -> None:
        from menukit.qt.window import FlowWindow, run

        made: list[FlowWindow] = []

        def make() -> FlowWindow:
            made.append(FlowWindow("Toy", Flow(menu()), THEME))
            made[-1].status = 7
            return made[-1]

        with mock.patch.object(QApplication, "exec", return_value=0):
            self.assertEqual(run("Toy", make), 7)
            self.assertEqual(run("Toy", make, full_screen=True), 7)
        self.assertTrue(made[-1].isFullScreen())
        for window in made:
            window.close()


class Breaks(Screen):
    def draw(self, sketch: object, stage: object) -> None:  # type: ignore[override]
        raise ValueError("won't draw")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class FaultHookTests(unittest.TestCase):
    def setUp(self) -> None:
        QApplication.instance() or QApplication([])

    def test_errors_outside_a_screen_reach_the_flow(self) -> None:
        import threading

        from menukit.qt import faults
        from menukit.qt.window import FlowWindow

        heard: list[str] = []
        flow = Flow(menu(), faulted=lambda fault: heard.append(fault.where))
        window = FlowWindow("Toy", flow, THEME)
        before = faults.install(window)
        try:
            error = KeyError("in a slot")
            sys.excepthook(type(error), error, None)
            worker = threading.Thread(target=lambda: 1 / 0, name="worker")
            worker.start()
            worker.join()
        finally:
            faults.uninstall(before)
        self.assertEqual(heard, ["event", "thread worker"])
        self.assertIs(sys.excepthook, before[0])
        window.close()

    def test_if_the_flow_cant_take_it_the_error_is_printed_as_before(self) -> None:
        from menukit.qt import faults
        from menukit.qt.window import FlowWindow

        window = FlowWindow("Toy", Flow(menu()), THEME)
        printed: list[type] = []
        with mock.patch.object(sys, "excepthook", lambda kind, *_: printed.append(kind)):
            before = faults.install(window)
            with mock.patch.object(window.view.flow, "report", side_effect=RuntimeError):
                sys.excepthook(ValueError, ValueError("x"), None)
            faults.uninstall(before)
        self.assertEqual(printed, [ValueError])
        window.close()

    def test_ctrl_c_still_ends_the_game(self) -> None:
        from menukit.qt import faults
        from menukit.qt.window import FlowWindow

        window = FlowWindow("Toy", Flow(menu()), THEME)
        printed: list[type] = []
        with mock.patch.object(sys, "excepthook", lambda kind, *_: printed.append(kind)):
            before = faults.install(window)
            sys.excepthook(KeyboardInterrupt, KeyboardInterrupt(), None)
            faults.uninstall(before)
        self.assertEqual(printed, [KeyboardInterrupt])
        self.assertEqual(window.view.flow.faults, [])
        window.close()

    def test_a_flow_that_gives_up_while_drawing_closes_the_window(self) -> None:
        from menukit.flow import FAULT_STATUS
        from menukit.qt.window import FlowWindow

        window = FlowWindow("Toy", Flow(Breaks(), recover=lambda fault: Breaks()), THEME)
        window.show()
        window.view.grab()
        QApplication.processEvents()
        self.assertEqual(window.status, FAULT_STATUS)
        self.assertFalse(window.isVisible())


if __name__ == "__main__":
    unittest.main()
