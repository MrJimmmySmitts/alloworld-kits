"""A drop-down list that wears the app's theme, its arrow too (PySide6)."""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, Qt
from PySide6.QtGui import QPainter, QPaintEvent, QPalette, QPen
from PySide6.QtWidgets import QComboBox, QWidget

ARROW_IN = 16  # pixels from the right edge to the arrow's middle
ARROW_WIDE, ARROW_TALL = 4.0, 2.0  # half its width and height, in pixels


class DropDown(QComboBox):
    """A :class:`QComboBox` that can draw its own arrow, in its text's colour.

    A stylesheet that gives one a background and corners takes the system's arrow away,
    and can only put a picture back, which would be one colour in every theme. Such a one
    asks for this arrow (``qproperty-ownArrow: true``); without that, the system's stays.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Make an empty list, with the system's arrow until a stylesheet asks for ours."""
        super().__init__(parent)
        self._own_arrow = False

    def _get_own_arrow(self) -> bool:
        return self._own_arrow

    def _set_own_arrow(self, own: bool) -> None:
        self._own_arrow = own
        self.update()

    ownArrow = Property(bool, _get_own_arrow, _set_own_arrow)  # noqa: N815 - a Qt property

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the box and its words as styled, then the arrow at its right."""
        super().paintEvent(event)
        if not self._own_arrow:
            return
        x, y = self.width() - ARROW_IN, self.height() / 2
        pen = QPen(self.palette().color(QPalette.ColorRole.Text), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(pen)
        painter.drawPolyline(
            [
                QPointF(x - ARROW_WIDE, y - ARROW_TALL),
                QPointF(x, y + ARROW_TALL),
                QPointF(x + ARROW_WIDE, y - ARROW_TALL),
            ]
        )
        painter.end()
