"""Tests for the Flet back end: the canvas sketch's marks, leaving out what's unseen, and reuse."""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import flet
except ImportError:  # the Flet back end is optional
    flet = None  # type: ignore[assignment]

from sketchkit.fit import Fit
from sketchkit.palette import Palette
from sketchkit.sketch import XY

THEME = Palette("test", *(f"#{n:02X}{n:02X}{n:02X}" for n in range(19)))


@unittest.skipIf(flet is None, "Flet isn't installed")
class CanvasSketchTests(unittest.TestCase):
    def test_it_draws_every_kind_of_mark_and_each_makes_a_shape(self) -> None:
        from sketchkit.flet.canvas import CanvasSketch
        from sketchkit.flet.shapes import make_all

        sketch = CanvasSketch(Fit(10.0, 0.0, 0.0), THEME)
        sketch.frame(0, 0, 10, 10)
        sketch.placeholder(1, 1, 2, 2, "stand-in")
        sketch.circle(XY(5, 5), 1, line=THEME.red, fill=THEME.green)
        triangle = [XY(1, 1), XY(3, 1), XY(2, 3)]
        sketch.shape(triangle, line=THEME.red, fill=THEME.green, smooth=True)
        sketch.shape(triangle, fill=THEME.green)
        sketch.shape(triangle[:2], fill=THEME.green)  # (two points: no shape, nothing drawn)
        sketch.banner("Tap to start", 10, None)
        shapes = [mark for mark in sketch.marks if mark[0] == "shape"]
        self.assertEqual(len(shapes), 3, "a smooth one filled and outlined; a straight one")
        self.assertEqual(shapes[0][4:], (10.0, 10.0, 30.0, 10.0, 20.0, 30.0), "in pixels")
        self.assertEqual(len(make_all(sketch.marks)), len(sketch.marks))
        self.assertEqual(sketch.pixels(2), 20.0)
        self.assertGreaterEqual(sketch.points(0.01), 1.0, "never smaller than a point")

    def test_a_banner_too_long_for_one_line_wraps_and_grows_upwards(self) -> None:
        from sketchkit.flet.canvas import CanvasSketch

        def band(words: str) -> tuple[list[str], tuple[float, float]]:
            sketch = CanvasSketch(Fit(1.0, 0.0, 0.0), THEME)
            sketch.banner(words, 360, 500)
            lines = [str(mark[3]) for mark in sketch.marks if mark[0] == "text"]
            box = next(mark for mark in sketch.marks if mark[0] == "rect")
            return lines, (float(box[2]), float(box[2]) + float(box[4]))  # type: ignore[arg-type]

        short, (_, bottom) = band("Zoom in to play")
        self.assertEqual(short, ["Zoom in to play"])
        said = "The reliquary won't open yet. Open 10 more vaults first."
        lines, (_, low) = band(said)
        self.assertGreater(len(lines), 1, "wrapped")
        self.assertEqual(" ".join(lines), said, "every word, in order")
        self.assertTrue(all(len(line) * 15 * 0.6 < 360 * 0.88 - 24 for line in lines), lines)
        self.assertAlmostEqual(low, bottom, delta=0.2, msg="its bottom where one line's is")

    def test_what_is_out_of_sight_is_left_out(self) -> None:
        from sketchkit.flet.canvas import CanvasSketch

        sketch = CanvasSketch(Fit(10.0, 0.0, 0.0), THEME, (0.0, 0.0, 100.0, 100.0))
        for x in range(30):
            sketch.box(x, 0, 1, 1, fill=THEME.text)
        self.assertEqual(len(sketch.marks), 11, "the squares from 0 to 100 pixels across")
        sketch.line(XY(50, 50), XY(60, 60))
        sketch.text(50, 50, "far off")
        sketch.circle(XY(50, 50), 1, fill=THEME.red)
        self.assertEqual(len(sketch.marks), 11, "none of them in sight")

    def test_it_says_what_is_in_sight_in_the_games_units(self) -> None:
        from sketchkit.flet.canvas import CanvasSketch

        sketch = CanvasSketch(Fit(10.0, -50.0, 0.0), THEME, (0.0, 0.0, 100.0, 40.0))
        self.assertEqual(sketch.seen(), (5.0, 0.0, 15.0, 4.0))
        self.assertIsNone(CanvasSketch(Fit(10.0, 0.0, 0.0), THEME).seen(), "no view: all")


@unittest.skipIf(flet is None, "Flet isn't installed")
class ShapeCacheTests(unittest.TestCase):
    def test_unchanged_marks_keep_their_shapes_and_a_still_frame_sends_nothing(self) -> None:
        from sketchkit.flet.marks import CIRCLE, RECT
        from sketchkit.flet.shapes import ShapeCache

        square = (RECT, 0.0, 0.0, 10.0, 10.0, 2.0, "#ff0000", None)
        ball = (CIRCLE, 5.0, 5.0, 3.0, "#00ff00", 1.5)
        cache = ShapeCache()
        first = cache.shapes([square, ball])
        assert first is not None
        self.assertIsNone(cache.shapes([square, ball]), "nothing changed")
        moved = (CIRCLE, 6.0, 5.0, 3.0, "#00ff00", 1.5)
        second = cache.shapes([moved, square])
        assert second is not None
        self.assertIs(second[1], first[0], "the same square, wherever it is in the list")
        self.assertIsNot(second[0], first[1], "the ball moved: a new shape")

    def test_shapes_without_sprites_need_no_pillow(self) -> None:
        # A fresh Python with Pillow blocked, as on a phone built without it.
        script = "\n".join(
            (
                "import sys",
                "sys.modules['PIL'] = None",
                "from sketchkit.flet.canvas import CanvasSketch",
                "from sketchkit.flet.shapes import ShapeCache",
                "from sketchkit.flet.marks import RECT",
                "shapes = ShapeCache().shapes([(RECT, 0.0, 0.0, 4.0, 4.0, 1.0, '#ff0000', None)])",
                "assert shapes and len(shapes) == 1",
                "assert 'PIL.Image' not in sys.modules",
                "print('ok')",
            )
        )
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
            check=False,
        )
        self.assertEqual(result.stdout.strip(), "ok", result.stderr)

    def test_an_unknown_mark_is_refused(self) -> None:
        from sketchkit.flet.shapes import make

        with self.assertRaises(ValueError):
            make(("blob", 1.0))


@unittest.skipIf(flet is None, "Flet isn't installed")
class SpriteTests(unittest.TestCase):
    def setUp(self) -> None:
        from PIL import Image

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = str(Path(folder.name) / "sheet.png")
        sheet = Image.new("RGBA", (4, 1))
        for x, colour in enumerate(((255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255))):
            sheet.putpixel((x, 0), colour)
        sheet.save(self.path)
        self.missing = str(Path(folder.name) / "missing.png")

    def pixels(self, png: bytes) -> list[tuple[int, ...]]:
        from PIL import Image

        with Image.open(io.BytesIO(png)) as image:
            return [image.getpixel((x, 0)) for x in range(image.width)]  # type: ignore[misc]

    def test_a_sprite_is_a_mark_on_whole_pixels(self) -> None:
        from sketchkit.flet.canvas import CanvasSketch
        from sketchkit.flet.marks import SPRITE
        from sketchkit.sprites import Frame

        sketch = CanvasSketch(Fit(2.5, 0.3, 0.0), THEME, (0.0, 0.0, 50.0, 50.0))
        sketch.sprite(Frame(self.path, 0, 0, 2, 1), 1, 0, 2, 1, flip=True)
        sketch.sprite(Frame(self.path, 0, 0, 2, 1), 100, 0, 2, 1)  # out of sight
        self.assertEqual(sketch.marks, [(SPRITE, 3, 0, 5, 2, self.path, 0, 0, 2, 1, True, False)])

    def test_its_shape_is_the_frame_cut_scaled_crisp_and_flipped(self) -> None:
        import flet.canvas as cv

        from sketchkit.flet.marks import SPRITE
        from sketchkit.flet.shapes import make

        shape = make((SPRITE, 10, 20, 4, 1, self.path, 0, 0, 2, 1, False, False))
        assert isinstance(shape, cv.Image) and isinstance(shape.src, bytes)
        self.assertEqual((shape.x, shape.y, shape.width, shape.height), (10, 20, 4, 1))
        red, green = (255, 0, 0, 255), (0, 255, 0, 255)
        self.assertEqual(self.pixels(shape.src), [red, red, green, green], "crisp, not blended")
        flipped = make((SPRITE, 0, 0, 2, 1, self.path, 0, 0, 2, 1, True, False))
        assert isinstance(flipped, cv.Image) and isinstance(flipped.src, bytes)
        self.assertEqual(self.pixels(flipped.src), [green, red])

    def test_smoothing_blends_and_a_missing_sheet_draws_nothing(self) -> None:
        import flet.canvas as cv

        from sketchkit.flet.marks import SPRITE
        from sketchkit.flet.shapes import make

        smooth = make((SPRITE, 0, 0, 8, 1, self.path, 0, 0, 2, 1, False, True))
        assert isinstance(smooth, cv.Image) and isinstance(smooth.src, bytes)
        self.assertGreater(len(set(self.pixels(smooth.src))), 2, "colours between")
        nothing = make((SPRITE, 5, 5, 8, 8, self.missing, 0, 0, 2, 1, False, False))
        self.assertIsInstance(nothing, cv.Rect)


if __name__ == "__main__":
    unittest.main()
