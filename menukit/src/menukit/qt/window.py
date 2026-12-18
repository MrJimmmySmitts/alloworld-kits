"""A flow of screens as a game's whole window (PySide6), and :func:`run` to play it.

:class:`FlowWindow` holds a :class:`~menukit.qt.view.FlowView`; when a screen quits, the
window closes and :attr:`FlowWindow.status` holds the status. :func:`run` makes the Qt
application, opens the window a game makes, sends errors no screen raised to its flow
(:mod:`menukit.qt.faults`), and returns the status once it's closed.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from PySide6.QtGui import QCloseEvent, QShowEvent
from PySide6.QtWidgets import QApplication, QMainWindow

from menukit.flow import Flow
from menukit.qt import faults
from menukit.qt.view import FlowView
from sketchkit.palette import Palette


class FlowWindow(QMainWindow):
    """A window called ``title``, ``size`` pixels, showing ``flow`` in ``colours``."""

    def __init__(
        self, title: str, flow: Flow, colours: Palette, size: tuple[int, int] = (1280, 720)
    ) -> None:
        """Make the window (not yet shown)."""
        super().__init__()
        self.setWindowTitle(title)
        self.resize(*size)
        self.status = 0
        self.view = FlowView(flow, colours, self._finished, self)
        self.setCentralWidget(self.view)

    def set_colours(self, colours: Palette) -> None:
        """Draw in ``colours`` from now on (a change of theme)."""
        self.view.colours = colours
        self.view.update()

    def set_full_screen(self, full: bool) -> None:
        """Fill the screen, or go back to a window."""
        if full:
            self.showFullScreen()
        elif self.isFullScreen():
            self.showNormal()

    def _finished(self, status: int) -> None:
        self.status = status
        self.close()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt's name
        """Start the flow's clock once the window shows."""
        super().showEvent(event)
        self.view.start()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Stop the clock as the window closes."""
        self.view.stop()
        super().closeEvent(event)


def application(name: str) -> QApplication:
    """Return Qt's application, made if need be, called ``name``."""
    qt = QApplication.instance()
    if not isinstance(qt, QApplication):
        qt = QApplication(sys.argv[:1])
    qt.setApplicationName(name)
    return qt


def run(name: str, make: Callable[[], FlowWindow], *, full_screen: bool = False) -> int:
    """Open the window ``make`` makes and run until it closes; return its status."""
    qt = application(name)
    window = make()  # held here: Qt drops a window nothing refers to
    if full_screen:
        window.showFullScreen()
    else:
        window.show()
    before = faults.install(window)
    try:
        qt.exec()
    finally:
        faults.uninstall(before)
    return window.status
