"""A game as an app of its own on the desktop: its window, stylesheet and ``main`` (PySide6).

:class:`GameWindow` is arcadeshell's :class:`~arcadeshell.qt.page.GamePage` in a
window, with beside the title the player's level (a label named ``level``), the
records button and the theme button; what the game says shows in the status bar.
An app with a title menu opens on it (menukit's :class:`~menukit.qt.view.FlowView`),
and goes back to it from the game. One with a pause menu opens it over the game on Esc:
carry on, start a new game, or leave for the title menu. A ``full_window`` one has none of
that round it, just the game. :func:`main` opens it, with
``--light`` and ``--seed N`` on the command line.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent, QCursor, QGuiApplication, QScreen, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from arcadeshell.app import PLAY, TO_MENU, App, AppHost, Frame
from arcadeshell.qt.page import GamePage
from arcadeshell.qt.style import set_kind
from arcadeshell.qt.toast import Toast
from arcadeshell.qt.tour.game import tour_page
from arcadeshell.qt.tour.tour import SpotlightTour
from sketchkit.palette import Palette, mix

SAID_MS = 8000
SCREEN_SHARE = 0.9  # the most of its screen's room a window opens to take, each way
"""How long the status bar shows what's said."""
SANS = '"Segoe UI", "Helvetica Neue", "DejaVu Sans", sans-serif'
SERIF = 'Georgia, "DejaVu Serif", serif'


def stylesheet(p: Palette, name: str) -> str:
    """Return the stylesheet for theme ``p``, for a window whose background is named ``name``.

    It styles arcadeshell's widgets (``#pageTitle``, ``#card``, ``#faint``, ``#tiny``,
    ``#coinCount``, ``#toast``, and buttons by ``kind`` and ``size``), a tour's card (``#heading``,
    ``#subtitle``, ``#small``) and the window's ``#level``. All text has a colour here, so
    anything drawn on a background of its own (a drop-down, its list, a dialog) needs that
    set too: left out, it's the computer's, light or dark whatever the theme is.
    """
    return f"""
    QWidget {{ font-family: {SANS}; font-size: 10pt; color: {p.text}; }}
    QMainWindow, QWidget#{name} {{ background: {p.bg}; }}
    QFrame#card {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 18px; }}
    QLabel#pageTitle {{ font-family: {SERIF}; font-size: 24pt; }}
    QLabel#faint {{ color: {p.faint}; font-size: 9pt; }}
    QLabel#tiny {{ color: {p.faint}; font-size: 8pt; font-weight: 700; }}
    QLabel#coinCount {{ font-size: 15pt; font-weight: 700; }}
    QLabel#heading {{ font-size: 12pt; font-weight: 600; }}
    QLabel#subtitle {{ color: {p.muted}; }}
    QLabel#small {{ color: {p.muted}; font-size: 9pt; }}
    QLabel#toast {{
        background: {p.raised}; border: 1px solid {p.border}; border-radius: 12px;
        padding: 10px 20px; font-weight: 600;
    }}
    QLabel#level {{ color: {p.muted}; font-size: 9pt; }}
    QPushButton {{
        border-radius: 10px; padding: 8px 16px; font-weight: 600; border: 1px solid transparent;
    }}
    QPushButton:focus {{ border: 1px solid {mix(p.primary, p.surface, 0.4)}; }}
    QPushButton[kind="primary"] {{ background: {p.primary}; color: {p.on_primary}; }}
    QPushButton[kind="primary"]:hover {{ background: {p.primary_hover}; }}
    QPushButton[kind="secondary"] {{ background: {p.primary_soft}; color: {p.primary}; }}
    QPushButton[kind="secondary"]:hover {{ background: {mix(p.primary_soft, p.primary, 0.12)}; }}
    QPushButton[kind="secondary"]:disabled, QPushButton[kind="primary"]:disabled {{
        background: {p.field}; color: {p.faint};
    }}
    QPushButton[kind="ghost"] {{
        background: {p.bg}; color: {p.muted}; border: 1px solid {p.border};
    }}
    QPushButton[kind="ghost"]:hover {{ background: {p.hover}; }}
    QPushButton[kind="choice"] {{
        background: {p.field}; color: {p.text}; border: 1px solid {p.border}; padding: 6px 14px;
    }}
    QPushButton[kind="choice"]:hover {{ background: {p.hover}; border: 1px solid {p.primary}; }}
    QPushButton[kind="choice"]:checked {{
        background: {p.primary_soft}; color: {p.primary}; border: 1px solid {p.primary};
    }}
    QPushButton[size="small"] {{ padding: 5px 12px; font-size: 9pt; }}
    QComboBox {{
        background: {p.field}; color: {p.text}; border: 1px solid {p.border};
        border-radius: 10px; padding: 6px 14px;
    }}
    QComboBox:hover, QComboBox:focus {{ border: 1px solid {p.primary}; }}
    DropDown {{ qproperty-ownArrow: true; }}
    QComboBox::drop-down {{ border: 0; width: 28px; }}
    QComboBox:disabled {{ color: {p.faint}; }}
    QComboBox QAbstractItemView {{
        background: {p.surface}; color: {p.text}; border: 1px solid {p.border};
        selection-background-color: {p.primary_soft}; selection-color: {p.primary};
    }}
    QDialog {{ background: {p.surface}; }}
    """


class GameWindow(QMainWindow):
    """``app``'s game in a window of its own; the save is kept at ``path``."""

    def __init__(
        self, app: App[Any], path: Path, *, light: bool = False, seed: int | None = None
    ) -> None:
        """Open the save at ``path`` and put a game on the page (from ``seed``, or random)."""
        super().__init__()
        self.app = app
        self.setWindowTitle(app.title)
        self.resize(*app.size)  # (fitted to its screen as it's placed: place())
        self.stack = QStackedWidget()
        self.stack.setObjectName(app.name)
        self.toast = Toast(self.stack) if app.full_window else None
        if self.toast is None:
            self.statusBar()  # (the host may have something to say at once)
        self.host: AppHost = app.make_host(
            path, app.light if light else app.dark, self.say, self.show_level
        )
        self.inside = QWidget()
        self.inside.setObjectName(app.name)
        layout = QVBoxLayout(self.inside)
        layout.setContentsMargins(*((0, 0, 0, 0) if app.full_window else (20, 16, 20, 8)))
        titled = app.menu is not None
        self.page = GamePage(self.host, self.quit, "‹ Menu" if titled else "Quit")
        self.page.back.setToolTip("Back to the menu (Esc)" if titled else app.back_tip)
        if app.full_window:
            self.page.fill()
        layout.addWidget(self.page)
        self.stack.addWidget(self.inside)
        self.setCentralWidget(self.stack)
        self.menu: Any = None  # the title menu's view, while it's shown
        self.tour: SpotlightTour | None = None  # the last tour taken of the game
        self.seed = seed
        if app.pause_menu is not None:
            self.page.view.set_pause_menu(self._pause_menu, self._from_pause)

        self.level = QLabel("")
        self.level.setObjectName("level")
        self.records = QPushButton(app.records_label)
        set_kind(self.records, kind="secondary", size="small")
        self.records.setToolTip(app.records_tip)
        self.records.clicked.connect(lambda _checked=False: self.show_records())
        self.theme = QPushButton("")
        set_kind(self.theme, kind="secondary", size="small")
        self.theme.clicked.connect(lambda _checked=False: self.toggle_theme())
        self.page.extras.addWidget(self.level)
        if app.desktop_extras is not None:  # (the game's own, after the level)
            app.desktop_extras(self.host, self)
        for widget in (self.records, self.theme):
            self.page.extras.addWidget(widget)
        self._restyle()
        if titled:
            self.show_title()
        else:
            self.play()
        self.show_level()

    def play(self) -> None:
        """Put a new game on the page, and show it."""
        if self.menu is not None:
            self.menu.stop()
        self.stack.setCurrentWidget(self.inside)
        self.page.play(self.app.played(self.host), self.seed)
        self.seed = None  # (the seed is the first game's)
        self.page.opened()
        QTimer.singleShot(0, self, self._offer_tour)  # (once the page is laid out)

    def _offer_tour(self) -> None:
        """Take the game's tour, if its app says one is due."""
        tour = self.app.tour(self.host) if self.app.tour is not None else None
        if tour is not None:
            colours = self.host.colours
            self.tour = tour_page(self.page, tour, style=stylesheet(colours, self.app.name))

    def show_title(self) -> None:
        """Show the title menu, made afresh (its view is menukit's)."""
        from menukit.qt.view import FlowView  # noqa: PLC0415 - only an app with a title needs it

        make = self.app.menu
        if make is None:
            return
        flow = make(self.host, self._frame())
        old, self.menu = self.menu, FlowView(flow, self.host.colours, self._from_title)
        self.stack.addWidget(self.menu)
        self.stack.setCurrentWidget(self.menu)
        if old is not None:
            old.stop()
            self.stack.removeWidget(old)
            old.deleteLater()
        self.menu.start()

    def _frame(self) -> Frame:
        """Return the desktop's frame for a menu: no touch, and its window's settings."""
        return Frame(touch=False, full_screen=self.set_full_screen, light=self.set_light)

    def _pause_menu(self) -> Any:
        """Return the pause menu's flow, made afresh."""
        assert self.app.pause_menu is not None
        return self.app.pause_menu(self.host, self._frame())

    def _from_pause(self, status: int) -> None:
        """Start a new game, or leave for the title menu, as the pause menu says."""
        if status == PLAY:
            self.page.closing()
            self.play()
        elif status == TO_MENU:
            self.quit()

    def _from_title(self, status: int) -> None:
        """Play, if the title menu says so; otherwise close."""
        if status == PLAY:
            self.play()
        else:
            self.close()

    def set_full_screen(self, full: bool) -> None:
        """Fill the screen, or go back to a window."""
        if full:
            self.showFullScreen()
        elif self.isFullScreen():
            self.showNormal()

    def set_light(self, light: bool) -> None:
        """Use the light theme, or the dark one."""
        self.host.colours = self.app.light if light else self.app.dark
        self._restyle()
        if self.menu is not None:
            self.menu.update()

    def quit(self) -> None:
        """Leave the game (the back button, or Esc): to the title menu, or close the window."""
        if self.app.menu is None:
            self.close()
            return
        self.page.closing()
        self.show_title()

    def say(self, message: str) -> None:
        """Show ``message`` for a while: in the status bar, or over a full window."""
        if self.toast is not None:
            self.toast.say(message, SAID_MS)
            return
        self.statusBar().showMessage(message, SAID_MS)

    def show_level(self) -> None:
        """Show the player's level and experience."""
        self.level.setText(self.app.level_text(self.host))

    def show_records(self) -> QMessageBox:
        """Show the records until OK; return the box."""
        box = QMessageBox(self)
        box.setWindowTitle(self.app.records_label)
        box.setText("\n".join(self.app.record_lines(self.host)))
        box.exec()
        return box

    def toggle_theme(self) -> None:
        """Swap between the dark theme and the light one."""
        light = self.host.colours is self.app.light
        self.host.colours = self.app.dark if light else self.app.light
        self._restyle()

    def _restyle(self) -> None:
        colours = self.host.colours
        self.setStyleSheet(stylesheet(colours, self.app.name))
        self.theme.setText("Dark" if colours is self.app.light else "Light")
        self.theme.setToolTip(f"Use the {self.theme.text().lower()} theme")
        self.page.view.update()
        for menu in (self.menu, self.page.view.menu):
            if menu is not None:
                menu.colours = colours
                menu.update()

    def place(self, screen: QScreen | None = None) -> None:
        """Size the window to fit ``screen`` and centre it there.

        (Default: the screen the pointer is on, where the window opens, or the main
        one.) It takes at most :data:`SCREEN_SHARE` of the screen's room each way.
        """
        screen = (
            screen or QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        )
        if screen is None:
            return
        room = screen.availableGeometry()
        width, height = self.app.size
        self.resize(
            min(width, int(room.width() * SCREEN_SHARE)),
            min(height, int(room.height() * SCREEN_SHARE)),
        )
        frame = self.frameGeometry()
        frame.moveCenter(room.center())
        self.move(frame.topLeft())

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt's name
        """Hand the keyboard to the game (or the title menu) once the window shows."""
        super().showEvent(event)
        if self.stack.currentWidget() is self.inside or self.menu is None:
            self.page.opened()
        else:
            self.menu.setFocus()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Stop the game's clock (and the title menu's) as the window closes."""
        self.page.closing()
        if self.menu is not None:
            self.menu.stop()
        super().closeEvent(event)


def options(app: App[Any], arguments: list[str]) -> argparse.Namespace:
    """Return the options in ``arguments``: ``--light`` and ``--seed N``."""
    parser = argparse.ArgumentParser(prog=app.name, description=app.title)
    parser.add_argument("--light", action="store_true", help="use the light theme")
    parser.add_argument("--seed", type=int, default=None, help="the first game's seed")
    return parser.parse_args(arguments)


def open_window(app: App[Any], arguments: list[str] | None = None) -> GameWindow:
    """Make the Qt application if need be, and open ``app``'s window (not yet run)."""
    chosen = options(app, sys.argv[1:] if arguments is None else arguments)
    qt = QApplication.instance() or QApplication(sys.argv[:1])
    qt.setApplicationName(app.title)
    window = GameWindow(app, app.save_path(), light=chosen.light, seed=chosen.seed)
    window.show()
    window.place()  # (once shown, so its frame counts in the centring)
    return window


def main(app: App[Any], arguments: list[str] | None = None) -> int:
    """Open ``app``'s window and run until it's closed; return the exit status."""
    window = open_window(app, arguments)  # held here: Qt drops a window nothing refers to
    qt = QApplication.instance()
    assert qt is not None  # made by open_window
    status = qt.exec()
    window.close()
    return status
