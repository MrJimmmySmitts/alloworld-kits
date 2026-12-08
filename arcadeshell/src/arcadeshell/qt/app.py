"""A game as an app of its own on the desktop: its window, stylesheet and ``main`` (PySide6).

:class:`GameWindow` is arcadeshell's :class:`~arcadeshell.qt.page.GamePage` in a
window, with beside the title the player's level (a label named ``level``), the
records button and the theme button; what the game says shows in the status bar.
:func:`main` opens it, with ``--light`` and ``--seed N`` on the command line.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from PySide6.QtGui import QCloseEvent, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from arcadeshell.app import App, AppHost
from arcadeshell.qt.page import GamePage
from arcadeshell.qt.style import set_kind
from sketchkit.palette import Palette, mix

SAID_MS = 8000
"""How long the status bar shows what's said."""
SANS = '"Segoe UI", "Helvetica Neue", "DejaVu Sans", sans-serif'
SERIF = 'Georgia, "DejaVu Serif", serif'


def stylesheet(p: Palette, name: str) -> str:
    """Return the stylesheet for theme ``p``, for a window whose background is named ``name``.

    It styles arcadeshell's widgets (``#pageTitle``, ``#card``, ``#faint``, ``#tiny``,
    ``#coinCount``, and buttons by ``kind`` and ``size``) and the window's ``#level``.
    """
    return f"""
    QWidget {{ font-family: {SANS}; font-size: 10pt; color: {p.text}; }}
    QMainWindow, QWidget#{name} {{ background: {p.bg}; }}
    QFrame#card {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 18px; }}
    QLabel#pageTitle {{ font-family: {SERIF}; font-size: 24pt; }}
    QLabel#faint {{ color: {p.faint}; font-size: 9pt; }}
    QLabel#tiny {{ color: {p.faint}; font-size: 8pt; font-weight: 700; }}
    QLabel#coinCount {{ font-size: 15pt; font-weight: 700; }}
    QLabel#level {{ color: {p.muted}; font-size: 9pt; }}
    QPushButton {{
        border-radius: 10px; padding: 8px 16px; font-weight: 600; border: 1px solid transparent;
    }}
    QPushButton:focus {{ border: 1px solid {mix(p.primary, p.surface, 0.4)}; }}
    QPushButton[kind="primary"] {{ background: {p.primary}; color: {p.on_primary}; }}
    QPushButton[kind="primary"]:hover {{ background: {p.primary_hover}; }}
    QPushButton[kind="secondary"] {{ background: {p.primary_soft}; color: {p.primary}; }}
    QPushButton[kind="secondary"]:hover {{ background: {mix(p.primary_soft, p.primary, 0.12)}; }}
    QPushButton[kind="choice"] {{
        background: {p.field}; color: {p.text}; border: 1px solid {p.border}; padding: 6px 14px;
    }}
    QPushButton[kind="choice"]:hover {{ background: {p.hover}; border: 1px solid {p.primary}; }}
    QPushButton[kind="choice"]:checked {{
        background: {p.primary_soft}; color: {p.primary}; border: 1px solid {p.primary};
    }}
    QPushButton[size="small"] {{ padding: 5px 12px; font-size: 9pt; }}
    QMessageBox {{ background: {p.surface}; }}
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
        self.resize(*app.size)
        self.statusBar()  # (the host may have something to say at once)
        self.host: AppHost = app.make_host(
            path, app.light if light else app.dark, self.say, self.show_level
        )
        inside = QWidget()
        inside.setObjectName(app.name)
        layout = QVBoxLayout(inside)
        layout.setContentsMargins(20, 16, 20, 8)
        self.page = GamePage(self.host, self.quit, "Quit")
        self.page.back.setToolTip(app.back_tip)
        layout.addWidget(self.page)
        self.setCentralWidget(inside)

        self.level = QLabel("")
        self.level.setObjectName("level")
        self.records = QPushButton(app.records_label)
        set_kind(self.records, kind="secondary", size="small")
        self.records.setToolTip(app.records_tip)
        self.records.clicked.connect(lambda _checked=False: self.show_records())
        self.theme = QPushButton("")
        set_kind(self.theme, kind="secondary", size="small")
        self.theme.clicked.connect(lambda _checked=False: self.toggle_theme())
        for widget in (self.level, self.records, self.theme):
            self.page.extras.addWidget(widget)
        self._restyle()
        self.page.play(app.spec, seed)
        self.show_level()

    def quit(self) -> None:
        """Close the window (Quit, or Esc)."""
        self.close()

    def say(self, message: str) -> None:
        """Show ``message`` in the status bar for a while."""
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

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt's name
        """Hand the keyboard to the game once the window shows."""
        super().showEvent(event)
        self.page.opened()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Stop the game's clock as the window closes."""
        self.page.closing()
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
    return window


def main(app: App[Any], arguments: list[str] | None = None) -> int:
    """Open ``app``'s window and run until it's closed; return the exit status."""
    window = open_window(app, arguments)  # held here: Qt drops a window nothing refers to
    qt = QApplication.instance()
    assert qt is not None  # made by open_window
    status = qt.exec()
    window.close()
    return status
