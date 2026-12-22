"""The spotlight tour: one stop after another, each lighting a part of the window.

:class:`SpotlightTour` is given the stops, and asks ``part`` where each one's part is (once
it's brought into view, or put there). It lights that, and puts the card beside it. Next
(→, Enter or Space) and Back (← or Backspace) move along; Skip tour (Esc) or Done at the
last stop ends it. A part that's gone (the window rebuilt under it) ends the tour too.

It came from Number Go Up's tour of the Town Square (2026-12-22).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QEvent, QObject, QRect, Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QWidget
from shiboken6 import isValid

from arcadeshell.qt.tour.card import TourCard
from arcadeshell.qt.tour.spotlight import Spotlight, card_place
from arcadeshell.tour import GLIDE_MS, Stop
from sketchkit.palette import Palette

GAP = 16
"""How far, in pixels, the card is from what's lit, and from the window's edges."""
NEXT_KEYS = frozenset({Qt.Key.Key_Right, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space})
BACK_KEYS = frozenset({Qt.Key.Key_Left, Qt.Key.Key_Backspace})


def shown_part(widget: QWidget, window: QWidget) -> QRect | None:
    """Return as much of ``widget`` as shows, in ``window``'s coordinates (``None``: gone)."""
    if not isValid(widget) or not widget.isVisible():
        return None
    shown = widget.visibleRegion().boundingRect()
    if shown.isEmpty():
        shown = widget.rect()
    return QRect(widget.mapTo(window, shown.topLeft()), shown.size())


class SpotlightTour(QObject):
    """A tour of ``window``: its stops, the spotlight over it, and the card."""

    def __init__(
        self,
        window: QWidget,
        palette: Palette,
        stops: Sequence[Stop],
        *,
        part: Callable[[Stop], QRect | None],
        ended: Callable[[bool], None],
        style: str = "",
        glide_ms: Callable[[], int] = lambda: GLIDE_MS,
    ) -> None:
        """Get ready to tour ``window``'s ``stops``; :meth:`start` begins.

        ``part`` brings a stop's part into view and returns where it is in the window
        (``None``: it's gone); it's asked again if the window is resized. ``ended`` is told,
        once, whether the tour was seen to the end (``True``) or left early. ``style`` is
        the card's stylesheet, and ``glide_ms`` how long the light takes to move, as things
        are now (0: it jumps).
        """
        super().__init__(window)
        if not stops:
            raise ValueError("a tour needs a stop")
        self._window = window
        self._stops = tuple(stops)
        self._part = part
        self._glide_ms = glide_ms
        self._ended = ended
        self.index = 0
        self._lit = QRect()  # the part lit now
        self.spotlight = Spotlight(window, palette)
        self.card = TourCard(style, self.spotlight)
        self.card.next.clicked.connect(lambda _checked=False: self.next())
        self.card.back.clicked.connect(lambda _checked=False: self.back())
        self.card.skip.clicked.connect(lambda _checked=False: self.finish(seen=False))
        self.spotlight.installEventFilter(self)
        window.installEventFilter(self)
        self.running = False

    @property
    def stop(self) -> Stop:
        """Return the stop the tour is at."""
        return self._stops[self.index]

    @property
    def count(self) -> int:
        """Return how many stops the tour makes."""
        return len(self._stops)

    def start(self) -> None:
        """Cover the window and light the first stop."""
        self.running = True
        self.spotlight.setGeometry(self._window.rect())
        self.spotlight.show()
        self.spotlight.raise_()
        self.spotlight.setFocus(Qt.FocusReason.OtherFocusReason)
        self._show(glide=False)

    def next(self) -> None:
        """Go on to the next stop (or end the tour, from the last)."""
        if self.index == self.count - 1:
            self.finish(seen=True)
            return
        self.index += 1
        self._show(glide=True)

    def back(self) -> None:
        """Go back a stop (none before the first)."""
        if self.index:
            self.index -= 1
            self._show(glide=True)

    def finish(self, *, seen: bool) -> None:
        """End the tour (``seen`` to the end, or left early) and uncover the window."""
        if not self.running:
            return
        self.running = False
        self._window.removeEventFilter(self)
        self.spotlight.hide()
        self.spotlight.deleteLater()
        self._ended(seen)
        self.deleteLater()

    def _show(self, *, glide: bool) -> None:
        """Bring the stop into view, light it, and show its card beside it."""
        if not self.running:
            return
        part = self._part(self.stop)
        if part is None:
            self.finish(seen=False)
            return
        self.card.show_stop(self.stop, self.index, self.count)
        self._light(part, glide=glide)
        QTimer.singleShot(0, self, self._follow)

    def _follow(self) -> None:
        """Move the light after a part that moved as the window was laid out afresh."""
        part = self._part(self.stop) if self.running else None
        if part is not None and part != self._lit:
            self._light(part, glide=True)

    def _light(self, part: QRect, *, glide: bool) -> None:
        """Light ``part``, with the card beside it."""
        self._lit = part
        hole = self.spotlight.light(part, glide_ms=self._glide_ms() if glide else 0)
        self.card.move(card_place(hole, self.card.size(), self.spotlight.rect(), GAP))
        self.card.show()
        self.card.raise_()

    def _key(self, event: QKeyEvent) -> bool:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.finish(seen=False)
        elif key in NEXT_KEYS:
            self.next()
        elif key in BACK_KEYS:
            self.back()
        else:
            return False
        return True

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Take the tour's keys, and follow the window when it's resized."""
        if watched is self.spotlight and event.type() == QEvent.Type.KeyPress:
            return isinstance(event, QKeyEvent) and self._key(event)
        if watched is self._window and event.type() == QEvent.Type.Resize:
            self.spotlight.setGeometry(self._window.rect())
            QTimer.singleShot(0, self, lambda: self._show(glide=False))  # once panels settle
        return False
