"""Tests for the camera: zoom limits, the tappable size, moving and the part in view."""

from __future__ import annotations

import unittest

from sketchkit.camera import CLICKABLE, HIGHEST, MARGIN, TAPPABLE, Camera

AREA = (360.0, 600.0)


def expert() -> Camera:
    camera = Camera(30, 16)
    camera.fit(*AREA)
    return camera


class CameraTests(unittest.TestCase):
    def test_a_game_that_fits_at_a_tappable_size_doesnt_zoom(self) -> None:
        camera = Camera(6, 6)
        fit = camera.fit(360, 560)
        self.assertGreaterEqual(fit.scale, TAPPABLE, "the whole game, big enough to tap")
        self.assertEqual(camera.highest, camera.lowest, "nothing to zoom to")
        camera.zoom(2.0, 180, 280)
        self.assertEqual(camera.fit(360, 560), fit, "a pinch changes nothing")
        camera.pan(100, 100)
        self.assertEqual(camera.fit(360, 560), fit, "nor a drag")
        bigger = Camera(9, 9, edge=0.45)  # (a padlock in its rim)
        bigger.fit(360, 560)
        self.assertGreater(bigger.highest, bigger.lowest, "too small to tap whole: it zooms")

    def test_it_opens_just_big_enough_to_tap_in_the_middle(self) -> None:
        camera = expert()
        self.assertEqual(camera.scale, TAPPABLE)
        self.assertTrue(camera.tappable)
        self.assertFalse(camera.whole)
        seen = camera.seen()
        self.assertAlmostEqual(seen.left + seen.width / 2, 15.0)

    def test_a_small_game_fits_whole_and_stays_centred(self) -> None:
        camera = Camera(9, 9)
        fit = camera.fit(*AREA)
        self.assertAlmostEqual(fit.scale, (360 - 2 * MARGIN) / 9)
        self.assertTrue(camera.whole and camera.tappable)
        camera.pan(50, 50)
        self.assertEqual(camera.fit(*AREA), fit, "nothing to move: it all fits")

    def test_what_a_game_draws_past_its_edge_stays_on_screen_when_it_fits(self) -> None:
        camera = Camera(6, 6, edge=0.45)  # a rim, as far again as 0.45 of a square
        fit = camera.fit(*AREA)
        self.assertTrue(camera.whole)
        rim = 0.45 * fit.scale
        self.assertAlmostEqual(fit.left - rim, MARGIN, msg="the rim, then the margin")
        self.assertGreaterEqual(fit.top - rim, MARGIN)
        camera.zoom(0.5, 0, 0)
        self.assertAlmostEqual(camera.left - 0.45 * camera.scale, MARGIN, msg="as far out as fits")

    def test_zoom_stops_at_the_whole_game_and_at_the_most(self) -> None:
        camera = expert()
        camera.zoom(0.01, 100, 100)
        self.assertAlmostEqual(camera.scale, camera.lowest)
        self.assertAlmostEqual(camera.lowest, (360 - 2 * MARGIN) / 30)
        self.assertTrue(camera.whole)
        self.assertFalse(camera.tappable, "about 11 px a square is too small to tap")
        camera.zoom(100.0, 100, 100)
        self.assertEqual(camera.scale, HIGHEST)

    def test_the_point_pinched_round_stays_put(self) -> None:
        camera = expert()
        before = camera.fit(*AREA).to_game(150, 250)
        camera.zoom(1.5, 150, 250)
        after = camera.fit(*AREA).to_game(150, 250)
        self.assertAlmostEqual(before.x, after.x)
        self.assertAlmostEqual(before.y, after.y)

    def test_moving_stops_with_the_edge_in_the_middle(self) -> None:
        camera = expert()
        camera.zoom(2.0, 180, 300)  # 72 px: taller than the screen too
        camera.pan(-100_000, -100_000)
        right, bottom = camera.fit(*AREA).to_game(AREA[0] / 2, AREA[1] / 2)
        self.assertAlmostEqual(right, 30.0, msg="the right edge, in the middle")
        self.assertAlmostEqual(bottom, 16.0)
        seen = camera.seen()
        self.assertAlmostEqual(seen.left + seen.width, 30.0, msg="nothing seen past it")
        camera.pan(100_000, 100_000)
        self.assertEqual((camera.left, camera.top), (AREA[0] / 2, AREA[1] / 2))
        seen = camera.seen()
        self.assertEqual((seen.left, seen.top), (0.0, 0.0))

    def test_a_game_that_fits_one_way_stays_centred_that_way(self) -> None:
        camera = Camera(30, 4)  # at 36 px: wider than the screen, not as tall
        fit = camera.fit(*AREA)
        camera.pan(-100_000, 100_000)
        moved = camera.fit(*AREA)
        self.assertEqual(moved.top, fit.top, "it fits up and down: no moving that way")
        self.assertEqual(camera.left, AREA[0] / 2 - 30 * camera.scale)

    def test_a_new_screen_size_keeps_the_zoom_in_bounds(self) -> None:
        camera = expert()
        camera.zoom(0.01, 0, 0)
        camera.fit(720.0, 600.0)
        self.assertAlmostEqual(camera.scale, camera.lowest, msg="still the whole game")

    def test_the_mouse_opens_finer_and_clicks_sooner(self) -> None:
        camera = Camera(30, 16, tap=CLICKABLE)
        camera.fit(1000.0, 700.0)
        self.assertTrue(camera.whole, "about 32 px a stone: the door fits whole")
        camera = Camera(128, 96, tap=CLICKABLE)
        camera.fit(1000.0, 700.0)
        self.assertEqual(camera.scale, CLICKABLE, "too big to fit: as small as clicks allow")
        self.assertTrue(camera.tappable)
        camera.zoom(0.5, 0, 0)
        self.assertFalse(camera.tappable)

    def test_centring_on_a_point_puts_it_in_the_middle_within_the_edges(self) -> None:
        camera = expert()
        camera.centre_on(10.0, 8.0)
        seen = camera.seen()
        self.assertAlmostEqual(seen.left + seen.width / 2, 10.0)
        camera.centre_on(0.0, 0.0)
        self.assertEqual(camera.left, AREA[0] / 2, "the corner can be in the middle")
        camera.centre_on(-10.0, -10.0)
        self.assertEqual(camera.left, AREA[0] / 2, "but no further")


if __name__ == "__main__":
    unittest.main()
