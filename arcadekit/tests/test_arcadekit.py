"""Tests for arcadekit: the game core, vectors and collisions."""

from __future__ import annotations

import unittest

from arcadekit import collide
from arcadekit.collide import (
    Ball,
    Box,
    Post,
    Solid,
    Wall,
    bounce,
    boxes_of,
    move,
    overlap,
    pieces,
)
from arcadekit.core import (
    MOST_STEPS,
    STEP,
    ArcadeGame,
    Control,
    Input,
    Phase,
    Stepper,
    Stick,
    replay,
)
from arcadekit.vector import Vec


class Drift(ArcadeGame):
    """A test game: a dot drifts the way it's steered, picking up random points; Space starts."""

    width = 100.0
    height = 100.0

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.x = 50.0
        self.clicks: list[tuple[float, float, bool]] = []

    def pressed(self, control: Control) -> None:
        if control is Control.ACTION:
            self.start()

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        self.clicks.append((x, y, alt))

    def update(self) -> None:
        self.x += self.held(Control.RIGHT) - self.held(Control.LEFT)
        self.score += self.random.randint(0, 3)
        if not 0 <= self.x <= self.width:
            self.end()


class CoreTests(unittest.TestCase):
    def test_a_game_waits_for_its_first_move_then_moves_in_steps(self) -> None:
        game = Drift(7)
        self.assertIs(game.phase, Phase.READY)
        game.step()
        self.assertEqual(game.ticks, 0, "time stands still until it starts")
        game.press(Control.ACTION)
        game.press(Control.RIGHT)
        game.press(Control.RIGHT)  # a key repeat is ignored
        for _ in range(10):
            game.step()
        self.assertEqual((game.ticks, game.x), (10, 60.0))
        self.assertAlmostEqual(game.seconds, 10 * STEP)
        game.let_go()
        self.assertFalse(game.held(Control.RIGHT))
        self.assertEqual(
            [(i.kind, i.control) for i in game.inputs],
            [("press", Control.ACTION), ("press", Control.RIGHT),
             ("release", Control.RIGHT), ("release", Control.ACTION)],
        )  # fmt: skip

    def test_the_other_buttons_are_held_let_go_and_replayed_like_the_first(self) -> None:
        for control in (
            Control.USE, Control.DASH, Control.BOOST, Control.ITEMS, Control.PAUSE,
        ):  # fmt: skip
            with self.subTest(control=control):
                live = Drift(5)
                live.press(control)
                self.assertTrue(live.held(control))
                live.step()
                live.let_go()
                self.assertFalse(live.held(control))
                again = replay(Drift, 5, live.inputs, live.ticks)
                self.assertEqual([i.control for i in again.inputs], [control, control])

    def test_a_game_over_takes_no_more_input(self) -> None:
        game = Drift(1)
        game.press(Control.ACTION)
        game.press(Control.LEFT)
        while not game.over:
            game.step()
        ticks = game.ticks
        game.step()
        game.press(Control.RIGHT)
        game.point(5, 5)
        self.assertEqual((game.ticks, game.clicks), (ticks, []))
        self.assertFalse(game.held(Control.LEFT), "nothing is held once it's over")

    def test_a_replay_plays_out_exactly_the_same(self) -> None:
        live = Drift(42)
        live.press(Control.ACTION)
        for tick in range(300):
            if tick == 20:
                live.press(Control.LEFT)
            if tick == 60:
                live.release(Control.LEFT)
                live.point(3.0, 4.0, alt=True)
            live.step()
        again = replay(Drift, 42, live.inputs, live.ticks)
        self.assertEqual((again.x, again.score, again.ticks), (live.x, live.score, live.ticks))
        self.assertEqual(again.clicks, [(3.0, 4.0, True)])
        other = replay(Drift, 43, live.inputs, live.ticks)
        self.assertNotEqual(other.score, live.score, "another seed, other luck")
        self.assertEqual(Input(3, "press", Control.UP).tick, 3)

    def test_steering_comes_from_the_move_stick_or_the_arrows(self) -> None:
        game = Drift(1)
        self.assertEqual(game.steering(), Vec())
        game.press(Control.RIGHT)
        game.press(Control.DOWN)
        way = game.steering()
        self.assertAlmostEqual(way.length, 1.0, msg="diagonally, no faster than one arrow")
        self.assertGreater(way.x, 0)
        self.assertGreater(way.y, 0)
        game.tilt(Stick.MOVE, -0.5, 0.0)
        self.assertEqual(game.steering(), Vec(-0.5, 0.0), "the stick wins, as far as it leans")
        game.tilt(Stick.MOVE, 3.0, 4.0)
        lean = game.tilt_of(Stick.MOVE)
        self.assertAlmostEqual(lean.x, 0.6, msg="no further than 1")
        self.assertAlmostEqual(lean.y, 0.8)

    def test_aiming_comes_from_the_aim_stick_or_the_mouse(self) -> None:
        game = Drift(1)
        here = Vec(10.0, 10.0)
        self.assertEqual(game.aiming(here), Vec(), "aimed nowhere yet")
        game.aim(10.0, 30.0)
        self.assertEqual(game.aiming(here), Vec(0.0, 1.0), "towards the mouse")
        game.tilt(Stick.AIM, -0.2, 0.0)
        self.assertEqual(game.aiming(here), Vec(-1.0, 0.0), "the stick, at full length")
        game.tilt(Stick.AIM, 0.0, 0.0)
        self.assertEqual(game.aiming(here), Vec(0.0, 1.0), "let go: the mouse again")

    def test_sticks_are_let_go_with_the_keys_and_replayed(self) -> None:
        live = Drift(5)
        live.press(Control.ACTION)
        live.tilt(Stick.MOVE, 0.3, -0.4)
        live.tilt(Stick.MOVE, 0.3, -0.4)  # (unchanged: not noted again)
        live.step()
        live.tilt(Stick.AIM, 1.0, 0.0)
        self.assertEqual(sum(entry.kind == "tilt" for entry in live.inputs), 2)
        again = replay(Drift, 5, live.inputs, live.ticks)
        self.assertEqual(again.tilt_of(Stick.MOVE), Vec(0.3, -0.4))
        self.assertEqual(again.tilt_of(Stick.AIM), Vec(1.0, 0.0))
        live.let_go()
        self.assertEqual((live.tilt_of(Stick.MOVE), live.tilt_of(Stick.AIM)), (Vec(), Vec()))
        live.end()
        live.tilt(Stick.MOVE, 1.0, 0.0)
        self.assertEqual(live.tilt_of(Stick.MOVE), Vec(), "a game over takes no more input")

    def test_the_stepper_turns_real_time_into_whole_steps(self) -> None:
        stepper = Stepper()
        self.assertEqual(stepper.advance(STEP * 2.5), 2)
        self.assertEqual(stepper.advance(STEP * 0.6), 1, "the leftover counts")
        self.assertEqual(stepper.advance(-1), 0, "the clock going back makes no steps")
        self.assertEqual(stepper.advance(10.0), MOST_STEPS, "after a stall it skips ahead")
        self.assertEqual(stepper.advance(STEP * 0.9), 0, "and drops what was left over")
        stepper.advance(STEP / 2)
        stepper.reset()
        self.assertEqual(stepper.advance(STEP / 2), 0)


class Mover(ArcadeGame):
    """Notes what a drag does to it."""

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.did: list[tuple[str, float, float]] = []

    def grabbed(self, x: float, y: float) -> None:
        self.start()
        self.did.append(("grabbed", x, y))

    def aimed(self, x: float, y: float) -> None:
        self.did.append(("aimed", x, y))

    def dropped(self, x: float, y: float) -> None:
        self.did.append(("dropped", x, y))

    def lost(self) -> None:
        self.did.append(("lost", 0, 0))


class DragTests(unittest.TestCase):
    def test_a_drag_picks_up_moves_and_puts_down_and_is_replayed(self) -> None:
        live = Mover(1)
        live.drop(9, 9)  # (nothing carried: nothing happens)
        live.grab(1, 2)
        live.grab(5, 5)  # (one at a time)
        self.assertTrue(live.dragging)
        live.step()
        live.aim(3, 4)
        live.drop(5, 6)
        self.assertFalse(live.dragging)
        live.grab(7, 7)
        live.lose()
        live.lose()
        self.assertEqual(live.did, [("grabbed", 1, 2), ("aimed", 3, 4), ("dropped", 5, 6),
                                    ("grabbed", 7, 7), ("lost", 0, 0)])  # fmt: skip
        again = replay(Mover, 1, live.inputs, live.ticks)
        self.assertEqual(again.did, live.did)

    def test_pausing_lets_a_drag_go_and_a_game_thats_over_starts_none(self) -> None:
        game = Mover(1)
        game.grab(1, 1)
        game.let_go()
        self.assertEqual(game.did[-1][0], "lost")
        game.grab(1, 1)
        game.end()
        self.assertFalse(game.dragging)
        game.grab(2, 2)
        self.assertEqual(len(game.did), 3)


class VectorTests(unittest.TestCase):
    def test_vector_sums(self) -> None:
        a, b = Vec(3, 4), Vec(1, -2)
        self.assertEqual((a + b, a - b, a * 2, 2 * a, -a), (Vec(4, 2), Vec(2, 6), Vec(6, 8),
                                                              Vec(6, 8), Vec(-3, -4)))  # fmt: skip
        self.assertEqual((a.dot(b), a.cross(b), a.length), (-5, -10, 5.0))
        self.assertEqual(a.normalised(), Vec(0.6, 0.8))
        self.assertEqual(Vec().normalised(), Vec())
        self.assertEqual(a.perpendicular(), Vec(-4, 3))
        self.assertEqual(a.clamped(2.5), Vec(1.5, 2.0))
        self.assertEqual(a.clamped(10), a)


class CollideTests(unittest.TestCase):
    def test_overlaps_with_each_kind_of_solid(self) -> None:
        floor = Wall(Vec(0, 10), Vec(100, 10))
        hit = overlap(Vec(50, 9), 2, floor)
        assert hit is not None
        self.assertEqual((hit.normal, hit.depth), (Vec(0, -1), 1))
        self.assertIsNone(overlap(Vec(50, 7), 2, floor))
        end = overlap(Vec(101, 10.5), 2, floor)  # past the end: off the end point
        assert end is not None
        self.assertAlmostEqual(end.normal.length, 1)

        brick = Box(10, 10, 30, 20)
        side = overlap(Vec(9, 15), 2, brick)
        assert side is not None
        self.assertEqual((side.normal, side.depth), (Vec(-1, 0), 1))
        inside = overlap(Vec(12, 19), 2, brick)  # deep inside: out of the nearest side
        assert inside is not None
        self.assertEqual((inside.normal, inside.depth), (Vec(0, 1), 3))

        bumper = Post(Vec(0, 0), 5)
        knock = overlap(Vec(0, -6), 2, bumper)
        assert knock is not None
        self.assertEqual((knock.normal, knock.depth), (Vec(0, -1), 1))
        self.assertIsNone(overlap(Vec(0, -8), 2, bumper))

    def test_a_rooms_wall_cells_join_into_few_boxes(self) -> None:
        width, height = 6, 4
        edge = [(c, r) for c in range(width) for r in range(height)
                if c in (0, width - 1) or r in (0, height - 1)]  # fmt: skip
        boxes = boxes_of(edge, 2.0, tag="wall", bounce=0.0)
        self.assertEqual(
            [(b.left, b.top, b.right, b.bottom) for b in boxes],
            [(0, 0, 12, 2), (0, 2, 2, 6), (10, 2, 12, 6), (0, 6, 12, 8)],
        )
        self.assertEqual({(b.tag, b.bounce) for b in boxes}, {("wall", 0.0)})
        self.assertEqual(boxes_of([]), [])
        self.assertEqual(len(boxes_of([(0, 0), (2, 0), (0, 1), (2, 1), (2, 2)])), 2)
        ball = Ball(Vec(3.0, 2.0), Vec(0.5, 0.3), 0.4)
        walls = boxes_of(edge)
        for _ in range(200):
            move(ball, walls)
            self.assertTrue(1.0 < ball.position.x < 5.0 and 1.0 < ball.position.y < 3.0)

    def test_bouncing(self) -> None:
        up = Vec(0, -1)
        self.assertEqual(bounce(Vec(3, 4), up), Vec(3, -4))
        self.assertEqual(bounce(Vec(3, 4), up, restitution=0.5), Vec(3, -2))
        self.assertEqual(bounce(Vec(4, 4), up, friction=0.25), Vec(3, -4))
        self.assertEqual(bounce(Vec(3, -4), up), Vec(3, -4), "already leaving")

    def test_a_ball_bounces_off_a_wall(self) -> None:
        ball = Ball(Vec(50, 5), Vec(1, 4), 2)
        floor = Wall(Vec(0, 10), Vec(100, 10), tag="floor")
        hits = move(ball, [floor])
        self.assertEqual([h.solid.tag for h in hits], ["floor"])
        self.assertLess(ball.velocity.y, 0, "on its way back up")
        self.assertLessEqual(ball.position.y, 8)

    def test_a_fast_ball_never_passes_through_a_thin_wall(self) -> None:
        self.assertEqual(pieces(Vec(0, 100), 2), 100)
        self.assertEqual(pieces(Vec(), 2), 1)
        for speed in (5, 37, 400):
            ball = Ball(Vec(50, 0), Vec(0.3, speed), 1)
            move(ball, [Wall(Vec(0, 3), Vec(100, 3))])
            self.assertLess(ball.position.y, 3, f"tunnelled at speed {speed}")

    def test_a_ball_in_a_box_of_walls_stays_inside(self) -> None:
        walls: list[Solid] = [
            Wall(Vec(0, 0), Vec(100, 0)),
            Wall(Vec(100, 0), Vec(100, 100)),
            Wall(Vec(100, 100), Vec(0, 100)),
            Wall(Vec(0, 100), Vec(0, 0)),
            Post(Vec(50, 50), 8),
            Box(20, 20, 30, 30),
        ]
        ball = Ball(Vec(10, 80), Vec(7.3, -11.9), 2)
        for _ in range(2000):
            move(ball, walls)
            self.assertTrue(0 < ball.position.x < 100 and 0 < ball.position.y < 100)
        self.assertAlmostEqual(ball.velocity.length, Vec(7.3, -11.9).length, places=6,
                               msg="full bounces keep the speed")  # fmt: skip
        self.assertEqual(collide.MOST_PUSHES, 4)


if __name__ == "__main__":
    unittest.main()
