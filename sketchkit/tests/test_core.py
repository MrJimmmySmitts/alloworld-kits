"""Tests for sketchkit's core: fitting a game on an area, points and blending colours."""

from __future__ import annotations

import unittest

from sketchkit.fit import Fit
from sketchkit.palette import mix
from sketchkit.sketch import XY, curve

MARGIN = 12


class FitTests(unittest.TestCase):
    def test_the_fit_keeps_the_shape_and_centres(self) -> None:
        fit = Fit.of(160, 100, 1000 + 2 * MARGIN, 300 + 2 * MARGIN, MARGIN)
        self.assertEqual(fit.scale, 3.0)
        self.assertEqual((fit.left, fit.top), ((1024 - 480) / 2, MARGIN))
        back = fit.to_game(*fit.to_screen(12, 34))
        self.assertAlmostEqual(back.x, 12)
        self.assertAlmostEqual(back.y, 34)

    def test_a_tiny_area_never_divides_by_nothing(self) -> None:
        self.assertGreater(Fit.of(10, 10, 0, 0, MARGIN).scale, 0)


class PaletteTests(unittest.TestCase):
    def test_mix_blends_between_two_colours(self) -> None:
        self.assertEqual(mix("#000000", "#FFFFFF", 0.0), "#000000")
        self.assertEqual(mix("#000000", "#FFFFFF", 1.0), "#FFFFFF")
        self.assertEqual(mix("#000000", "#FF8000", 0.5), "#804000")

    def test_a_point_is_anything_with_x_and_y(self) -> None:
        self.assertEqual(XY(1.0, 2.0).x, 1.0)


if __name__ == "__main__":
    unittest.main()


class CurveTests(unittest.TestCase):
    def test_a_smooth_closed_curve_goes_through_every_point(self) -> None:
        square = [XY(0, 0), XY(2, 0), XY(2, 2), XY(0, 2)]
        pieces = curve(square)
        self.assertEqual([end for _a, _b, end in pieces], [*square[1:], square[0]], "back home")
        first, second, _end = pieces[0]
        self.assertEqual(
            first, XY(0 + (2 - 0) / 6, 0 + (0 - 2) / 6), "led by the points either side"
        )
        self.assertEqual(second, XY(2 - (2 - 0) / 6, 0 - (2 - 0) / 6))

    def test_a_curve_round_a_circles_points_stays_near_the_circle(self) -> None:
        import math

        ring = [XY(math.cos(a * math.pi / 6), math.sin(a * math.pi / 6)) for a in range(12)]
        for first, second, end in curve(ring):
            for t in (0.25, 0.5, 0.75):
                start = ring[(ring.index(end) - 1) % 12]
                u = 1 - t
                x = (
                    u**3 * start.x
                    + 3 * u * u * t * first.x
                    + 3 * u * t * t * second.x
                    + t**3 * end.x
                )
                y = (
                    u**3 * start.y
                    + 3 * u * u * t * first.y
                    + 3 * u * t * t * second.y
                    + t**3 * end.y
                )
                self.assertAlmostEqual(math.hypot(x, y), 1.0, delta=0.01)
