"""A whole game of a ball kept in play: serving, striking, losing, and all a game may say."""

import math
import unittest
from collections.abc import Sequence

from arcadekit.collide import Hit, Post, Solid, Wall
from arcadekit.core import STEP, Phase
from arcadekit.flipper import Flipper
from arcadekit.vector import Vec
from ballkit.flight import Flight
from ballkit.playing import BallGame

UP = Vec(0, -20) * STEP
DOWN = Vec(0, 20) * STEP


class Squash(BallGame):
    """A wall across the top of a field 20 by 30, noting all it's told of."""

    width, height = 20.0, 30.0

    def __init__(self, balls: int = 3, extra: Sequence[Solid] = ()) -> None:
        super().__init__(1, radius=0.5, balls=balls)
        self.at = Vec(10, 28)
        self.walls: tuple[Solid, ...] = (Wall(Vec(0, 0), Vec(20, 0), "top"), *extra)
        self.told: list[str] = []
        self.keep = self.give_back = self.back = False
        self.ends_on = ""
        self.serves = self.rests = False
        self.rest()
        self.start()

    def resting(self) -> Vec:
        return self.at

    def solids(self) -> Sequence[Solid]:
        return self.walls

    def struck(self, hit: Hit) -> None:
        self.told.append(hit.solid.tag)
        if hit.solid.tag == self.ends_on:
            self.stop()

    def before(self) -> None:
        self.told.append("before")

    def waiting(self) -> None:
        self.told.append("waiting")
        if self.serves:
            self.serve(UP)

    def held_still(self) -> bool:
        return self.keep

    def in_play(self) -> None:
        self.told.append("in play")

    def flown(self) -> None:
        self.told.append("flown")
        if self.rests:
            self.rest()

    def settled(self) -> bool:
        return self.back

    def saved(self) -> bool:
        self.told.append("lost")
        return self.give_back

    def let_fall(self, y: float = 40.0) -> None:
        """Have the ball in play at ``y``, falling, and play a step."""
        self.serving = False
        self.ball.position, self.ball.velocity = Vec(10, y), DOWN
        self.told = []
        self.step()


class Once(Squash):
    once_a_step = True


class Ending(Squash):
    def in_play(self) -> None:
        self.stop()


class ServingTests(unittest.TestCase):
    def test_a_ball_waits_where_the_game_says(self) -> None:
        game = Squash()
        self.assertTrue(game.serving)
        self.assertEqual(game.ball.position, Vec(10, 28))
        game.at = Vec(4, 28)
        game.step()
        self.assertEqual(game.ball.position, Vec(4, 28), "it goes along with the bat")
        self.assertEqual(game.told, ["before", "waiting"])

    def test_it_is_served_once(self) -> None:
        game = Squash()
        self.assertTrue(game.serve(UP))
        self.assertFalse(game.serve(DOWN), "it's in play")
        self.assertEqual(game.ball.velocity, UP)
        game.step()
        self.assertEqual(game.ball.position, Vec(10, 28) + UP)
        self.assertEqual(game.told, ["before", "in play", "flown"])

    def test_a_game_may_serve_it_while_it_waits(self) -> None:
        game = Squash()
        game.serves = True
        game.step()
        self.assertFalse(game.serving)
        self.assertEqual(game.ball.velocity, UP)

    def test_none_is_served_once_its_over(self) -> None:
        game = Squash()
        game.stop()
        self.assertFalse(game.serve(UP))


class LosingTests(unittest.TestCase):
    def test_a_ball_lost_leaves_one_fewer_to_serve(self) -> None:
        game = Squash()
        self.assertEqual(game.spare, 2)
        game.let_fall()
        self.assertEqual((game.balls, game.spare, game.serving), (2, 1, True))
        self.assertEqual(game.ball.position, Vec(10, 28))
        self.assertEqual(game.ball.velocity, Vec())

    def test_it_is_lost_when_all_of_it_is_past_the_bottom(self) -> None:
        game = Squash()
        game.let_fall(30.3)
        self.assertEqual(game.balls, 3, "some of it still shows")
        game.let_fall(30.4)
        self.assertEqual(game.balls, 2)

    def test_the_last_ends_the_game_where_it_fell(self) -> None:
        game = Squash(balls=1)
        game.let_fall()
        self.assertIs(game.phase, Phase.OVER)
        self.assertEqual((game.balls, game.spare, game.serving), (0, 0, False))
        self.assertEqual(game.ball.position, Vec(10, 40) + DOWN)
        self.assertEqual(game.ball.velocity, Vec())

    def test_a_ball_given_back_isnt_counted(self) -> None:
        game = Squash(balls=1)
        game.give_back = True
        game.let_fall()
        self.assertEqual((game.balls, game.serving, game.over), (1, True, False))

    def test_one_that_comes_back_is_served_again(self) -> None:
        game = Squash()
        game.back = True
        game.let_fall(20.0)
        self.assertEqual((game.balls, game.serving), (3, True))
        self.assertEqual(game.ball.velocity, Vec())


class StrikingTests(unittest.TestCase):
    def test_the_game_hears_of_each_strike_after_the_flight(self) -> None:
        game = Squash()
        game.serve(UP)
        game.ball.position = Vec(10, 0.55)
        game.step()
        self.assertEqual(game.told, ["before", "in play", "top", "flown"])
        self.assertGreater(game.ball.velocity.y, 0, "it bounced")

    def test_things_of_one_tag_can_count_once(self) -> None:
        posts = (Post(Vec(9.2, 10), 0.5, "post"), Post(Vec(10.8, 10), 0.5, "post"))
        told = []
        for kind in (Squash, Once):
            game = kind(extra=posts)
            game.let_fall(9.45)
            told.append(game.told.count("post"))
        self.assertGreater(told[0], 1, "it rattles between them")
        self.assertEqual(told[1], 1)

    def test_a_strike_that_ends_it_is_the_last(self) -> None:
        post = Post(Vec(10, 41), 0.6, "end")
        game = Squash(extra=(post, Post(Vec(10, 38.95), 0.6, "after")))
        game.ends_on = "end"
        game.let_fall(40.0)
        self.assertTrue(game.over)
        self.assertEqual(game.told[-1], "end")
        self.assertEqual(game.balls, 3, "nor is the ball lost too")

    def test_a_ball_held_still_doesnt_fly(self) -> None:
        game = Squash()
        game.keep = True
        game.let_fall(20.0)
        self.assertEqual(game.ball.position, Vec(10, 20))
        self.assertEqual(game.told, ["before"])

    def test_a_game_may_end_or_put_it_to_wait_as_its_played(self) -> None:
        ended = Ending(balls=2)
        ended.let_fall()
        self.assertTrue(ended.over)
        self.assertEqual(ended.ball.position, Vec(10, 40), "it doesn't fly")
        self.assertEqual(ended.told, ["before"], "nor is anything else done")
        put = Squash()
        put.rests = True
        put.at = Vec(10, 50)
        put.let_fall()
        self.assertEqual((put.serving, put.balls), (True, 3), "waiting, it can't be lost")


class FlipperTests(unittest.TestCase):
    def test_they_turn_whether_or_not_a_balls_in_play(self) -> None:
        for doing in ("waiting", "held", "flying"):
            with self.subTest(doing):
                game = Squash()
                bar = Flipper(Vec(3, 25), 3, 0.3, 1, 0.5, -0.5, swing=12, fall=6)
                game.flippers = (bar,)
                bar.held = True
                game.keep = doing == "held"
                if doing == "waiting":
                    game.step()
                else:
                    game.let_fall(10.0)
                self.assertAlmostEqual(bar.angle, 0.5 - 12 * STEP)


class PullTests(unittest.TestCase):
    def test_a_games_own_flight_is_flown(self) -> None:
        class Falling(Squash):
            flight = Flight(gravity=36)

        game = Falling()
        game.serve(Vec())
        for _ in range(120):
            game.step()
        self.assertTrue(math.isclose(game.ball.velocity.y, 36 * STEP) or game.balls < 3)
        self.assertLess(game.balls, 3, "18 units in a second, from 28 of 30")


if __name__ == "__main__":
    unittest.main()
