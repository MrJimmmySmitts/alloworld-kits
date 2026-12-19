"""Qt's sketch: a game drawn with a QPainter, in the game's own units.

:class:`QtSketch` is a :class:`sketchkit.sketch.Sketch` that paints on a widget
(in its ``paintEvent``), placed by a :class:`~sketchkit.fit.Fit` (which the
widget also uses to map clicks back); :data:`MARGIN` is a sensible margin of
pixels round the play area for ``Fit.of``. Sprite sheets are loaded once each and
kept (:func:`sheet`).
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap

from sketchkit.fit import Fit
from sketchkit.palette import Palette
from sketchkit.sketch import Area, Point, curve
from sketchkit.sprites import Frame

MARGIN = 12  # pixels round the play area
POINTS_PER_PIXEL = 0.75  # a font's size in points, for text so many pixels tall


@cache
def sheet(path: str) -> QPixmap:
    """Return the sprite sheet at ``path``, loaded the first time it's asked for.

    A sheet that can't be read is an empty pixmap: its sprites draw nothing.
    """
    return QPixmap(path)


class QtSketch:
    """Draws on a painter in the game's units, in the palette's colours."""

    def __init__(self, painter: QPainter, fit: Fit, colours: Palette) -> None:
        """Draw with ``painter``, placed by ``fit``."""
        self.painter = painter
        self.fit = fit
        self.colours = colours
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    def seen(self) -> Area:
        """Return the part of the game on the painter's device (or its clip), in its units."""
        painter = self.painter
        if painter.hasClipping():
            area = painter.clipBoundingRect()
        else:
            device = painter.device()
            area = QRectF(0, 0, device.width(), device.height())
        corner = self.fit.to_game(area.left(), area.top())
        far = self.fit.to_game(area.right(), area.bottom())
        return corner.x, corner.y, far.x, far.y

    def _at(self, x: float, y: float) -> QPointF:
        """Return where the game's point (``x``, ``y``) is on the widget."""
        return QPointF(*self.fit.to_screen(x, y))

    def _rect(self, x: float, y: float, width: float, height: float) -> QRectF:
        corner = self._at(x, y)
        return QRectF(corner.x(), corner.y(), width * self.fit.scale, height * self.fit.scale)

    def _pen(self, colour: str | None, width: float = 1.5) -> QPen:
        if colour is None:
            return QPen(Qt.PenStyle.NoPen)
        pen = QPen(QColor(colour))
        pen.setWidthF(width)
        return pen

    def box(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        line: str | None = None,
        fill: str | None = None,
        radius: float = 0.0,
    ) -> None:
        """Draw a rectangle: an outline in ``line`` and/or filled with ``fill``."""
        self.painter.setPen(self._pen(line))
        self.painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        pixels = radius * self.fit.scale
        self.painter.drawRoundedRect(self._rect(x, y, width, height), pixels, pixels)

    def frame(self, x: float, y: float, width: float, height: float) -> None:
        """Draw the play area's frame."""
        self.box(x, y, width, height, line=self.colours.border, fill=self.colours.surface)

    def placeholder(
        self, x: float, y: float, width: float, height: float, label: str = ""
    ) -> None:
        """Draw a labelled stand-in: an outlined box with a cross through it."""
        self.box(x, y, width, height, line=self.colours.faint)
        self.painter.setPen(self._pen(self.colours.track, 1.0))
        self.painter.drawLine(self._at(x, y), self._at(x + width, y + height))
        self.painter.drawLine(self._at(x + width, y), self._at(x, y + height))
        if label:
            self.text(x + width / 2, y + height / 2, label, colour=self.colours.muted)

    def circle(
        self, centre: Point, radius: float, *, line: str | None = None, fill: str | None = None
    ) -> None:
        """Draw a circle."""
        self.painter.setPen(self._pen(line))
        self.painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        pixels = radius * self.fit.scale
        self.painter.drawEllipse(self._at(centre.x, centre.y), pixels, pixels)

    def line(self, a: Point, b: Point, *, colour: str | None = None, width: float = 2.0) -> None:
        """Draw a line ``width`` pixels thick, with rounded ends."""
        pen = self._pen(colour or self.colours.text, width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.painter.setPen(pen)
        self.painter.drawLine(self._at(a.x, a.y), self._at(b.x, b.y))

    def shape(
        self,
        points: Sequence[Point],
        *,
        line: str | None = None,
        fill: str | None = None,
        width: float = 1.5,
        smooth: bool = False,
    ) -> None:
        """Draw a closed shape through ``points``, smooth or with straight sides."""
        if len(points) < 3:
            return
        path = QPainterPath(self._at(points[0].x, points[0].y))
        if smooth:
            for first, second, end in curve(points):
                path.cubicTo(self._at(*first), self._at(*second), self._at(*end))
        else:
            for point in points[1:]:
                path.lineTo(self._at(point.x, point.y))
        path.closeSubpath()
        self.painter.setPen(self._pen(line, width))
        self.painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        self.painter.drawPath(path)

    def pixels(self, units: float) -> float:
        """Return how many pixels ``units`` of the game take on screen."""
        return units * self.fit.scale

    def points(self, units: float) -> float:
        """Return the font size (points) of text about ``units`` of the game tall."""
        return max(units * self.fit.scale * POINTS_PER_PIXEL, 1.0)

    def text(
        self,
        x: float,
        y: float,
        words: str,
        *,
        colour: str | None = None,
        points: float = 10.0,
        bold: bool = False,
    ) -> None:
        """Write ``words`` centred on (``x``, ``y``)."""
        font = QFont(self.painter.font())
        font.setPointSizeF(points)
        font.setBold(bold)
        self.painter.setFont(font)
        self.painter.setPen(QColor(colour or self.colours.text))
        centre = self._at(x, y)
        area = QRectF(centre.x() - 2000, centre.y() - 200, 4000, 400)
        self.painter.drawText(area, Qt.AlignmentFlag.AlignCenter, words)

    def sprite(
        self,
        frame: Frame,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        flip: bool = False,
        smooth: bool = False,
    ) -> None:
        """Draw ``frame`` stretched over the box at (``x``, ``y``), ``width`` by ``height``.

        ``flip`` mirrors it left to right. Pixel art stays crisp unless ``smooth``.
        It's placed on whole pixels, so tiles laid side by side leave no seams.
        """
        pixmap = sheet(frame.sheet)
        if pixmap.isNull():
            return
        # On whole pixels, edge to edge: tiles side by side meet with no seam between them.
        left, top = self.fit.to_screen(x, y)
        right, bottom = self.fit.to_screen(x + width, y + height)
        left, top, right, bottom = round(left), round(top), round(right), round(bottom)
        target = QRectF(left, top, right - left, bottom - top)
        source = QRectF(frame.x, frame.y, frame.width, frame.height)
        painter = self.painter
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, smooth)
        if flip:
            painter.translate(target.x() * 2 + target.width(), 0)
            painter.scale(-1, 1)
        painter.drawPixmap(target, pixmap, source)
        painter.restore()
