"""The spotlight: the window dimmed, but for a rounded hole around one part of it.

It lies over the whole window and takes every click and key, so nothing under it
is used while the tour is on. The hole glides from one stop to the next, or jumps there
where an app's player has asked for less movement (no time to glide in).
"""

from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPoint, QRect, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from sketchkit.palette import Palette

CORNER = 18
"""The hole's rounded corners, in pixels: a card's."""
DIM = 0.72
"""How much of the background colour covers the window outside the hole (0 to 1)."""
PADDING = 8
"""How far, in pixels, the hole reaches past the part it lights."""
RING = 2
"""The width, in pixels, of the highlight's ring around the hole."""


def card_place(hole: QRect, card: QSize, area: QRect, gap: int) -> QPoint:
    """Return where a ``card``-sized card goes beside ``hole``, inside ``area``.

    Below the hole if it fits, else above, else to the right, else to the left. For a hole
    too big for any of those it's put on the side where it covers least of the hole (over
    the foot of one that fills the area). The card is centred on the hole along the side
    it's on, and never leaves ``area``.
    """
    inner = area.adjusted(gap, gap, -gap, -gap)
    x = hole.x() + (hole.width() - card.width()) // 2
    y = hole.y() + (hole.height() - card.height()) // 2
    sides = (
        QPoint(x, hole.bottom() + gap),
        QPoint(x, hole.top() - gap - card.height()),
        QPoint(hole.right() + gap, y),
        QPoint(hole.left() - gap - card.width(), y),
    )

    def covered(at: QPoint) -> int:
        over = QRect(at, card).intersected(hole)
        area = max(over.width(), 0) * max(over.height(), 0)
        return math.ceil(10 * area / (card.width() * card.height()))  # (a few pixels: equal)

    # (min keeps the first of equals; a side that fits covers none of the hole)
    return min((_within(at, card, inner) for at in sides), key=covered)


def _within(at: QPoint, card: QSize, inner: QRect) -> QPoint:
    """Return ``at`` moved so the card there stays inside ``inner``."""
    return QPoint(
        max(inner.left(), min(at.x(), inner.right() - card.width())),
        max(inner.top(), min(at.y(), inner.bottom() - card.height())),
    )


class Spotlight(QWidget):
    """The dimmed window with its hole; it takes every click so nothing under it is used."""

    def __init__(self, window: QWidget, palette: Palette) -> None:
        """Cover ``window``, dimmed in ``palette``'s background, with no hole yet."""
        super().__init__(window)
        self._dim = QColor(palette.bg)
        self._dim.setAlphaF(DIM)
        self._ring = QColor(palette.primary)
        self._hole = QRectF()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._glide = QVariantAnimation(self)  # owned by the spotlight: gone with it
        self._glide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._glide.valueChanged.connect(self._move_hole)
        self.setGeometry(window.rect())

    @property
    def hole(self) -> QRect:
        """Return where the hole is now (where it's gliding to, once it's there)."""
        return self._hole.toAlignedRect()

    def light(self, part: QRect, *, glide_ms: int = 0) -> QRect:
        """Open the hole around ``part`` (in this widget's coordinates); return where it ends.

        It travels there from where it was in ``glide_ms`` (0: it's there at once).
        """
        end = QRectF(part.adjusted(-PADDING, -PADDING, PADDING, PADDING))
        self._glide.stop()
        if glide_ms > 0 and not self._hole.isEmpty():
            self._glide.setDuration(glide_ms)
            self._glide.setStartValue(QRectF(self._hole))
            self._glide.setEndValue(end)
            self._glide.start()
        else:
            self._move_hole(end)
        return end.toAlignedRect()

    def _move_hole(self, value: object) -> None:
        if isinstance(value, QRectF):
            self._hole = value
            self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Dim all but the hole, and ring the hole in the highlight."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        outside = QPainterPath()
        outside.addRect(QRectF(self.rect()))
        if not self._hole.isEmpty():
            hole = QPainterPath()
            hole.addRoundedRect(self._hole, CORNER, CORNER)
            outside = outside.subtracted(hole)
        painter.fillPath(outside, self._dim)
        if not self._hole.isEmpty():
            painter.setPen(QPen(self._ring, RING))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(self._hole, CORNER, CORNER)
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Take the click, so nothing under the spotlight is pressed."""
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Take the release too."""
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Take the double-click too."""
        event.accept()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt's name
        """Take the wheel, so what's under it doesn't scroll away from the stop."""
        event.accept()
