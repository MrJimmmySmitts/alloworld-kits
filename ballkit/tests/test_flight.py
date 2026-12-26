"""How a ball goes: its flight, its pace and its angles."""

import math
import unittest

from arcadekit.collide import Ball, Hit, Post, Solid, Wall
from arcadekit.core import STEP
from arcadekit.flipper import Flipper
from arcadekit.vector import Vec
from ballkit.angles import at_speed, heading, off_bat, steepened
from ballkit.flight import Flight, once_each
from ballkit.pace import Pace

FLOOR = Wall(Vec(-50, 10), Vec(50, 10), "floor")


def none() -> tuple[Solid, ...]:
    return ()


class FlightTests(unittest.TestCase):
    def test_a_ball_goes_straight_on(self) -> None:
        ball = Ball(Vec(1, 2), Vec(0.25, -0.5), 0.5)
        self.assertEqual(Flight().fly(ball, none), [])
        self.assertAlmostEqual(ball.position.x, 1.25)
        self.assertAlmostEqual(ball.position.y, 1.5)
        self.assertEqual(ball.velocity, Vec(0.25, -0.5))

    def test_gravity_is_a_second_each_second(self) -> None:
        ball = Ball(Vec(), Vec(), 0.5)
        for _ in range(120):
            Flight(gravity=30).fly(ball, none)
        self.assertAlmostEqual(ball.velocity.y, 30 * STEP)
        self.assertAlmostEqual(ball.position.y, 15, delta=0.2)

    def test_it_goes_no_faster_than_the_top_speed(self) -> None:
        ball = Ball(Vec(), Vec(3, 4), 0.5)
        Flight(fastest=60).fly(ball, none)
        self.assertAlmostEqual(ball.velocity.length, 0.5)
        self.assertAlmostEqual(ball.position.length, 0.5, msg="held back before it goes, too")
        still = Ball(Vec(), Vec(), 0.5)
        Flight(gravity=1e6, fastest=60).fly(still, none)
        self.assertAlmostEqual(still.position.y, 0.5)

    def test_a_flipper_cant_throw_it_faster_either(self) -> None:
        bar = Flipper(Vec(0, 0), 4, 0.3, 1, 0.5, -0.5, swing=40, fall=6)
        bar.held = True
        ball = Ball(bar.tip + Vec(-0.5, -0.9), Vec(), 0.5)
        Flight(fastest=30).fly(ball, none, (bar,))
        self.assertAlmostEqual(ball.velocity.length, 30 * STEP)

    def test_a_fast_one_cant_pass_through_something_thin(self) -> None:
        ball = Ball(Vec(0, 5), Vec(0, 8), 0.5)
        hits = Flight().fly(ball, lambda: (FLOOR,))
        self.assertEqual([hit.solid for hit in hits], [FLOOR])
        self.assertIs(ball.hits, hits)
        self.assertLess(ball.position.y, 10)
        self.assertLess(ball.velocity.y, 0)

    def test_a_fast_flipper_cant_pass_through_the_ball(self) -> None:
        bar = Flipper(Vec(0, 0), 4, 0.2, 1, 1.0, -1.0, swing=240, fall=6)
        bar.held = True
        ball = Ball(Vec(3.5, 0), Vec(), 0.3)
        Flight().fly(ball, none, (bar,))
        self.assertLess(ball.velocity.y, 0, "thrown up")
        self.assertAlmostEqual(bar.angle, -1.0)

    def test_whats_solid_is_asked_all_along_the_way(self) -> None:
        ball = Ball(Vec(0, 0), Vec(0, 12), 0.5)
        Flight().fly(ball, lambda: () if ball.position.y < 10.6 else (Post(Vec(0, 11), 0.2),))
        self.assertTrue(ball.hits, "it closed in front of the ball")

    def test_a_tag_is_struck_once(self) -> None:
        first, again = Hit(FLOOR, Vec(0, -1), 0.1), Hit(FLOOR, Vec(1, 0), 0.2)
        other = Hit(Post(Vec(), 1, "post"), Vec(0, 1), 0.1)
        self.assertEqual(once_each([first, other, again]), [first, other])


class PaceTests(unittest.TestCase):
    def test_it_speeds_up_at_each_count_of_hits_once(self) -> None:
        pace = Pace((10, 12, 15), (2, 4))
        speeds = []
        for _ in range(6):
            pace.hit()
            speeds.append(pace.speed)
        self.assertEqual(speeds, [10, 12, 12, 15, 15, 15])
        self.assertEqual(pace.hits, 6)

    def test_a_reason_counts_once_and_there_is_a_fastest(self) -> None:
        pace = Pace((10, 12, 15))
        self.assertEqual(pace.speed, 10)
        for reason, speed in (("red", 12), ("red", 12), ("blue", 15), ("green", 15)):
            pace.quicken(reason)
            self.assertEqual(pace.speed, speed)

    def test_there_must_be_a_speed(self) -> None:
        with self.assertRaises(ValueError):
            Pace(())


class AngleTests(unittest.TestCase):
    def close(self, found: Vec, x: float, y: float) -> None:
        self.assertAlmostEqual(found.x, x)
        self.assertAlmostEqual(found.y, y)

    def test_a_heading_is_from_straight_up_clockwise(self) -> None:
        self.close(heading(0, 120), 0, -1)
        self.close(heading(math.radians(90), 60), 0.5, 0)
        self.close(heading(math.radians(-90), 60), -0.5, 0)

    def test_a_speed_keeps_the_way(self) -> None:
        self.close(at_speed(Vec(3, 4), 600), 3, 4)
        self.close(at_speed(Vec(6, -8), 120), 0.6, -0.8)
        self.assertEqual(at_speed(Vec(), 50), Vec())

    def test_a_bat_sends_it_further_over_the_further_out(self) -> None:
        for met, angle in ((10, 0), (12, 0.5), (14, 1), (20, 1), (8, -0.5), (0, -1)):
            self.assertAlmostEqual(off_bat(met, 10, 4, 1.0), angle)

    def test_one_running_flat_is_turned_without_slowing(self) -> None:
        flattest = math.radians(30)
        for flat, x, y in (
            (Vec(10, 1), 1, 1), (Vec(-10, 1), -1, 1), (Vec(10, -1), 1, -1), (Vec(-10, 0), -1, -1),
        ):  # fmt: skip
            found = steepened(flat, flattest)
            self.close(found, x * flat.length * math.cos(flattest), y * flat.length / 2)

    def test_a_steep_or_still_one_is_left_alone(self) -> None:
        for velocity in (Vec(1, 1), Vec(0, -3), Vec()):
            self.assertIs(steepened(velocity, math.radians(30)), velocity)


if __name__ == "__main__":
    unittest.main()
