"""The paddle: moving it, keeping it on the field, and sending a ball back."""

import math
import unittest

from arcadekit.collide import Ball
from arcadekit.core import STEP
from arcadekit.vector import Vec
from ballkit.paddle import Paddle

WIDEST = math.radians(60)
FALLING = Vec(0.05, 0.1)


def paddle(x: float = 10.0) -> Paddle:
    return Paddle(x, 4.0, 30.0, 1.0, 20.0, key_speed=12.0, pointer_speed=60.0)


class MovingTests(unittest.TestCase):
    def test_keys_move_it_at_its_speed(self) -> None:
        for way in (-1, 0, 1):
            bat = paddle()
            bat.step(way)
            self.assertAlmostEqual(bat.x, 10 + way * 12 * STEP)

    def test_it_goes_after_the_pointer_no_faster_than_it_may(self) -> None:
        for target, x in ((19.0, 10.5), (1.0, 9.5), (10.2, 10.2), (9.9, 9.9)):
            bat = paddle()
            bat.target = target
            bat.step(1)  # (the keys don't have it)
            self.assertAlmostEqual(bat.x, x)

    def test_it_stays_on_the_field(self) -> None:
        bat = paddle()
        for wanted, x in ((-5, 2), (50, 18), (2.5, 2.5)):
            bat.put(wanted)
            self.assertEqual(bat.x, x)

    def test_made_wider_at_the_edge_it_moves_in(self) -> None:
        bat = paddle(2.0)
        bat.resize(8.0)
        self.assertEqual((bat.x, bat.width), (4.0, 8.0))

    def test_its_box_is_round_its_middle(self) -> None:
        box = paddle().box
        self.assertEqual((box.left, box.top, box.right, box.bottom), (8, 30, 12, 31))
        self.assertEqual(paddle().resting(0.5), Vec(10, 29.5))


class SendingBackTests(unittest.TestCase):
    def sent(self, x: float, y: float = 29.6, velocity: Vec = FALLING) -> tuple[bool, Ball]:
        ball = Ball(Vec(x, y), velocity, 0.5)
        return paddle().send_back(ball, 60, WIDEST), ball

    def test_where_it_meets_sets_the_way_it_goes(self) -> None:
        for x, degrees in ((10, 0), (11.25, 30), (8.75, -30), (12.4, 57.6)):
            sent, ball = self.sent(x, 29.9)
            self.assertTrue(sent)
            self.assertEqual(ball.position, Vec(x, 29.5), "on top of it")
            self.assertAlmostEqual(ball.velocity.length, 60 * STEP)
            way = math.degrees(math.atan2(ball.velocity.x, -ball.velocity.y))
            self.assertAlmostEqual(way, degrees, places=1)

    def test_only_a_falling_ball_that_meets_the_top(self) -> None:
        for x, y, velocity in (
            (10, 29.6, Vec(0, -0.1)), (10, 29.6, Vec(0.1, 0)), (10, 29.4, Vec(0, 0.1)),
            (13, 29.9, Vec(0, 0.1)), (12.3, 30.6, Vec(0, 0.1)),
        ):  # fmt: skip
            with self.subTest(x=x, y=y):
                sent, ball = self.sent(x, y, velocity)
                self.assertFalse(sent)
                self.assertEqual((ball.position, ball.velocity), (Vec(x, y), velocity))
        self.assertTrue(self.sent(12.3, 30.5)[0], "just in time")


if __name__ == "__main__":
    unittest.main()
