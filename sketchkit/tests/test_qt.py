"""Tests for the Qt back end: a QtSketch paints every kind of mark on an image."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import (
        QApplication,  # (not QGuiApplication: tests share one, and widgets need this)
    )
except ImportError:  # the Qt back end is optional
    QImage = None  # type: ignore[assignment,misc]

from sketchkit.fit import Fit
from sketchkit.palette import Palette
from sketchkit.sketch import XY

THEME = Palette("test", *(["#FFFFFF"] * 12 + ["#FF0000"] * 7))


@unittest.skipIf(QImage is None, "PySide6 isn't installed")
class QtSketchTests(unittest.TestCase):
    def test_it_paints_in_the_games_units(self) -> None:
        from sketchkit.qt.sketch import QtSketch

        _app = QApplication.instance() or QApplication([])  # (text needs one)
        image = QImage(100, 100, QImage.Format.Format_ARGB32)
        image.fill(QColor("#000000"))
        painter = QPainter(image)
        sketch = QtSketch(painter, Fit(10.0, 0.0, 0.0), THEME)
        sketch.frame(0, 0, 10, 10)
        sketch.box(2, 2, 2, 2, fill="#00FF00", radius=0.2)
        sketch.placeholder(5, 5, 2, 2, "x")
        sketch.circle(XY(8, 2), 1, line="#0000FF")
        sketch.line(XY(0, 9), XY(9, 9), colour="#0000FF")
        sketch.text(5, 1, "hi", points=sketch.points(1))
        sketch.shape([XY(5, 7), XY(7, 7), XY(7, 9), XY(5, 9)], fill="#FF0000", smooth=True)
        sketch.shape([XY(0, 5), XY(1, 5), XY(1, 6)], line="#FF0000")
        sketch.shape([XY(0, 0), XY(1, 1)], fill="#FF0000")  # (too few points: nothing)
        painter.end()
        self.assertEqual(image.pixelColor(60, 80).name(), "#ff0000", "the smooth shape's middle")
        self.assertEqual(image.pixelColor(30, 30).name(), "#00ff00", "the box, 10 pixels a unit")
        self.assertEqual(sketch.pixels(3), 30.0)

    def test_it_says_what_is_in_sight_the_image_or_its_clip(self) -> None:
        from sketchkit.qt.sketch import QtSketch

        _app = QApplication.instance() or QApplication([])
        image = QImage(100, 50, QImage.Format.Format_ARGB32)
        painter = QPainter(image)
        sketch = QtSketch(painter, Fit(10.0, -20.0, 0.0), THEME)
        self.assertEqual(sketch.seen(), (2.0, 0.0, 12.0, 5.0))
        painter.setClipRect(0, 0, 50, 50)
        left, _top, right, _bottom = sketch.seen()
        self.assertEqual(left, 2.0)
        self.assertAlmostEqual(right, 7.0, places=1)
        painter.end()

    def test_sprites_are_cut_from_their_sheet_crisp_and_flipped(self) -> None:
        from sketchkit.qt.sketch import QtSketch
        from sketchkit.sprites import Frame

        _app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "sheet.png")
            sheet = QImage(4, 1, QImage.Format.Format_ARGB32)
            for x, colour in enumerate(("#ff0000", "#00ff00", "#0000ff", "#ffffff")):
                sheet.setPixelColor(x, 0, QColor(colour))
            self.assertTrue(sheet.save(path))
            image = QImage(60, 20, QImage.Format.Format_ARGB32)
            image.fill(QColor("#000000"))
            painter = QPainter(image)
            sketch = QtSketch(painter, Fit(10.0, 0.0, 0.0), THEME)
            first_two = Frame(path, 0, 0, 2, 1)
            sketch.sprite(first_two, 0, 0, 2, 1)
            sketch.sprite(first_two, 2, 0, 2, 1, flip=True)
            sketch.sprite(Frame(str(Path(folder) / "missing.png"), 0, 0, 1, 1), 4, 0, 2, 1)
            painter.end()
        colours = [image.pixelColor(x, 5).name() for x in (1, 9, 10, 18, 21, 29, 30, 39, 45)]
        self.assertEqual(colours, ["#ff0000", "#ff0000", "#00ff00", "#00ff00",  # as drawn, crisp
                                   "#00ff00", "#00ff00", "#ff0000", "#ff0000",  # flipped
                                   "#000000"])  # fmt: skip  # (a missing sheet draws nothing)

    def test_tiles_side_by_side_leave_no_seam_at_any_scale(self) -> None:
        from sketchkit.qt.sketch import QtSketch
        from sketchkit.sprites import Frame

        _app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "tile.png")
            tile = QImage(2, 2, QImage.Format.Format_ARGB32)
            tile.fill(QColor("#ffffff"))
            self.assertTrue(tile.save(path))
            for scale, offset in ((7.3, 0.4), (11.85, 3.7), (16.5, 0.25)):
                image = QImage(200, 200, QImage.Format.Format_ARGB32)
                image.fill(QColor("#000000"))
                painter = QPainter(image)
                sketch = QtSketch(painter, Fit(scale, offset, offset), THEME)
                for row in range(8):
                    for column in range(8):
                        sketch.sprite(Frame(path, 0, 0, 2, 2), column, row, 1, 1)
                painter.end()
                inside = range(int(offset) + 2, int(offset + 8 * scale) - 2)
                gaps = [(x, y) for x in inside for y in inside
                        if image.pixelColor(x, y).name() != "#ffffff"]  # fmt: skip
                with self.subTest(scale=scale):
                    self.assertEqual(gaps, [])


if __name__ == "__main__":
    unittest.main()
