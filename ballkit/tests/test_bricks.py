"""A whole game of breaking walls: serving, breaking, wall after wall, winning and losing."""

import math
import unittest

from arcadekit.collide import Wall as Side
from arcadekit.core import STEP, Control, Phase
from arcadekit.paths import Cell
from arcadekit.vector import Vec
from ballkit.blocks import Kind, Kinds
from ballkit.bricks import LEFT, RIGHT, TOP, BrickGame, Court
from ballkit.grid import WallGrid
from ballkit.maps import WallMap, read
from ballkit.spreading import Creeps
from ballkit.wall import Wall

STONE = Kind("s", "Stone", points=2)
HARD = Kind("h", "Hard", health=3, points=7)
STEEL = Kind("#", "Steel", health=None)
MOSS = Kind("m", "Moss", optional=True)
KINDS = Kinds((STONE, HARD, STEEL, MOSS))
GRID = WallGrid(10, 5, width=2.0, top=4.0)
COURT = Court(20.0, 30.0, GRID, 27.0, 4.0, speeds=(24.0, 30.0, 36.0), at_hits=(2,))


class Game(BrickGame[Kind]):
    """Walls from ``maps``, noting all it's told of."""

    def __init__(self, *maps: tuple[str, ...], balls: int = 3, wide: float | None = None) -> None:
        super().__init__(1, COURT, balls=balls, paddle_width=wide)
        self.maps = maps or (("s",),)
        self.told: list[object] = []
        self.next_wall()

    def build(self, number: int) -> Wall[Kind] | None:
        if number > len(self.maps):
            return None
        blocks = read(WallMap(f"Wall {number}", self.maps[number - 1]), KINDS, GRID)
        return Wall(GRID, blocks, self.random, (Creeps(MOSS, 0.1),))

    def broke(self, cell: Cell, kind: Kind) -> None:
        super().broke(cell, kind)
        self.told.append((cell, kind.name))

    def cleared(self) -> None:
        self.told.append(("cleared", self.number))

    def side_hit(self, side: str) -> None:
        self.told.append(side)

    def paddle_hit(self) -> None:
        self.told.append("paddle")

    def launched(self) -> None:
        self.told.append("launched")

    def send(self, at: Vec, way: Vec) -> None:
        """Have the ball in play at ``at``, going ``way`` at its speed."""
        self.start()
        self.serving = False
        self.ball.position = at
        self.ball.velocity = way.normalised() * (self.pace.speed * STEP)

    def run(self, steps: int = 12) -> None:
        for _ in range(steps):
            self.step()

    def hit(self, column: int, steps: int = 6) -> None:
        """Send the ball up into the lowest row's block in ``column``, one row up."""
        self.send(Vec(column * 2 + 1, 5.5), Vec(0, -1))
        self.run(steps)


UP, DOWN = Vec(0, -1), Vec(0, 1)


class CourtTests(unittest.TestCase):
    def test_the_sides_are_all_but_the_bottom(self) -> None:
        sides = COURT.sides
        self.assertEqual([side.tag for side in sides], [LEFT, TOP, RIGHT])
        for side in sides:
            assert isinstance(side, Side)
            self.assertFalse(side.a.y == side.b.y == 30)
            if side.tag != TOP:
                self.assertGreater(max(side.a.y, side.b.y), 30, "on under it")

    def test_the_ball_bounces_off_each(self) -> None:
        for at, way, side in (
            (Vec(0.5, 15), Vec(-1, 1), LEFT), (Vec(19.5, 15), Vec(1, 1), RIGHT),
            (Vec(10, 0.5), Vec(1, -1), TOP),
        ):  # fmt: skip
            game = Game()
            game.send(at, way)
            game.run(5)
            self.assertEqual(game.told, [side])
            self.assertFalse(game.pace.hits, "that's no block")


class PlayingTests(unittest.TestCase):
    def test_a_game_starts_with_the_first_wall_and_a_ball_waiting(self) -> None:
        game = Game(("ss",))
        self.assertEqual((game.width, game.height), (20, 30))
        self.assertEqual((game.number, len(game.wall.blocks), game.balls), (1, 2, 3))
        self.assertTrue(game.serving)
        self.assertEqual(game.ball.position, Vec(10, 27 - 0.35))
        self.assertEqual(game.paddle.width, 4)
        self.assertEqual(Game(wide=6.5).paddle.width, 6.5)

    def test_up_or_the_main_button_serves_and_the_rest_only_start(self) -> None:
        for control in Control:
            game = Game()
            game.press(control)
            self.assertIs(game.phase, Phase.PLAYING)
            self.assertEqual(game.serving, control not in {Control.UP, Control.ACTION})

    def test_a_serve_goes_up_and_a_little_to_one_side(self) -> None:
        ways = set()
        for seed in range(30):
            game = Game()
            game.random.seed(seed)
            game.launch()
            self.assertEqual(game.told, ["launched"])
            velocity = game.ball.velocity
            self.assertAlmostEqual(velocity.length, 24 * STEP)
            angle = math.degrees(math.atan2(velocity.x, -velocity.y))
            self.assertLess(abs(angle), 30)
            ways.add(round(angle))
        self.assertGreater(max(ways), 15)
        self.assertLess(min(ways), -15)

    def test_a_ball_in_play_isnt_served_again(self) -> None:
        game = Game()
        game.launch()
        velocity, state = game.ball.velocity, game.random.getstate()
        game.launch()
        self.assertEqual((game.ball.velocity, game.told), (velocity, ["launched"]))
        self.assertEqual(game.random.getstate(), state, "nor is chance used up")

    def test_the_keys_and_the_pointer_take_the_paddle_from_each_other(self) -> None:
        game = Game()
        game.aim(15, 3)
        self.assertEqual(game.paddle.x, 15, "there at once, before it starts")
        self.assertEqual(game.ball.position.x, 15, "with the ball")
        game.press(Control.LEFT)
        game.step()
        self.assertAlmostEqual(game.paddle.x, 15 - 36 * STEP)
        self.assertAlmostEqual(game.ball.position.x, game.paddle.x)
        game.press(Control.RIGHT)
        x = game.paddle.x
        game.step()
        self.assertEqual(game.paddle.x, x, "both ways at once is neither")
        game.release(Control.LEFT)
        game.step()
        self.assertAlmostEqual(game.paddle.x, x + 36 * STEP)
        game.aim(3, 3)
        x = game.paddle.x
        game.step()
        self.assertAlmostEqual(game.paddle.x, x - 160 * STEP)

    def test_a_click_serves_with_the_paddle_after_it(self) -> None:
        game = Game()
        game.point(4, 10)
        self.assertIs(game.phase, Phase.PLAYING)
        self.assertFalse(game.serving)
        self.assertEqual((game.paddle.target, game.paddle.x), (4, 10))

    def test_the_paddle_sends_it_back(self) -> None:
        game = Game()
        game.send(Vec(11, 26.5), DOWN)
        game.run(3)
        self.assertEqual(game.told, ["paddle"])
        self.assertLess(game.ball.velocity.y, 0)
        self.assertGreater(game.ball.velocity.x, 0)

    def test_it_never_runs_flat(self) -> None:
        game = Game()
        game.send(Vec(10, 15), Vec(1, 0.01))
        game.step()
        velocity = game.ball.velocity
        self.assertAlmostEqual(math.degrees(math.asin(velocity.y / velocity.length)), 20)

    def test_past_the_paddle_its_lost(self) -> None:
        game = Game(balls=1)
        game.send(Vec(3, 29), DOWN)
        game.run(12)
        self.assertTrue(game.over)
        self.assertFalse(game.won)


class BreakingTests(unittest.TestCase):
    def test_a_block_pays_when_it_breaks(self) -> None:
        game = Game(("sh",))
        for column, score, told in ((0, 2, [((0, 0), "Stone")]), (1, 2, []), (1, 2, []),
                                    (1, 9, [((1, 0), "Hard"), ("cleared", 1)])):  # fmt: skip
            game.told = []
            game.hit(column)
            self.assertEqual((game.score, game.told), (score, told))

    def test_a_stronger_ball_breaks_it_sooner(self) -> None:
        game = Game(("sh",))
        game.damage = 3
        game.hit(1)
        self.assertEqual(game.score, 7)

    def test_hits_speed_the_ball_up_at_once(self) -> None:
        game = Game(("hhs",))
        game.hit(0)
        self.assertAlmostEqual(game.ball.velocity.length, 24 * STEP)
        game.hit(1)
        self.assertAlmostEqual(game.ball.velocity.length, 30 * STEP)
        self.assertEqual(game.pace.hits, 2)

    def test_what_never_breaks_isnt_a_hit(self) -> None:
        game = Game(("#s",))
        game.hit(0)
        self.assertEqual((game.pace.hits, game.told), (0, []))
        self.assertGreater(game.ball.velocity.y, 0, "but it bounced")

    def test_what_spreads_does_only_with_the_ball_in_play(self) -> None:
        game = Game(("ms   s",))
        game.start()
        game.run(30)
        kinds = [block.kind for block in game.wall.blocks.values()]
        self.assertEqual(kinds, [MOSS, STONE, STONE])
        game.send(Vec(15, 20), UP)
        game.run(12)
        kinds = [block.kind for block in game.wall.blocks.values()]
        self.assertEqual(kinds, [MOSS, MOSS, STONE])


class WallAfterWallTests(unittest.TestCase):
    def test_the_next_goes_up_with_a_ball_waiting(self) -> None:
        game = Game(("s",), ("ss",))
        game.pace.quicken("before")
        game.hit(0, 6)
        self.assertEqual(game.told, [((0, 0), "Stone"), ("cleared", 1)])
        self.assertEqual((game.number, len(game.wall.blocks)), (2, 2))
        self.assertEqual((game.serving, game.balls, game.over), (True, 3, False))
        self.assertEqual(game.pace.speed, 30, "as fast as it had got")

    def test_a_ball_lost_as_the_wall_clears_is_lost(self) -> None:
        game = Game(("ms",), ("s",))
        game.send(Vec(3, 28.05), DOWN)
        game.run(11)
        self.assertEqual((game.balls, game.wall.cleared), (3, False))
        game.step()  # the moss turns the last stone, and the ball's away
        self.assertTrue(game.wall.cleared)
        self.assertEqual((game.balls, game.number, game.told), (2, 1, []))
        game.launch()
        game.step()
        self.assertEqual((game.balls, game.number), (2, 2), "it counts with the next")

    def test_after_the_last_its_won(self) -> None:
        game = Game(("s",))
        game.hit(0)
        self.assertTrue(game.over and game.won)
        self.assertEqual((game.number, game.ball.velocity, game.serving), (1, Vec(), False))
        game.launch()
        self.assertNotIn("launched", game.told)

    def test_the_same_play_is_the_same_game(self) -> None:
        ends = []
        for _ in range(2):
            game = Game(("shsshsmsss", "ssss##ssss"), ("hhhhhhhhhh",))
            game.press(Control.ACTION)
            for tick in range(120 * 40):
                game.aim(game.ball.position.x + tick % 3 - 1, 0)
                game.launch()
                game.step()
            ends.append((game.score, game.number, game.ball.position))
        self.assertEqual(ends[0], ends[1])
        self.assertGreater(ends[0][0], 20)


if __name__ == "__main__":
    unittest.main()
