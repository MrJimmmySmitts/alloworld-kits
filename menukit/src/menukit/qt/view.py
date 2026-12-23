"""A :class:`~menukit.flow.Flow` in a Qt widget: drawn, ticked, and handed keys and clicks.

:class:`FlowView` paints the screen on top through sketchkit's
:class:`~sketchkit.qt.sketch.QtSketch`, its stage fitted to the widget, over the screen's
backdrop from edge to edge. Its clock ticks the flow about 60 times a second, by the real
time gone. Keys go to the flow by their names (:func:`key_name`); the pointer and left
clicks by where they are on the stage (while a key binding listens, the other buttons
are keys to bind). Once a screen quits, ``finished`` hears the status.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QElapsedTimer, Qt, QTimer
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from menukit.flow import Flow
from menukit.options import OptionsScreen
from sketchkit.fit import Fit
from sketchkit.palette import Palette
from sketchkit.qt.sketch import QtSketch

TICK_MS = 16
"""How often the clock ticks (about 60 times a second)."""
LONGEST_TICK = 0.25
"""The most time one tick may count, in seconds (after a stall, the flow doesn't leap)."""
NAMES = {Qt.Key.Key_Return: "Enter", Qt.Key.Key_Enter: "Enter", Qt.Key.Key_Backtab: "Up"}

MOUSE_NAMES = {
    Qt.MouseButton.RightButton: "Right click",
    Qt.MouseButton.MiddleButton: "Middle click",
}
"""The mouse's other buttons, as a key binding names them (as arcadeshell's keys do)."""


def key_name(key: int) -> str:
    """Return the name of Qt's ``key`` as menukit's screens know it (such as ``"Up"``)."""
    try:
        known = Qt.Key(key)
    except ValueError:
        return ""
    name = known.name or ""  # (Qt makes up a key it doesn't know, with no Key_ name)
    if not name.startswith("Key_"):
        return ""
    return NAMES.get(known, name.removeprefix("Key_"))


class FlowView(QWidget):
    """Shows ``flow`` in ``colours``; ``finished`` hears the status once a screen quits."""

    def __init__(
        self,
        flow: Flow,
        colours: Palette,
        finished: Callable[[int], None] = lambda _status: None,
        parent: QWidget | None = None,
    ) -> None:
        """Make the view (its clock starts with :meth:`start`)."""
        super().__init__(parent)
        self.flow = flow
        self.colours = colours
        self.finished = finished
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.clock = QTimer(self)
        self.clock.setInterval(TICK_MS)
        self.clock.timeout.connect(self._tick)
        self.since = QElapsedTimer()
        self.done = False

    def start(self) -> None:
        """Start the clock and take the keyboard."""
        self.since.start()
        self.clock.start()
        self.setFocus()

    def stop(self) -> None:
        """Stop the clock."""
        self.clock.stop()

    def fit(self) -> Fit:
        """Return how the stage fits the widget."""
        stage = self.flow.stage
        return Fit.of(stage.width, stage.height, self.width(), self.height(), 0)

    def _tick(self) -> None:
        seconds = min(self.since.restart() / 1000, LONGEST_TICK)
        self.step(seconds)

    def step(self, seconds: float) -> None:
        """Let ``seconds`` go by on the flow, and show what changed."""
        self.flow.tick(seconds)
        self._after()

    def _after(self) -> None:
        """Stop and say so once the flow has finished, or show what changed."""
        if self.flow.finished:
            if self.done:  # (heard once)
                return
            self.done = True
            self.stop()
            self.finished(self.flow.status or 0)
        else:
            self.update()

    def after_fault(self) -> None:
        """Show the recovery screen (or finish) after a fault reported from outside."""
        QTimer.singleShot(0, self._after)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Paint the backdrop edge to edge, then the screen on top."""
        del event
        painter = QPainter(self)
        backdrop = self.flow.screen.backdrop or self.colours.bg
        painter.fillRect(self.rect(), QColor(backdrop))
        self.flow.draw(QtSketch(painter, self.fit(), self.colours))
        painter.end()
        if self.flow.finished:  # gave up while drawing: finish once the paint is over
            QTimer.singleShot(0, self._after)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Hand the key to the flow by its name."""
        name = key_name(event.key())
        if not name:
            super().keyPressEvent(event)
            return
        self.flow.key(name)
        self._after()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Tell the flow where the pointer is."""
        spot = event.position()
        self.flow.point(self.fit().to_game(spot.x(), spot.y()))
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Hand a left click to the flow; another button, to a key binding listening for one."""
        screen = self.flow.screen
        name = MOUSE_NAMES.get(event.button())
        if name and isinstance(screen, OptionsScreen) and screen.listening is not None:
            self.flow.key(name)
            self._after()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        spot = event.position()
        self.flow.press(self.fit().to_game(spot.x(), spot.y()))
        self._after()
